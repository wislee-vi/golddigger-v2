"""One independent first-breakout probe per observed contract-session."""
from collections import Counter, defaultdict
from datetime import datetime, timezone, timedelta
from decimal import Decimal as D
from hashlib import sha256
import json
from pathlib import Path

ROOT = Path('/srv/gdv2-research/inputs/observed-options')
IST = timezone(timedelta(hours=5, minutes=30))
COSTS = ((25, 100), (50, 100), (100, 100), (250, 100), (50, 200))
COLUMNS = 'session bar_start_epoch provisional_expiry strike side lot open high low close'.split()


def bracket(bar, buy):
    o, h, l, _ = bar
    stop, target = buy * D('.90'), buy * D('1.20')
    if o <= stop:
        return 'gap_stop', o
    if o >= target:
        return 'gap_target_capped', target
    if l <= stop:
        return ('both_stop_first' if h >= target else 'stop'), stop
    if h >= target:
        return 'target', target
    return None


def probe(bars, lot):
    # Times are IST minutes since midnight, keyed by interval start.
    record = dict(observed=len(bars), missing_grid=375-len(bars),
                  eligible_windows=0, missing_windows=0, net_inr=None)
    for signal in range(570, 884):
        if any(t not in bars for t in range(signal-6, signal)):
            record['missing_windows'] += 1
            continue
        record['eligible_windows'] += 1
        if bars[signal-1][3] > max(bars[t][3] for t in range(signal-6, signal-1)):
            break
    else:
        return dict(record, status='no_signal')
    entry = signal + 1
    record.update(signal=signal, intended_entry=entry)
    for t in (signal, entry):
        if t not in bars:
            return dict(record, status='missing_bridge' if t == signal else 'missing_entry',
                        first_missing=t)
    buy = bars[entry][0]
    record.update(buy=str(buy))
    for t in range(entry, entry+15):
        if t not in bars:
            return dict(record, status='unresolved', first_missing=t)
        hit = bracket(bars[t], buy)
        if hit:
            reason, sell = hit
            break
    else:
        reason, sell = 'time_close', bars[t][3]
    net = {}
    for bps, fee in COSTS:
        slip = D(bps)/10000
        net[f'{bps}bps_{fee}fee'] = str((sell*(1-slip)-buy*(1+slip))*lot-fee)
    return dict(record, status='complete', exit_bar=t, reason=reason,
                sell=str(sell), net_inr=net)


def study(rows):
    groups = defaultdict(dict)
    minutes = defaultdict(set)
    for day, epoch, expiry, strike, side, lot, *prices in rows:
        stamp = datetime.fromtimestamp(epoch, IST)
        t = stamp.hour*60 + stamp.minute
        if (stamp.date().isoformat() != day or epoch % 60 or not 555 <= t < 930
                or not expiry or strike <= 0 or side not in ('CALL', 'PUT')
                or type(lot) is not int or lot <= 0):
            raise ValueError('invalid key or time')
        key = day, expiry, strike, side, lot
        o, h, l, c = map(D, prices)
        if t in groups[key] or not 0 < l <= min(o,c) <= max(o,c) <= h:
            raise ValueError('duplicate or inconsistent candle')
        groups[key][t] = o, h, l, c
        minutes[day].add(t)
    records = [dict(key=[day, expiry, str(strike), side, lot], **probe(bars, lot))
               for (day, expiry, strike, side, lot), bars in sorted(groups.items())]
    return dict(rows=len(rows), sessions={s:len(v) for s,v in sorted(minutes.items())},
                distinct_keys=len({k[1:] for k in groups}), contract_sessions=len(groups),
                missing_grid=sum(r['missing_grid'] for r in records),
                counts=Counter(r['status'] for r in records),
                exits=Counter(r['reason'] for r in records if 'reason' in r),
                records=records)


def main():
    manifest = json.loads((ROOT/'manifest.json').read_bytes())
    raw = (ROOT/'candles.json').read_bytes()
    digest = sha256(raw).hexdigest()
    if digest != manifest['snapshot_sha256'] or len(raw) > 20_000_000:
        raise ValueError('unexpected snapshot')
    data = json.loads(raw, parse_float=D)
    if data['columns'] != COLUMNS or len(data['rows']) != manifest['rows']:
        raise ValueError('schema or count mismatch')
    result = study(data['rows'])
    if len(result['sessions']) != manifest['sessions']:
        raise ValueError('session mismatch')
    result.update(snapshot_sha256=digest, identity_status=data['identity_status'],
                  use=manifest['use'], estimated_only=True, executable_replay='BLOCKED',
                  liquidity='unknown', certified=False, promotion=False,
                  costs_bps_per_side_and_round_trip_inr=COSTS,
                  rule='first six-close breakout, 15 bars maximum, independent one-lot probes')
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
