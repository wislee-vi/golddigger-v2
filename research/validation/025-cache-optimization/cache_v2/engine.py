"""One immutable input per SQLite file. All times are epoch seconds."""
import hashlib
import json
import math
import random
import sqlite3
import struct
import tempfile
import time
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from statistics import median

ROOT = Path('/srv/gdv2-research/inputs/observed-index')
MANIFEST = 'a1a59925811fdc3454dbd675fabf6d588341f39e2b3abcf11648130b1b275446'
WIDTH = 31
BATCH = 256
VECTOR = struct.Struct('>6d')


def encode(x):
    return json.dumps(x, ensure_ascii=True, allow_nan=False, separators=(',', ':'),
                      sort_keys=True).encode()


def sha(x):
    return hashlib.sha256(x).digest()


@dataclass(frozen=True)
class Bar:
    end: int
    available: int
    close: float
    source: str


def validate(bars):
    previous = 0
    if not 1 <= len(bars) <= 30000:
        raise ValueError('input size')
    for b in bars:
        if (type(b.end) is not int or b.end <= previous or b.end % 60
                or not 555 < (b.end // 60 + 330) % 1440 <= 930
                or type(b.available) is not int or not b.end <= b.available < b.end + 60
                or type(b.close) not in (float, int) or not 1e-9 <= b.close <= 1e12
                or len(b.source) != 64 or bytes.fromhex(b.source).hex() != b.source):
            raise ValueError('invalid minute')
        previous = b.end


def windows(bars):
    start = 0
    for i, bar in enumerate(bars):
        if i and bar.end != bars[i-1].end + 60:
            start = i
        if i-start >= WIDTH-1:
            yield i, bars[i-WIDTH+1:i+1]


def features(window):
    p = [b.close for b in window]
    r = [math.log(y/x) for x, y in zip(p, p[1:])]
    avg = math.fsum(r)/30
    moves = r[-14:]
    total = math.fsum(map(abs, moves))
    return (p[-1]/p[-6]-1, p[-1]/p[0]-1,
            math.sqrt(math.fsum((x-avg)**2 for x in r)/30),
            p[-1]/(math.fsum(p[-20:])/20)-1, p[-1]/max(p)-1,
            math.fsum(max(x, 0) for x in moves)/total if total else 0.5)


def replay(bars, instrument, vintage, path=None, *, mode='bypass', batch=BATCH,
           schema='close6-v1', code='stats-v1', after_commit=None):
    """Return ordered (decision, key, packed features), hits and committed batches."""
    bars = tuple(bars)
    validate(bars)
    if (not all(type(s) is str and 0 < len(s) <= 128
                for s in (instrument, vintage, schema, code))
            or type(batch) is not int or not 1 <= batch <= 512):
        raise ValueError('configuration')
    if mode == 'direct':
        return [(bars[i].available, None, VECTOR.pack(*features(w)))
                for i, w in windows(bars)], 0, 0
    namespace = sha(encode([schema, code, WIDTH, instrument, vintage, '60s-IST']))
    ids = [sha(struct.pack('>qqd', b.end, b.available, b.close)
               + bytes.fromhex(b.source)) for b in bars]
    identity = sha(namespace + b''.join(ids))
    jobs = [(bars[i].available, sha(namespace + b''.join(ids[i-WIDTH+1:i+1])), w)
            for i, w in windows(bars)]
    if mode == 'bypass':
        return [(t, k, VECTOR.pack(*features(w))) for t, k, w in jobs], 0, 0
    if mode not in ('cold', 'warm', 'resume'):
        raise ValueError('mode')
    path = Path(path)
    if mode == 'cold':
        path.touch(exist_ok=False)
    uri = path.absolute().as_uri() + ('?mode=ro' if mode == 'warm' else '?mode=rw')
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.execute('PRAGMA synchronous=FULL')
        if mode == 'cold':
            with db:
                db.execute('BEGIN IMMEDIATE')
                db.execute('CREATE TABLE items(k BLOB PRIMARY KEY, v BLOB, checkval BLOB) WITHOUT ROWID')
                db.execute('CREATE TABLE progress(id BLOB PRIMARY KEY, n INTEGER)')
                db.execute('INSERT INTO progress VALUES(?,0)', (identity,))
        row = db.execute('SELECT n FROM progress WHERE id=?', (identity,)).fetchone()
        if not row or not 0 <= row[0] <= len(jobs) or (mode == 'warm' and row[0] != len(jobs)):
            raise ValueError('checkpoint mismatch or incomplete')
        hits = row[0]
        if db.execute('SELECT count(*) FROM items').fetchone()[0] != hits:
            raise ValueError('checkpoint count')
        output = []
        for offset in range(0, hits, batch):
            group = jobs[offset:min(hits, offset+batch)]
            keys = [k for _, k, _ in group]
            sql = 'SELECT k,v,checkval FROM items WHERE k IN (' + ','.join('?'*len(keys)) + ')'
            found = {k: (v, h) for k, v, h in db.execute(sql, keys)}
            for t, k, _ in group:
                v, h = found.get(k, (b'', None))
                if len(v) != VECTOR.size or sha(k+v) != h:
                    raise ValueError('cache corruption')
                output.append((t, k, v))
        commits = 0
        for offset in range(hits, len(jobs), batch):
            chunk = [(t, k, VECTOR.pack(*features(w))) for t, k, w in jobs[offset:offset+batch]]
            with db:
                db.execute('BEGIN IMMEDIATE')
                db.executemany('INSERT INTO items VALUES(?,?,?)',
                               ((k, v, sha(k+v)) for _, k, v in chunk))
                if db.execute('UPDATE progress SET n=? WHERE id=? AND n=?',
                              (offset+len(chunk), identity, offset)).rowcount != 1:
                    raise ValueError('cursor conflict')
            output.extend(chunk)
            commits += 1
            if after_commit:
                after_commit(len(output))
        return output, hits, commits


def fixture(name):
    if name == 'synthetic':
        rng = random.Random(25)
        price = 20000.
        rows = []
        for day in range(10):
            for minute in range(375):
                price *= math.exp(rng.gauss(0, .0004))
                rows.append([(20000+day)*86400 + 13500 + minute*60, price])
        vintage = 'seed25-v1'
    else:
        raw = (ROOT/'manifest.json').read_bytes()
        if sha(raw).hex() != MANIFEST:
            raise ValueError('manifest')
        meta = json.loads(raw)[name]
        vintage = meta['snapshot_sha256']
        raw = (ROOT/(name+'.json')).read_bytes()
        if sha(raw).hex() != vintage:
            raise ValueError('snapshot')
        data = json.loads(raw)
        rows = data['rows']
        if (data['series'] != name or data['timestamp_convention'] != 'bar start epoch seconds'
                or len(rows) != meta['rows'] or len({r[0]//86400 for r in rows}) != meta['sessions']
                or any(not 0 < l <= min(o,c) <= max(o,c) <= h < math.inf for _,o,h,l,c in rows)):
            raise ValueError('snapshot metadata or OHLC')
    return [Bar(r[0]+60, r[0]+60, r[-1], sha(encode(r)).hex()) for r in rows], vintage


def benchmark(name):
    bars, vintage = fixture(name)
    runs = []
    reference = None
    orders = [('cold','warm','bypass','direct'), ('direct','bypass','cold','warm'),
              ('bypass','cold','direct','warm'), ('cold','direct','warm','bypass')]
    for trial, order in enumerate(orders*2):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'cache.db'
            for mode in order:
                wall, cpu = time.perf_counter_ns(), time.process_time_ns()
                result = replay(bars, name, vintage, path, mode=mode)
                elapsed = time.perf_counter_ns()-wall
                used = time.process_time_ns()-cpu
                out, hits, commits = result
                values = sha(b''.join(struct.pack('>q', t)+v for t,k,v in out)).hex()
                keyed = None if mode == 'direct' else sha(b''.join(k+v for t,k,v in out)).hex()
                if reference is None:
                    reference = out
                parity = (out == reference if keyed else
                          [(t,v) for t,k,v in out] == [(t,v) for t,k,v in reference])
                runs.append(dict(trial=trial, mode=mode, wall_ms=elapsed/1e6, cpu_ms=used/1e6,
                                 outputs=len(out), hits=hits, computed=len(out)-hits, commits=commits,
                                 values_sha256=values, keyed_sha256=keyed, parity=parity))
                del result, out
            size = path.stat().st_size
    stats = {m: {field: median(r[field] for r in runs if r['mode']==m)
                 for field in ('wall_ms','cpu_ms')} for m in orders[0]}
    return dict(vintage=vintage, bars=len(bars), last_db_bytes=size, runs=runs, medians=stats,
                warm_over_bypass=stats['warm']['wall_ms']/stats['bypass']['wall_ms'],
                warm_over_direct=stats['warm']['wall_ms']/stats['direct']['wall_ms'],
                parity=all(r['parity'] for r in runs))


if __name__ == '__main__':
    report = dict(batch=BATCH, width=WIDTH, failures=[], datasets={})
    for name in ('synthetic', 'nifty', 'vix'):
        try:
            report['datasets'][name] = benchmark(name)
            if not report['datasets'][name]['parity']:
                report['failures'].append([name, 'parity'])
        except Exception as exc:
            report['failures'].append([name, repr(exc)])
    print(json.dumps(report, indent=2))
    raise SystemExit(bool(report['failures']))
