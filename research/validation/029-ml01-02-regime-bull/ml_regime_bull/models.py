"""Bounded, deterministic ML01 and ML02 synthetic research experiments."""
from dataclasses import dataclass, replace
from math import cos, exp, isfinite, sqrt, tanh

CLASSES = {"ML01": ("down", "range", "up"), "ML02": ("no", "yes")}
UNKNOWN = "unknown"
LIMIT = 128
PASSES = 40


@dataclass(frozen=True)
class Snapshot:
    session: int
    as_of: int
    # Six consecutive completed observations (availability tick, close).
    history: tuple


@dataclass(frozen=True)
class Outcome:
    as_of: int
    matured: int
    label: str


def _tick(t):
    if type(t) is not int or not 0 <= t < 2**63:
        raise ValueError("invalid timestamp or session")


def _number(v, low, high):
    if type(v) not in (int, float) or not low <= v <= high or not isfinite(v):
        raise ValueError("invalid numeric input")


def features(s):
    if not isinstance(s, Snapshot):
        raise ValueError("snapshot required")
    _tick(s.session)
    _tick(s.as_of)
    if type(s.history) is not tuple or len(s.history) != 6:
        raise ValueError("six observations required")
    previous = -1
    p = []
    for point in s.history:
        if type(point) is not tuple or len(point) != 2:
            raise ValueError("invalid observation")
        t, price = point
        _tick(t)
        _number(price, 1e-8, 1e10)
        if not previous < t <= s.as_of:
            raise ValueError("unordered or future observation")
        previous = t
        p.append(price)
    returns = [b/a - 1 for a, b in zip(p, p[1:])]
    travel = sum(abs(b-a) for a, b in zip(p, p[1:]))
    mean = sum(returns)/5
    return (p[-1]/p[0]-1, p[-1]/p[-4]-1,
            (p[-1]-p[0])/travel if travel else 0.,
            sqrt(sum((r-mean)**2 for r in returns)/5), p[-1]/max(p)-1)


def _kernel(x, z, product):
    for v in (x, z):
        if type(v) is not tuple or len(v) != 5:
            raise ValueError("five angles required")
        for a in v:
            _number(a, -.75, .75)
    k = 1.
    for a, b in zip(x, z):
        k *= cos(a-b)**2 if product else exp(-(a-b)**2)
    _number(k, 0, 1)
    return k


def fidelity(x, z):
    return _kernel(x, z, True)


def rbf(x, z):
    return _kernel(x, z, False)


def partition(task, snapshots, outcomes, *, calibration, test, as_of, embargo):
    """One decision per ordered session. Return train, calibration and scored test."""
    if task not in CLASSES:
        raise ValueError("unknown task")
    for t in (calibration, test, as_of, embargo):
        _tick(t)
    if not calibration < test <= as_of or not embargo:
        raise ValueError("invalid split")
    if any(type(a) not in (list, tuple) or len(a) > LIMIT
           for a in (snapshots, outcomes)) or len(snapshots) != len(outcomes):
        raise ValueError("bounded aligned tables required")
    groups = ([], [], [])
    last = session = -1
    for s, y in zip(snapshots, outcomes):
        features(s)
        if not isinstance(y, Outcome):
            raise ValueError("outcome required")
        _tick(y.as_of)
        _tick(y.matured)
        if not (last < s.as_of == y.as_of < y.matured and
                session < s.session and s.as_of <= as_of):
            raise ValueError("invalid chronology or join")
        last, session = s.as_of, s.session
        if y.matured > as_of:
            continue
        i = int(last >= calibration) + int(last >= test)
        if i < 2 and y.matured + embargo >= (calibration, test)[i]:
            continue
        if y.label == UNKNOWN:
            continue
        if y.label not in CLASSES[task]:
            raise ValueError("invalid class")
        groups[i].append((s, y.label))
    return groups


def _scale(rows):
    result = []
    for col in zip(*(features(s) for s, _ in rows)):
        m = sum(col)/len(col)
        result.append((m, max(1e-10, sqrt(sum((v-m)**2 for v in col)/len(col)))))
    return tuple(result)


def _map(s, scale):
    return tuple(.75*tanh((v-m)/d) for v, (m, d) in zip(features(s), scale))


def _dot(x, y):
    return sum(a*b for a, b in zip(x, y))


def _softmax(scores):
    top = max(scores)
    e = [exp(v-top) for v in scores]
    return tuple(v/sum(e) for v in e)


def _logistic(xs, ys, weights):
    w = [[0.]*6 for _ in range(3)]
    for _ in range(PASSES):
        grad = [[0.]*6 for _ in w]
        for x, y, weight in zip(xs, ys, weights):
            v = x + (1.,)
            probs = _softmax([_dot(row, v) for row in w])
            for c, g in enumerate(grad):
                for j, a in enumerate(v):
                    g[j] += weight*(probs[c]-(c == y))*a
        for row, g in zip(w, grad):
            for j in range(6):
                row[j] -= .4*(g[j]/len(xs) + (.01*row[j] if j < 5 else 0))
    return tuple(map(tuple, w))


def _svc(xs, y, caps, kernel):
    """Cyclic pair ascent. Signed coefficients change by (+d,-d)."""
    n = len(xs)
    gram = [[kernel(x, z) for z in xs] for x in xs]
    beta = [0.]*n
    f = [0.]*n
    lo = [-c if t < 0 else 0. for t, c in zip(y, caps)]
    hi = [c if t > 0 else 0. for t, c in zip(y, caps)]
    for _ in range(PASSES):
        moved = False
        for i in range(n):
            for j in range(i):
                lower = max(lo[i]-beta[i], beta[j]-hi[j])
                upper = min(hi[i]-beta[i], beta[j]-lo[j])
                slope = y[i]-y[j]-f[i]+f[j]
                curvature = 2*(1-gram[i][j])
                d = (slope/curvature if curvature > 1e-14 else
                     upper if slope > 0 else lower if slope < 0 else 0.)
                d = min(upper, max(lower, d))
                if abs(d) <= 1e-10:
                    continue
                moved = True
                beta[i] += d
                beta[j] -= d
                for k in range(n):
                    f[k] += d*(gram[i][k]-gram[j][k])
        if not moved:
            break
    # Midpoint of KKT intercept bounds, including all-at-cap solutions.
    low = max(y[i]-f[i] for i in range(n) if beta[i] < hi[i]-1e-8)
    high = min(y[i]-f[i] for i in range(n) if beta[i] > lo[i]+1e-8)
    return tuple(beta), (low+high)/2


@dataclass(frozen=True)
class Model:
    task: str
    method: str
    ready: int
    last_session: int = -1
    scale: tuple = ()
    xs: tuple = ()
    ys: tuple = ()
    params: tuple = ()
    threshold: float = float("inf")

    def _decision(self, s):
        x = _map(s, self.scale)
        if self.method == "logistic":
            scores = _softmax([_dot(w, x+(1.,)) for w in self.params])
        else:
            kernel = rbf if self.method == "rbf" else fidelity
            sims = [kernel(x, z) for z in self.xs]
            if self.task == "ML02":
                beta, bias = self.params
                margin = _dot(beta, sims)+bias
                return int(margin > 0), abs(margin)
            scores = [sum(k for k, y in zip(sims, self.ys) if y == c)
                      /self.ys.count(c) for c in range(3)]
        a, b, _ = sorted(range(3), key=scores.__getitem__, reverse=True)
        return a, scores[a]-scores[b]

    def predict(self, snapshot):
        features(snapshot)
        if (snapshot.as_of < self.ready or snapshot.session <= self.last_session
                or not isfinite(self.threshold)):
            return UNKNOWN
        c, gap = self._decision(snapshot)
        return CLASSES[self.task][c] if gap >= self.threshold else UNKNOWN


def fit_pair(task, snapshots, outcomes, **cuts):
    """Return challenger, comparator and isolated matured synthetic test rows."""
    train, cal, test = partition(task, snapshots, outcomes, **cuts)
    classes = CLASSES[task]
    methods = ("fidelity", "logistic" if task == "ML01" else "rbf")
    models = [Model(task, m, cuts["test"]) for m in methods]
    if any(sum(y == c for _, y in rows) < minimum
           for rows, minimum in ((train, 3), (cal, 2)) for c in classes):
        return (*models, test)
    scale = _scale(train)
    xs = tuple(_map(s, scale) for s, _ in train)
    ys = tuple(classes.index(y) for _, y in train)
    weights = tuple(len(ys)/(len(classes)*ys.count(y)) for y in ys)
    for i, model in enumerate(models):
        if task == "ML02":
            params = _svc(xs, [2*y-1 for y in ys], weights, (fidelity, rbf)[i])
        else:
            params = _logistic(xs, ys, weights) if i else ()
        model = replace(model, last_session=cal[-1][0].session, scale=scale, xs=xs, ys=ys, params=params)
        correct = []
        represented = set()
        for s, label in cal:
            c, gap = model._decision(s)
            if classes[c] == label and gap > 1e-8:
                correct.append(gap)
                represented.add(c)
        if len(represented) == len(classes):
            model = replace(model, threshold=sorted(correct)[len(correct)//4])
        models[i] = model
    return (*models, test)
