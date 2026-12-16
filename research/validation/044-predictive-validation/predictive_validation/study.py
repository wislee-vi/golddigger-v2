"""Closed-minute retrospective NIFTY diagnostic. Standard library only."""
import hashlib
import json
import math
import random
import statistics
from datetime import datetime, timedelta, timezone
from pathlib import Path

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
        if dt.date().isoformat() >= CUTOFF:
            break
        minute = dt.hour * 60 + dt.minute - 555
        if (type(t) != int or t <= last or t % 60 or not 0 <= minute < 375
                or not 0 < l <= min(o, c) <= max(o, c) <= h < math.inf):
            raise ValueError('invalid or unordered minute')
        days.setdefault(dt.date().isoformat(), {})[minute] = c
        last = t
    return days



CUTOFF = '2026-11-25'
HORIZONS = (5, 15, 30, 60, 120)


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
                brier=brier/n, log_loss=loss/n, range_rate=calls[2]/n,
                directional_coverage=sum(calls[:2])/n, calls=calls)



def partitions(dates):
    if len(dates) != 56 or dates != sorted(set(dates)) or dates[-1] >= CUTOFF:
        raise ValueError('unexpected development dates')
    return [dict(train=dates[:i-13], tune=dates[i-12:i-7],
                 calibration=dates[i-6:i-1], evaluation=dates[i:i+8],
                 embargo=[dates[i-13], dates[i-7], dates[i-1]])
            for i in (31, 39, 47)]


def fit(train, tune, calibration):
    transform = standardize(train)
    def scaled(rows):
        return [(transform(x), y) for x, y in rows]

    train, tune, calibration = map(scaled, (train, tune, calibration))
    prior = distribution([1+sum(y == j for _, y in train) for j in CLASSES])
    models = {'majority': lambda x: prior}
    grid = {l2: logistic(train, l2) for l2 in (.1, .01)}
    losses = {l2: -sum(math.log(model(x)[y]) for x, y in tune)/len(tune)
              for l2, model in grid.items()}
    selected = min(losses, key=losses.get)
    models['logistic'] = grid[selected]
    for width in (.4, .8):
        models[f'fidelity_{width}'] = challenger(train, width)
    temperatures = {k: calibrate(m, calibration) for k, m in models.items()}
    predictors = {k: (lambda x, model=m, t=temperatures[k]: soften(model(transform(x)), t))
                  for k, m in models.items()}
    return predictors, dict(logistic_l2=selected, temperatures=temperatures)


def metrics(pairs):
    result = score(pairs)
    bins = [[0, 0., 0] for _ in range(10)]
    accepted = []
    for p, y in pairs:
        confidence = max(p)
        b = bins[min(9, int(confidence*10))]
        b[0] += 1
        b[1] += confidence
        b[2] += p.index(confidence) == y
        if confidence >= .6:
            accepted.append((p, y))
    return dict(**result, ece=sum(abs(s-c) for _, s, c in bins)/len(pairs),
                abstention=1-len(accepted)/len(pairs), accepted=len(accepted),
                selective_accuracy=score(accepted)['accuracy'] if accepted else None)


def interval(values):
    rng = random.Random(13)
    draws = sorted(sum(rng.choices(values, k=len(values)))/len(values) for _ in range(2000))
    return [draws[49], draws[1949]]


def compare(days, plan, h):
    data = {d: list(examples(day, h)) for d, day in days.items()}
    daily = {}
    folds = []
    for fold in plan:
        def rows(key):
            return [row for d in fold[key] for row in data[d]]
        models, settings = fit(rows('train'), rows('tune'), rows('calibration'))
        scores = {}
        for name, predict in models.items():
            groups = [[(predict(x), y) for x, y in data[d]] for d in fold['evaluation']]
            daily.setdefault(name, []).extend(groups)
            scores[name] = metrics([pair for group in groups for pair in group])
        folds.append(dict(settings=settings, metrics=scores,
                          counts={k: len(rows(k)) for k in fold}))
    pooled = {}
    baseline = [score(g) for g in daily['logistic']]
    for name, groups in daily.items():
        summary = metrics([pair for group in groups for pair in group])
        by_day = [score(g) for g in groups]
        summary['accuracy_95'] = interval([s['accuracy'] for s in by_day])
        summary['minus_logistic_95'] = {
            k: interval([s[k]-b[k] for s, b in zip(by_day, baseline)])
            for k in ('accuracy', 'log_loss')}
        pooled[name] = summary
    return dict(folds=folds, pooled=pooled)


def run():
    manifest = read('manifest', MANIFEST)
    days, vix = (sessions(s, manifest[s]) for s in ('nifty', 'vix'))
    if days.keys() != vix.keys() or any(days[d].keys() != vix[d].keys() for d in days):
        raise ValueError('unaligned archives')
    excluded = {d: len(day) for d, day in days.items() if len(day) != 375}
    complete = {d: day for d, day in days.items() if d not in excluded}
    plan = partitions(list(complete))
    return dict(status='EXPLORATORY_ONLY_NOT_CERTIFIED', independent_holdout=False,
                authenticated_labels=0, promotion=False, cutoff_exclusive=CUTOFF,
                method_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                manifest_sha256=MANIFEST, snapshots={s: manifest[s]['snapshot_sha256']
                                                    for s in ('nifty', 'vix')},
                excluded_partial=excluded, classes=['up', 'down', 'range'], folds=plan,
                unavailable=dict(premium_error=None, entry_quality=None, exit_quality=None,
                                 profitability=None, independent_performance=None),
                gates=['Untouched sessions and authenticated availability/revision history',
                       'Verified contract continuity, IV and premium targets',
                       'Qualified decisions, position paths, quotes, fills and reconciled costs'],
                horizons_minutes={h: compare(complete, plan, h) for h in HORIZONS})


if __name__ == '__main__':
    print(json.dumps(run(), indent=2, allow_nan=False))
