"""One chronological stream per instance. Incoming timestamps denote minute ends."""
from dataclasses import dataclass
from datetime import datetime, time, timedelta
import json
import math

from .store import IST, digest, encode, fingerprint, require, stamp, token

MINUTE = timedelta(minutes=1)


@dataclass(frozen=True)
class Bar:
    instrument: str
    observed_at: datetime
    available_at: datetime
    close: float
    source_hash: str


class Cache:
    def __init__(self, store, *, schema='returns-v1', data='synthetic-v1',
                 code='window-v1', warmup=5):
        require(type(warmup) is int and 1 <= warmup <= 120, 'warmup')
        self.version = (token(schema), token(data), token(code), warmup)
        self.store = store
        self.tail = ()
        self.hits = self.misses = 0

    def push(self, bar, as_of):
        """Return (key, feature) or None during warmup or exact duplicate."""
        require(type(bar) is Bar, 'bar')
        name, observed, available = bar.instrument, bar.observed_at, bar.available_at
        close, source = bar.close, bar.source_hash
        token(name)
        digest(source)
        require(type(close) in (float,int) and 0 < close <= 2**53, 'close')
        require(stamp(observed) <= stamp(available) <= stamp(as_of), 'unavailable')
        end = observed.astimezone(IST)
        require(not (end.second or end.microsecond) and time(9,15) < end.time() <= time(15,30)
                and as_of.astimezone(IST) < end + MINUTE, 'stale or outside session')
        item = (name, end, stamp(available), float(close), source)
        tail = self.tail
        if tail:
            if tail[-1] == item:
                return None
            require(name == tail[-1][0] and end > tail[-1][1], 'stream or revision: replay window')
            if end != tail[-1][1] + MINUTE:
                tail = ()
        window = tail + (item,)
        if len(window) <= self.version[-1]:
            self.tail = window
            return None
        inputs = [(n, stamp(t), a, c, h) for n,t,a,c,h in window]
        key = fingerprint([self.version, inputs])
        db = self.store.db if self.store is not None else None
        row = None if db is None else db.execute('SELECT body,checksum FROM features WHERE key=?', (key,)).fetchone()
        if row:
            body, checksum = row
            require(fingerprint([key, body]) == checksum, 'cache corruption')
            result = json.loads(body)
            self.hits += 1
        else:
            returns = [b[3]/a[3]-1 for a,b in zip(window,window[1:])]
            require(all(math.isfinite(v) and abs(v) <= 2**53 for v in returns), 'returns')
            result = dict(instrument=name, end=stamp(end), available_at=item[2], returns=returns)
            body = encode(result)
            if db is not None:
                with db:
                    db.execute('INSERT OR IGNORE INTO features VALUES(?,?,?)',
                               (key,body,fingerprint([key,body])))
                    db.execute('DELETE FROM features WHERE rowid IN '
                               '(SELECT rowid FROM features ORDER BY rowid LIMIT '
                               'max(0,(SELECT count(*) FROM features)-?))', (self.store.limit,))
            self.misses += 1
        self.tail = window[1:]
        return key, result
