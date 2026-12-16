"""Closed-minute retrospective NIFTY diagnostic. Standard library only."""
import hashlib
import json
import math
import random
import statistics
from datetime import datetime, timedelta, timezone
from pathlib import Path
from time import perf_counter_ns

ROOT = Path('/srv/gdv2-research/inputs/observed-index')
IST = timezone(timedelta(hours=5, minutes=30))
CLASSES = range(3)
MANIFEST = 'a1a59925811fdc3454dbd675fabf6d588341f39e2b3abcf11648130b1b275446'


def read(name, digest):
    raw = (ROOT / (name + '.json')).read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError('snapshot mismatch')
    return json.loads(raw)


def sessions(name, meta):
    data = read(name, meta['snapshot_sha256'])
    if data['series'] != name or data['timestamp_convention'] != 'bar start epoch seconds':
        raise ValueError('metadata')
    days = {}
    last = -1
    for t, o, h, l, c in data['rows']:
        dt = datetime.fromtimestamp(t, IST)
        minute = dt.hour * 60 + dt.minute - 555
        if (type(t) != int or t <= last or t % 60 or not 0 <= minute < 375
                or not 0 < l <= min(o, c) <= max(o, c) <= h < math.inf):
            raise ValueError('invalid or unordered minute')
        days.setdefault(dt.date().isoformat(), {})[minute] = c
        last = t
    if len(days) != meta['sessions'] or len(data['rows']) != meta['rows']:
        raise ValueError('count mismatch')
    return days


def split(dates):
    n = len(dates)
    a, b = n * 3 // 5, n * 4 // 5
    if n < 60 or sorted(set(dates)) != dates:
        raise ValueError('insufficient or unordered sessions')
    return dict(train=dates[:a], embargo1=dates[a:a+1], calibration=dates[a+1:b],
                embargo2=dates[b:b+1], test=dates[b+1:])


def examples(day, horizon):
    # Index i starts at 09:15 + i minutes. Decision at i + 1.
    for i in range(5, 375 - horizon, horizon):
        if not all(j in day for j in range(i-5, i+horizon+1)):
            continue
        x = tuple(day[j]/day[j-1]-1 for j in range(i-4, i+1))
        band = statistics.pstdev(x) * math.sqrt(horizon)
        move = day[i+horizon]/day[i]-1
        yield x, 0 if move > band else 1 if move < -band else 2


def distribution(weights):
    total = sum(weights)
    return tuple(w/total for w in weights)


def angles(x):
    return tuple(math.atan(10000*v) for v in x)


def fidelity(a, b):
    return math.prod(math.cos(u-v)**2 for u, v in zip(a, b))


def fit(rows):
    counts = [1., 1., 1.]
    for _, y in rows:
        counts[y] += 1
    prior = distribution(counts)
    k = min(128, len(rows))
    anchors = [(angles(x), y) for x, y in
               (rows[i*len(rows)//k] for i in range(k))]

    def similarity(x):
        query = angles(x)
        votes = [1., 1., 1.]
        for a, y in anchors:
            votes[y] += fidelity(query, a)
        return distribution(votes)

    return {'majority': lambda x: prior, 'fidelity': similarity}


def soften(p, t):
    return distribution([v**(1/t) for v in p])


def calibrate(model, rows):
    pairs = [(model(x), y) for x, y in rows]
    return min((1., 1.5, 2., 4., .75),
               key=lambda t: -sum(math.log(soften(p, t)[y]) for p, y in pairs))


def score(pairs):
    matrix = [[0]*3 for _ in CLASSES]
    brier = loss = 0.
    for p, y in pairs:
        matrix[y][p.index(max(p))] += 1
        brier += sum((v - (j == y))**2 for j, v in enumerate(p))
        loss -= math.log(p[y])
    n = len(pairs)
    recalls = [r[i]/sum(r) for i, r in enumerate(matrix) if sum(r)]
    calls = [sum(r[j] for r in matrix) for j in CLASSES]
    return dict(n=n, confusion=matrix, accuracy=sum(matrix[i][i] for i in CLASSES)/n,
                balanced_accuracy=statistics.mean(recalls) if len(recalls)==3 else None,
                brier=brier/n, log_loss=loss/n, abstention=calls[2]/n,
                directional_coverage=sum(calls[:2])/n, calls=calls)


def evaluate(model, calibration, test):
    t = calibrate(model, calibration)
    times, daily = [], []
    for rows in test:
        pairs = []
        for x, y in rows:
            start = perf_counter_ns()
            p = soften(model(x), t)
            times.append(perf_counter_ns()-start)
            pairs.append((p, y))
        daily.append(pairs)
    result = score(sum(daily, []))
    result.update(temperature=t, latency_us_median=statistics.median(times)/1000,
                  latency_us_p95=sorted(times)[math.ceil(.95*len(times))-1]/1000)
    return result, [score(day)['accuracy'] for day in daily]


def uncertainty(a, b):
    rng = random.Random(18)
    draws = [rng.choices(range(len(a)), k=len(a)) for _ in range(2000)]
    def interval(values):
        means = sorted(sum(values[i] for i in draw)/len(a) for draw in draws)
        return [means[49], means[1949]]
    return dict(majority=interval(a), fidelity=interval(b),
                fidelity_minus_majority=interval([y-x for x, y in zip(a, b)]))


def study(days, folds, h):
    groups = {key: [list(examples(days[d], h)) for d in folds[key]]
              for key in ('train', 'calibration', 'test')}
    train = sum(groups['train'], [])
    calibration = sum(groups['calibration'], [])
    result = {'counts_up_down_range': {
        key: [sum(y == j for day in group for _, y in day) for j in CLASSES]
        for key, group in groups.items()}, 'anchors': min(128, len(train))}
    daily = {}
    for name, model in fit(train).items():
        result[name], daily[name] = evaluate(model, calibration, groups['test'])
    result['accuracy_session_bootstrap_95'] = uncertainty(daily['majority'], daily['fidelity'])
    return result


def run():
    manifest = read('manifest', MANIFEST)
    days, vix = (sessions(s, manifest[s]) for s in ('nifty', 'vix'))
    if days.keys() != vix.keys() or any(days[d].keys() != vix[d].keys() for d in days):
        raise ValueError('unaligned archives')
    folds = split([d for d in days if len(days[d]) == 375])
    return dict(scope='Retrospective diagnostic only. Original vintages and revisions unavailable. '
                'Not certified point-in-time, option P&L or evidence of quantum advantage.',
                manifest=manifest, manifest_sha256=MANIFEST, folds=folds,
                excluded_partial={d: len(v) for d, v in days.items() if len(v)!=375},
                classes=['up','down','range'],
                horizons_minutes={h: study(days, folds, h) for h in (5,15,30,60,120)})


if __name__ == '__main__':
    print(json.dumps(run(), indent=2, allow_nan=False))
