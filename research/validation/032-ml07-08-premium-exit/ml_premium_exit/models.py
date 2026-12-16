"""Frozen paired estimators for synthetic 15-minute observations."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from math import atan, cos, sin, exp, sqrt, isfinite, ceil, fsum, dist
from statistics import mean

HORIZON = timedelta(minutes=15)
GAP = timedelta(hours=1)
LEVELS = (.1, .5, .9)


@dataclass(frozen=True)
class Contract:
    venue: str
    underlying: str
    instrument: str
    expiry: datetime
    strike_ticks: int
    side: str
    lot: int


@dataclass(frozen=True)
class Snapshot:
    contract: Contract
    as_of: datetime
    available: datetime
    premium: float
    iv: float
    spot_ticks: float
    peak: float  # observed through as_of


@dataclass(frozen=True)
class Label:
    contract: Contract
    origin: datetime
    end: datetime
    matured: datetime
    premium: float


def _utc(t):
    return type(t) is datetime and t.tzinfo is timezone.utc


def _positive(v):
    return type(v) in (int, float) and 1e-6 <= v <= 1e9 and isfinite(v)


def _valid(x):
    if type(x) is not Snapshot or type(x.contract) is not Contract:
        return False
    c = x.contract
    return (all(type(s) is str and 0 < len(s) <= 64 and s == s.strip() and s
                for s in (c.venue, c.underlying, c.instrument))
            and c.side in ('CE', 'PE')
            and all(type(v) is int and _positive(v) for v in (c.strike_ticks, c.lot))
            and all(_utc(t) for t in (x.available, x.as_of, c.expiry))
            and x.available <= x.as_of and c.expiry - x.as_of >= HORIZON
            and all(_positive(v) for v in (x.premium, x.iv, x.spot_ticks, x.peak))
            and x.iv <= 10 and x.peak >= x.premium)


def _split(xs, ys, calibration, test, as_of):
    if not all(_utc(t) for t in (calibration, test, as_of)) or not calibration < test <= as_of:
        raise ValueError('ordered UTC cutoffs required')
    if any(t.hour or t.minute or t.second or t.microsecond for t in (calibration, test)):
        raise ValueError("session boundaries must be UTC midnight")
    if any(type(a) not in (tuple, list) or len(a) > 128 for a in (xs, ys)) or len(xs) != len(ys):
        raise ValueError('at most 128 aligned observations')
    parts = ([], [], [])
    previous = None
    for x, y in zip(xs, ys):
        if not _valid(x) or type(y) is not Label:
            return None
        t = x.as_of
        if previous and previous.date() >= t.date():
            raise ValueError('one observation per UTC session in chronological order')
        previous = t
        if (type(y.contract) is not Contract or y.contract != x.contract
                or not all(_utc(v) for v in (y.origin, y.end, y.matured))
                or y.origin != t or y.end - t != HORIZON or y.matured < y.end
                or y.matured > as_of or not _positive(y.premium)):
            return None
        i = int(t.date() >= calibration.date()) + int(t.date() >= test.date())
        if i < 2 and (calibration, test)[i] - y.matured <= GAP:
            continue
        parts[i].append((x, y))
    return parts


def _features(x):
    sign = 1 if x.contract.side == 'CE' else -1
    return (x.premium, x.iv, sign * (x.spot_ticks / x.contract.strike_ticks - 1),
            x.peak - x.premium, (x.contract.expiry - x.as_of).total_seconds()/86400)


def _map(z, quantum):
    if not quantum:
        return (1., *z)
    # Ry(2 theta) product-state Z, X and adjacent ZZ expectations.
    a = tuple(cos(2*atan(v)) for v in z)
    return (1., *a, *(sin(2*atan(v)) for v in z),
            *(u*v for u, v in zip(a, a[1:])))


def _kernel(x, y, quantum):
    if not quantum:
        return exp(-dist(x, y)**2)
    k = 1.
    for u, v in zip(x, y):
        k *= cos(atan(u)-atan(v))**2
    return k


def _dot(a, b):
    return fsum(x*y for x, y in zip(a, b))


def _ridge(z, targets, quantum):
    # Cholesky of K + 0.05 I. Fail closed on unstable pivots.
    L = []
    b = []
    for i, x in enumerate(z):
        row = []
        for j in range(i):
            row.append((_kernel(x, z[j], quantum)-_dot(row, L[j]))/L[j][j])
        pivot = 1.05 - _dot(row, row)
        if not isfinite(pivot) or pivot <= 1e-10:
            raise ArithmeticError('unstable Gram matrix')
        b.append((targets[i]-_dot(row, b))/sqrt(pivot))
        L.append(row+[sqrt(pivot)])
    for i in reversed(range(len(b))):
        b[i] = (b[i]-fsum(L[j][i]*b[j] for j in range(i+1, len(b))))/L[i][i]
    return tuple(b)


def _loss(error, q):
    return max(q*error, (q-1)*error)


def _quantile(X, y, q):
    # Full batch pinball subgradient, retain lowest training loss iterate.
    w = (0.,)*len(X[0])
    best = float('inf')
    for step in range(256):
        errors = [v-_dot(w, r) for r, v in zip(X, y)]
        score = fsum(_loss(e, q) for e in errors)
        if score < best:
            best, result = score, w
        g = [q if e > 0 else q-1 if e < 0 else 0 for e in errors]
        rate = .25/(len(y)*sqrt(step+1))
        w = tuple(v+rate*_dot(g, col) for v, col in zip(w, zip(*X)))
    return result


def _ordered(values):
    return tuple(sorted(max(0., v) for v in values))


def _target(x, y):
    return max(0., x.peak-y.premium)


@dataclass(frozen=True)
class Model:
    quantum: bool
    start: datetime
    scale: tuple
    anchors: tuple
    center: float
    alpha: tuple
    unit: float
    weights: tuple
    padding: float = 0.

    def _raw(self, x):
        z = _transform(x, self.scale)
        k = (_kernel(z, a, self.quantum) for a in self.anchors)
        price = max(0., self.center + _dot(k, self.alpha))
        phi = _map(z, self.quantum)
        return price, _ordered(self.unit*_dot(phi, w) for w in self.weights)

    def predict(self, x, *, as_of):
        """Return ML07 price and ML08 calibrated endpoints around median, or None."""
        if not _valid(x) or not _utc(as_of) or x.as_of != as_of or as_of < self.start:
            return None
        p, (lo, mid, hi) = self._raw(x)
        return p, (max(0., lo-self.padding), mid, hi+self.padding)


def _transform(x, scale):
    return tuple(max(-3., min(3., (v-m)/s)) for v, (m, s) in zip(_features(x), scale))


def fit(xs, ys, *, calibration, test, as_of):
    """Supply only pre-test data, known at test start. Return both models or abstain."""
    if not _utc(test) or not _utc(as_of) or as_of != test or not _utc(calibration) or calibration >= test:
        raise ValueError('fit as of test start')
    if type(xs) not in (tuple, list) or len(xs) > 128:
        raise ValueError('sample bound')
    if any(not _valid(x) or x.as_of.date() >= test.date() for x in xs):
        return None
    # Use common partition validation with fit-time maturity cutoff.
    parts = _split(xs, ys, calibration, test, as_of)
    if not parts:
        return None
    train, cal, _ = parts
    if len(train) < 20 or len(cal) < 9:
        return None
    scale = tuple((mean(c), max(1e-6, (max(c)-min(c))/2))
                  for c in zip(*(_features(x) for x, _ in train)))
    z = tuple(_transform(x, scale) for x, _ in train)
    center = mean(y.premium for _, y in train)
    target = [_target(x, y) for x, y in train]
    unit = max(1., max(target))
    models = {}
    for quantum, name in ((False, 'classical'), (True, 'inspired')):
        X = [_map(a, quantum) for a in z]
        weights = tuple(_quantile(X, [v/unit for v in target], q) for q in LEVELS)
        try:
            alpha = _ridge(z, [y.premium-center for _, y in train], quantum)
        except ArithmeticError:
            return None
        args = quantum, test, scale, z, center, alpha, unit, weights
        model = Model(*args)
        scores = []
        for x, y in cal:
            lo, _, hi = model._raw(x)[1]
            v = _target(x, y)
            scores.append(max(0., lo-v, v-hi))
        models[name] = Model(*args, sorted(scores)[ceil(.8*(len(cal)+1))-1])
    return models


def evaluate(xs, ys, *, calibration, test, as_of):
    """Retrospective synthetic diagnostics only."""
    parts = _split(xs, ys, calibration, test, as_of)
    if not parts or len(parts[2]) < 5:
        return None
    history = parts[0]+parts[1]
    models = fit([x for x, _ in history], [y for _, y in history],
                 calibration=calibration, test=test, as_of=test)
    if not models:
        return None
    report = {}
    for name, model in models.items():
        rows = []
        for x, y in parts[2]:
            prediction = model.predict(x, as_of=x.as_of)
            if prediction is None:
                return None
            p, (lo, _, hi) = prediction
            raw = model._raw(x)[1]
            v = _target(x, y)
            rows.append((abs(p-y.premium), mean(_loss(v-a, q) for a, q in zip(raw, LEVELS)),
                         raw[0] <= v <= raw[2], lo <= v <= hi, hi-lo))
        report[name] = dict(zip(('mae','pinball','raw_coverage','coverage','width'),
                                map(mean, zip(*rows))), padding=model.padding,
                            counts=tuple(map(len, parts)))
    return report
