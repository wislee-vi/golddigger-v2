"""Run with python3 -B -m integrated_replay.runner."""
from collections import Counter, defaultdict
from datetime import date, datetime
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path('/srv/gdv2-research')
V = ROOT / 'validation'
REVIEW = ROOT / 'policy-independent-review.ixjODf'
PATCH = '1badeb74e83716ea12516ffda6edd250d6c8be40bd34e9f8eb4181796e2f1c28'
ADAPTER = '6caf4be6fce09a03c8483d9d8e6e6858ca168ed09ad48021ba61f2f0de9587c7'


def check(ok, message):
    if not ok:
        raise ValueError(message)


def pinned(path, digest):
    raw = path.read_bytes()
    check(sha256(raw).hexdigest() == digest, 'pin mismatch ' + path.name)
    return raw


def stage(tmp):
    policy = V / '041-policy-revision'
    pins = json.loads((REVIEW / 'snapshot-sha256.json').read_bytes())
    for name in ('POLICY-REVISION.md', 'validate.sh', 'tests/test_policy_revision.py',
                 'policy-revision.patch'):
        check(pinned(policy / name, pins[name]) == (REVIEW / name).read_bytes(), name)
    patch = pinned(policy / 'policy-revision.patch', PATCH)
    pinned(REVIEW / 'composed.log',
           'b8504a8a260a8a90cf08a776f59abcca912ca8bc4b48e4bedc20731657fd693b')
    check((REVIEW / 'composed.exit').read_text().strip() == '0', 'composition failed')
    (tmp / 'test_policy_composed.py').write_bytes(pinned(
        REVIEW / 'test_policy_composed.py',
        '84d31198cd953533ba5da89358676131e9efa977e673a0d74c5b8303b12cd45d'))
    paths = [tmp]
    files = set()
    for n in (*range(3, 14), 17, 21, 26, 35):
        folder, = V.glob(f'{n:03}-*')
        dest = tmp / folder.relative_to(ROOT)
        paths.extend([dest, dest / 'tests'])
        files.update(folder.glob('*/*.py'))
        files.update(folder.glob('config/*.yaml'))
    files.update(ROOT / line[6:] for line in patch.decode().splitlines()
                 if line.startswith('--- a/'))
    for src in files:
        dst = tmp / src.relative_to(ROOT)
        dst.parent.mkdir(exist_ok=True, parents=True)
        dst.write_bytes(src.read_bytes())
    subprocess.run(['patch', '--batch', '--fuzz=0', '-p1'], cwd=tmp, input=patch,
                   stdout=subprocess.PIPE, check=True)
    ml = V / '040-ml-candle-integration'
    (tmp / 'adapter.py').write_bytes(pinned(ml / 'ml_candle/adapter.py', ADAPTER))
    return [str(p) for p in paths]


def run():
    with TemporaryDirectory() as directory:
        paths = stage(Path(directory))
        prefix = f'import sys; sys.path[:0]={paths!r}; '
        def child(code):
            return subprocess.run([sys.executable, '-IB', '-c', prefix + code],
                                  cwd=directory, check=True, stdout=subprocess.PIPE).stdout
        child("""import unittest
suite = unittest.defaultTestLoader.loadTestsFromNames([
    'test_policy_composed', 'test_risk_reconciliation.Regression026',
    'test_risk_reconciliation.Risk026'])
result = unittest.TextTestRunner().run(suite)
sys.exit(not (result.testsRun == 18 and result.wasSuccessful() and not result.skipped))
""")
        return json.loads(child(f"import runpy; runpy.run_path({str(Path(__file__).resolve())!r}, run_name='offline_worker')"))


def options(audit):
    def load(name):
        path = 'observed-options/' + name + '.json'
        return json.loads(audit.read(audit.ROOT / path, audit.PINS[path]))
    data, manifest = load('candles'), load('manifest')
    check(manifest['snapshot_sha256'] == audit.PINS['observed-options/candles.json']
          and manifest['rows'] == len(data['rows']), 'option manifest')
    by_time = defaultdict(dict)
    for day, t, expiry, strike, side, lot, *bar in data['rows']:
        if day >= audit.SEEN:
            continue
        check(audit.slot(t)[0] == day and date.fromisoformat(expiry) >= date.fromisoformat(day)
              and strike == int(strike) and strike > 0 and type(lot) is int and lot > 0
              and side in ('CALL', 'PUT'), 'invalid contract')
        audit.validate_bar(*bar)
        key = expiry, int(strike), side, lot
        check(key not in by_time[t], 'duplicate key')
        by_time[t][key] = bar[-1]
    return by_time


def continuity(chain, following):
    # Only a coverage diagnostic. A different strike is never a continuation.
    return sum(key not in following for key in chain)


def observe():
    import adapter as ml
    from core import contracts as c
    from learning import Store
    from neural.model import Memory
    from players import Frame, Leg, Reading
    from players.coordinator import _screen
    from risk_reconciliation import UnifiedCoordinator

    archive = options(ml.audit)
    days = ml.sessions()
    frozen = ml.shadow.freeze({})
    candidate = sha256(Path(__file__).read_bytes() + PATCH.encode()).hexdigest()
    store = Store()
    # No synthetic quote database or independent opening capacity exists.
    engine = UnifiedCoordinator(None, candidate, Memory(()), 65, store)
    counts, reasons, abstain, sides = Counter(), Counter(), Counter(), Counter()
    trace = sha256()
    joined = sha256()
    for day, rows in days.items():
        if len(rows) != 375:
            continue
        for i in range(5, len(rows)):
            t = rows[i][0]
            at = datetime.fromtimestamp(t + 60, c.IST)
            batch = ml.queries(rows[i-5:i+1], t+60)
            trace.update((repr(batch)+'\n').encode())
            results = frozen.evaluate(batch)
            check(results.keys() == ml.shadow.REGISTRY.keys(), 'registry')
            for key, r in results.items():
                expected = 'missing_input' if key in ml.BLOCKED else 'missing_labels'
                check(r.model_id == key and r.shadow_only and r.reason == expected
                      and r.challenger is r.baseline is r.fit_sha256 is None, 'ML changed')
                abstain[key + '/' + r.reason] += 1
            counts['windows'] += 1
            chain = archive.get(t, {})
            counts['windows_with_options'] += bool(chain)
            source = sha256(repr((t, batch, sorted(chain.items()))).encode()).hexdigest()
            frame = Frame(at, candidate, source, (), validated=False)
            screened = []
            for key, close in sorted(chain.items()):
                expiry, strike, side, lot = key
                inst = c.Instrument(date.fromisoformat(expiry), strike,
                                    c.Side.CE if side == 'CALL' else c.Side.PE, lot)
                q = c.FeatureFrame(schema_version=1, timestamp=at, observed_at=at,
                                   available_at=at, candidate_hash=candidate, source_hash=source,
                                   reason_codes=(c.Reason.OBSERVED,), instrument=inst, close=close)
                prior = archive.get(t-60, {}).get(key)
                readings = ()
                if prior is not None:
                    sign = (close > prior) - (close < prior)
                    readings = (Reading('premium', sign if side == 'CALL' else -sign,
                                        at, at, 2, source, 'sign'),)
                signal = _screen(frame, Leg(q, readings, None, None))
                check('listing' in signal.reasons and 'liquidity' in signal.reasons,
                      'unexpected eligibility')
                reasons.update(signal.reasons)
                sides[side] += 1
                screened.append((key, signal.reasons))
            # No attested listing can enter the one-leg-per-side frame.
            result = engine.run(frame, None, None, {}, at)
            check(result.reason == 'data_quality' and not result.events and result.net is None
                  and not engine.player.proposal and not engine.book.position
                  and not engine.book.pending and not engine.state.unresolved, 'unexpected transition')
            counts['data_quality_waits'] += 1
            joined.update(repr((source, sorted((k,r.reason) for k,r in results.items()),
                                screened, result.reason)).encode())
    store.db.close()
    ref = json.loads((V / '040-ml-candle-integration/ML-CANDLE-RESULTS.json').read_bytes())
    check(trace.hexdigest() == ref['query_repr_sha256'] and counts['windows'] == ref['calls'],
          '040 mismatch')
    for t, chain in archive.items():
        if ml.audit.slot(t)[1] < 374:
            counts['next_minute_checks'] += len(chain)
            counts['missing_same_key_next_minute'] += continuity(chain, archive.get(t+60, {}))
    return dict(status='NOT_CERTIFIED', integrated_acceptance=False, release='NO_GO',
                risk_reconciliation='DEFERRED', policy='041 + 035 diagnostic only',
                patch_sha256=PATCH, synthetic_composition_tests_passed=18,
                input_sha256=ml.audit.PINS, candidate_sha256=candidate,
                query_sha256=trace.hexdigest(), joined_sha256=joined.hexdigest(),
                excluded_from_ist=ml.audit.SEEN, index_rows_per_series=sum(map(len,days.values())),
                complete_sessions=sum(len(r)==375 for r in days.values()),
                skipped={k:len(v) for k,v in days.items() if len(v)!=375},
                option_rows=sum(map(len, archive.values())), option_minutes=len(archive),
                counters=counts, screens=sides, overlapping_rejections=reasons,
                abstentions=abstain, predictions=0, verified_contracts=0, observed_quotes=0,
                qualified=0, proposals=0, risk_decisions=0, execution_calls=0,
                estimated_fills=0, held_gaps=0, unresolved_positions=0, closed_positions=0,
                costs_applied_inr=0, net_inr=None,
                blockers=['unverified provider expiry and publication/receipt times',
                          'no bid/ask, capacity, verified liquidity or bracket evidence',
                          'no authenticated labels or adaptation evidence', 'deferred risk acceptance'])


if __name__ == 'offline_worker':
    print(json.dumps(observe()))
elif __name__ == '__main__':
    print(json.dumps(run(), indent=2, sort_keys=True))
