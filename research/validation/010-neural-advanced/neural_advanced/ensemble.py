"""Frozen spot-direction research, compatible with validated 007 inputs."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone, time
from hashlib import sha256
from math import atan, cos, dist, exp, prod, sqrt
import re
from statistics import fmean, pstdev

from .calibration import check, fit_temperature, scores, soften
from .drift import shifted

IST = timezone(timedelta(hours=5, minutes=30))
MIN = timedelta(minutes=1)
CLASSES = ('up', 'down', 'range')


def local(t):
    check(type(t) is datetime and t.utcoffset() is not None, 'aware time')
    return t.astimezone(IST)


def digest(x):
    check(type(x) is str and re.fullmatch('[a-f0-9]{64}', x), 'hash')


def features(f, h):
    end = local(f.end)
    digest(f.candidate_hash)
    check(type(h) is int and h in (5, 15, 30, 60, 120)
          and f.instrument == 'NIFTY' and not (end.second or end.microsecond)
          and time(9, 21) <= end.time() <= time(15, 30) and (end+h*MIN).time() <= time(15, 30)
          and end <= local(f.timestamp) < end+MIN, 'invalid spot window')
    x = f.vector
    check(type(x) is tuple and len(x) == 5 and
          all(type(v) in (int, float) and -1 < v <= 2**53 for v in x), 'returns')
    return x


@dataclass(frozen=True)
class Sample:
    end: datetime
    available: datetime
    x: tuple
    value: float
    label: int
    source: str


def snapshot(row, h, candidate):
    f = row.features
    x = features(f, h)
    digest(row.source_hash)
    end, available = local(f.end), local(row.available_at)
    check(f.candidate_hash == candidate and row.horizon == h and
          row.action == 'direction' and row.event == 'move' and
          available >= end+h*MIN and type(row.value) in (float, int)
          and -1 < row.value <= 2**53, 'incompatible outcome')
    band = pstdev(x)*sqrt(h)
    y = 0 if row.value > band else 1 if row.value < -band else 2
    return Sample(end, available, x, row.value, y, row.source_hash)


def distance(a, b, kernel):
    if kernel == 'euclidean':
        return dist(a, b)
    check(kernel == 'fidelity', 'kernel')
    overlap = prod(cos(atan(x)-atan(y))**2 for x, y in zip(a, b))
    return sqrt(max(0., 1-overlap))


def distribution(rows):
    weights = [1., 1., 1.]
    for label, weight in rows:
        weights[label] += weight
    return tuple(w/sum(weights) for w in weights)


def retrieve(train, end, x, kernel):
    best = {}
    for r in train:
        day = r.end.date()
        if not 0 < (end.date()-day).days <= 90 or r.available >= end:
            continue
        d = distance(r.x, x, kernel)
        if d <= .02 and (day not in best or d < best[day][0]):
            best[day] = (d, r)
    return tuple(sorted(best.values(), key=lambda pair: (pair[0], -pair[1].end.date().toordinal()))[:32])


def raw(train, end, x, kernel):
    matches = retrieve(train, end, x, kernel)
    if len(matches) < 10:
        return None, matches, 'low_support' if matches else 'out_of_distribution'
    if (end.date()-max(r.end.date() for _, r in matches)).days > 30:
        return None, matches, 'stale_history'
    votes = distribution((r.label, 1) for _, r in matches)
    radial = distribution((r.label, exp(-.5*(d/.005)**2)) for d, r in matches)
    return tuple((a+b)/2 for a, b in zip(votes, radial)), matches, 'ok'


def daily(rows):
    return tuple({r.end.date(): r for r in rows}.values())


@dataclass(frozen=True)
class Study:
    train: tuple
    calibration: tuple
    start: datetime
    horizon: int
    candidate: str
    kernel: str
    temperature: float | None
    drift: bool
    version: str

    def predict(self, query):
        x = features(query, self.horizon)
        end = local(query.end)
        check(end >= self.start and query.candidate_hash == self.candidate, 'wrong fold')
        p, matches, reason = raw(self.train, end, x, self.kernel)
        if self.temperature is None:
            reason = 'insufficient_calibration'
        elif end-self.start >= timedelta(days=14):
            reason = 'expired_model'
        elif (end.date()-self.calibration[-1].end.date()).days > 14:
            reason = "stale_calibration"
        elif self.drift:
            reason = 'drift'
        result = dict(version=self.version, end=end, available_at=local(query.timestamp),
                      expires=end+self.horizon*MIN, horizon=self.horizon,
                      sessions=len(matches), evidence=tuple((r.end, r.source, d)
                                                           for d, r in matches),
                      probabilities=None, abstain=True, reason=reason)
        if reason != 'ok':
            return result
        p = soften(p, self.temperature)
        moves = sorted(r.value for _, r in matches)
        result.update(probabilities=p, uncertainty=1-max(p), bias=p[0]-p[1],
                      expected=fmean(moves),
                      quantiles=tuple(moves[int(q*(len(moves)-1))] for q in (.05,.5,.95)),
                      abstain=max(p) < .60, reason='uncertain' if max(p) < .60 else 'ok')
        return result


def fit(rows, horizon, candidate, calibration_start, test_start, kernel='euclidean'):
    """Both boundaries are predeclared IST midnights. One calendar day embargo."""
    digest(candidate)
    a, b = local(calibration_start), local(test_start)
    check(a.time() == b.time() == time() and a < b and
          kernel in ('euclidean', 'fidelity') and type(rows) is tuple and
          0 < len(rows) <= 4096, 'fold')
    data = sorted((snapshot(r, horizon, candidate) for r in rows), key=lambda r: r.end)
    check(data[-1].end < b and len({r.end for r in data}) == len(data), 'holdout or duplicate')
    gap = timedelta(days=1)
    train = tuple(r for r in data if r.available < a-gap)
    cal = daily(r for r in data if a <= r.end and r.available < b-gap)
    samples = []
    supported = []
    for r in cal:
        p, _, _ = raw(train, r.end, r.x, kernel)
        if p is not None:
            supported.append(r)
            samples.append((p, r.label))
    temperature = fit_temperature(tuple(samples)) if len(samples) >= 10 else None
    ref = daily(train)
    drift = False
    if temperature is not None:
        for statistic in (fmean, pstdev):
            drift |= shifted(tuple(statistic(r.x) for r in ref),
                             tuple(statistic(r.x) for r in cal[-10:]))
    version = sha256(repr(('advanced-v1', candidate, horizon, kernel, a, b,
                           train, cal, temperature)).encode()).hexdigest()
    return Study(train, tuple(supported), b, horizon, candidate, kernel, temperature, drift, version)


def compare(baseline, challenger, rows, as_of):
    """Paired development scores only. No selection or change to either model."""
    check(baseline.kernel == 'euclidean' and challenger.kernel == 'fidelity'
          and all(getattr(baseline, k) == getattr(challenger, k)
                  for k in ('train', 'calibration', 'start', 'horizon', 'candidate'))
          and type(rows) is tuple and 0 < len(rows) <= 4096, 'unmatched study')
    cutoff = local(as_of)
    prior = distribution((r.label, 1) for r in daily(baseline.train))
    paired = {k: [] for k in ('euclidean', 'fidelity', 'prior', 'persistence')}
    coverage = [0, 0]
    seen = set()
    for row in rows:
        r = snapshot(row, baseline.horizon, baseline.candidate)
        check(r.available < cutoff and r.end.date() not in seen, 'late or duplicate session')
        seen.add(r.end.date())
        outputs = [m.predict(row.features) for m in (baseline, challenger)]
        for i, out in enumerate(outputs):
            coverage[i] += int(not out['abstain'])
        if any(o['probabilities'] is None for o in outputs):
            continue
        trend = sum(r.x)
        persistence = distribution([(0 if trend > 0 else 1 if trend < 0 else 2, 1)])
        for group, p in zip(paired.values(), (outputs[0]['probabilities'],
                                             outputs[1]['probabilities'], prior, persistence)):
            group.append((p, r.label))
    return dict(status='human_approval_required', baseline=baseline.version,
                challenger=challenger.version, sessions=len(rows),
                coverage=tuple(n/len(rows) for n in coverage),
                scores={k: scores(tuple(v)) if v else None for k, v in paired.items()})


@dataclass(frozen=True)
class Decision:
    end: datetime
    versions: tuple
    direction: str
    reason: str
    last_change: datetime | None
    forecasts: tuple


def decide(models, query, *, allowed, previous=None):
    check(type(models) is tuple and 1 <= len(models) <= 5 and
          len({m.horizon for m in models}) == len(models), 'horizons')
    versions = tuple(m.version for m in models)
    end = local(query.end)
    if previous is not None:
        check(previous.versions == versions and previous.end < end and
              previous.end.date() == end.date(), 'replay order or version')
    outputs = tuple(m.predict(query) for m in models)
    last = previous.last_change if previous else None
    old = previous.direction if previous else 'unknown'

    def state(direction, reason):
        change = end if direction != 'unknown' and direction != old else last
        return Decision(end, versions, direction, reason, change, outputs)

    if allowed is not True:
        return state('unknown', 'veto')
    for out in outputs:
        if out['abstain']:
            return state('unknown', out['reason'])
    ps = [o['probabilities'] for o in outputs]
    winners = {CLASSES[p.index(max(p))] for p in ps}
    if len(winners) != 1:
        return state('unknown', 'conflict')
    winner = winners.pop()
    if winner != old:
        if last and end-last < 3*MIN:
            return state('unknown', 'cooldown')
        if min(map(max, ps)) < .70:
            return state('unknown', 'hysteresis')
    return state(winner, 'consensus')
