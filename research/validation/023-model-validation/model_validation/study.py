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



CUTOFF = '2026-11-25'
HORIZONS = (5, 15, 30, 60, 120)


def partitions(dates):
    if dates != sorted(set(dates)):
        raise ValueError('unordered dates')
    dev = [d for d in dates if d < CUTOFF]
    seen = dates[len(dev):]
    if len(dev) != 56 or len(seen) != 13 or seen[0] != CUTOFF:
        raise ValueError('unexpected archive split')

    def fold(i, evaluation):
        return dict(train=dev[:i-13], tune=dev[i-12:i-7],
                    calibration=dev[i-6:i-1], evaluation=evaluation,
                    purge=[dev[i-13], dev[i-7], dev[i-1]])

    return dict(development=[fold(i, dev[i:i+8]) for i in (31, 39, 47)],
                seen_descriptive=fold(56, seen))


def examples(day, h):
    for i in range(5, 375-h, h):
        start = max(0, i-60)
        if not all(j in day for j in range(start, i+h+1)):
            continue
        returns = [day[j]/day[j-1]-1 for j in range(start+1, i+1)]
        sigma = statistics.pstdev(returns[-5:])
        band = sigma * math.sqrt(h)
        move = day[i+h]/day[i]-1
        scale = statistics.pstdev(returns)
        x = (math.log((sigma+1e-5)/(scale+1e-5)), math.log1p(scale*10000),
             sum(returns[-5:])/(scale+1e-5), i/375)
        yield x, 0 if move > band else 1 if move < -band else 2


def standardize(rows):
    columns = list(zip(*(x for x, _ in rows)))
    stats = [(statistics.mean(c), statistics.pstdev(c) or 1) for c in columns]

    def transform(x):
        return tuple(max(-4, min(4, (v-m)/s)) for v, (m, s) in zip(x, stats))
    return transform


def logistic(rows, penalty):
    # Full batch gradient descent on mean cross entropy plus L2/2.
    data = [((1., *x), y) for x, y in rows]
    weights = [[0.]*5 for _ in CLASSES]

    def predict(x):
        logits = [sum(a*b for a, b in zip(w, x)) for w in weights]
        peak = max(logits)
        return distribution([math.exp(z-peak) for z in logits])

    for _ in range(60):
        grad = [[0.]*5 for _ in CLASSES]
        for x, y in data:
            for j, p in enumerate(predict(x)):
                error = p - (j == y)
                for k, v in enumerate(x):
                    grad[j][k] += error*v
        for w, g in zip(weights, grad):
            for k, v in enumerate(g):
                w[k] -= .6*(v/len(data) + (penalty*w[k] if k else 0))
    return lambda x: predict((1., *x))


def challenger(rows, width):
    def encode(x):
        return tuple(math.atan(v)*width for v in x)

    count = min(128, len(rows))
    anchors = [(encode(x), y) for x, y in
               (rows[i*len(rows)//count] for i in range(count))]

    def predict(x):
        a = encode(x)
        votes = [1.]*3
        for b, y in anchors:
            votes[y] += fidelity(a, b)
        return distribution(votes)
    return predict


def distribution(weights):
    total = sum(weights)
    return tuple(w/total for w in weights)


def fidelity(a, b):
    return math.prod(math.cos(u-v)**2 for u, v in zip(a, b))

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
    support = [sum(r) for r in matrix]
    f1 = [2*matrix[i][i]/(support[i]+calls[i]) if support[i]+calls[i] else 0
          for i in CLASSES]
    return dict(n=n, confusion=matrix, accuracy=sum(matrix[i][i] for i in CLASSES)/n,
                support=support, macro_f1=statistics.mean(f1),
                balanced_accuracy=statistics.mean(recalls) if len(recalls)==3 else None,
                brier=brier/n, log_loss=loss/n, abstention=calls[2]/n,
                directional_coverage=sum(calls[:2])/n, calls=calls)



def fit(train, tune, calibration):
    transform = standardize(train)
    train, tune, calibration = [
        [(transform(x), y) for x, y in group] for group in (train, tune, calibration)]
    prior = distribution([1+sum(y == j for _, y in train) for j in CLASSES])
    models = {}
    for name, factory, grid in [('majority', lambda rows, _: lambda x: prior, (0,)),
                                ('logistic', logistic, (.1, .01)),
                                ('fidelity', challenger, (.4, .8))]:
        candidates = {v: factory(train, v) for v in grid}
        losses = {v: -sum(math.log(model(x)[y]) for x, y in tune)/len(tune)
                  for v, model in candidates.items()}
        best = min(losses, key=losses.get)
        model = candidates[best]
        temp = calibrate(model, calibration)
        models[name] = (lambda x, m=model, t=temp: soften(m(transform(x)), t),
                        dict(selected=best, tuning_log_loss=losses, temperature=temp))
    return models


def flatten(groups):
    return [item for group in groups for item in group]


def evaluate(data, fold):
    def rows(key):
        return flatten(data[d] for d in fold[key])

    start = perf_counter_ns()
    models = fit(rows('train'), rows('tune'), rows('calibration'))
    report = dict(fit_and_selection_seconds=(perf_counter_ns()-start)/1e9,
                  counts={k: len(rows(k)) for k in ('train', 'tune', 'calibration')})
    daily = {}
    for name, (predict, settings) in models.items():
        times = []
        daily[name] = []
        for d in fold['evaluation']:
            pairs = []
            for x, y in data[d]:
                start = perf_counter_ns()
                p = predict(x)
                times.append(perf_counter_ns()-start)
                pairs.append((p, y))
            daily[name].append(pairs)
        report[name] = dict(**settings, **score(flatten(daily[name])),
                            median_us=statistics.median(times)/1000,
                            p95_us=sorted(times)[math.ceil(.95*len(times))-1]/1000)
    return report, daily


def summarize(folds):
    daily = {name: flatten(f[name] for f in folds) for name in folds[0]}
    result = {name: score(flatten(group)) for name, group in daily.items()}
    rng = random.Random(23)
    intervals = {}
    for a, b in [('logistic', 'majority'), ('fidelity', 'logistic')]:
        differences = [score(x)['log_loss']-score(y)['log_loss']
                       for x, y in zip(daily[a], daily[b])]
        n = len(differences)
        draws = sorted(sum(rng.choices(differences, k=n))/n for _ in range(2000))
        intervals[a+'_minus_'+b] = [draws[49], draws[1949]]
    result['paired_session_log_loss_95'] = intervals
    return result


def run():
    start = perf_counter_ns()
    manifest = read('manifest', MANIFEST)
    days, vix = (sessions(s, manifest[s]) for s in ('nifty', 'vix'))
    if days.keys() != vix.keys() or any(days[d].keys() != vix[d].keys() for d in days):
        raise ValueError('unaligned archives')
    plan = partitions([d for d in days if len(days[d]) == 375])
    results = {}
    for h in HORIZONS:
        data = {d: list(examples(day, h)) for d, day in days.items()
                if len(day) == 375 and d < CUTOFF}
        reports, predictions = zip(*(evaluate(data, f) for f in plan['development']))
        results[h] = dict(development=summarize(predictions), folds=reports)
        seen = plan['seen_descriptive']
        data.update({d: list(examples(days[d], h)) for d in seen['evaluation']})
        report, daily = evaluate(data, seen)
        report['paired_session_log_loss_95'] = summarize([daily])['paired_session_log_loss_95']
        results[h]['seen_descriptive'] = report
    return dict(scope='Research only. Prior 018 test seen. Confirmation requires new untouched data.',
                classes=['up', 'down', 'range'], partitions=plan, manifest_sha256=MANIFEST,
                manifest=manifest, excluded_partial={d: len(v) for d, v in days.items() if len(v)!=375},
                horizons_minutes=results, elapsed_seconds=(perf_counter_ns()-start)/1e9)


if __name__ == '__main__':
    print(json.dumps(run(), indent=2, allow_nan=False))
