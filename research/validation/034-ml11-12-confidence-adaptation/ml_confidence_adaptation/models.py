"""Offline binary experiments. Timestamps are UTC epoch seconds, one row per day."""
from dataclasses import dataclass
from math import atan, cos, exp, isfinite, log, prod
from random import Random

DAY = 86400
MIN = 20


def require(condition):
    if not condition:
        raise ValueError("invalid research input or chronology")


def stamp(t):
    require(type(t) is int and 0 <= t < 2**40)


def features(x):
    require(type(x) is tuple and len(x) == 5 and all(
        type(v) in (int, float) and -1 <= v <= 1 for v in x))
    return tuple(atan(10000*v) for v in x)


@dataclass(frozen=True)
class Row:
    as_of: int
    x: tuple
    matured: int
    y: int

    def __post_init__(self):
        stamp(self.as_of)
        stamp(self.matured)
        features(self.x)
        require(self.as_of < self.matured and type(self.y) is int and self.y in (0, 1))


@dataclass(frozen=True)
class Fold:
    train: tuple
    calibration: tuple
    test: tuple
    as_of: int

    def __post_init__(self):
        stamp(self.as_of)
        prev = -1
        for block in (self.train, self.calibration, self.test):
            require(type(block) is tuple and len(block) <= 128)
            for r in block:
                require(type(r) is Row and r.as_of // DAY > prev and r.matured <= self.as_of)
                prev = r.as_of // DAY
        for left, right in ((self.train, self.calibration), (self.calibration, self.test)):
            if left and right:
                require(max(r.matured for r in left) + DAY < right[0].as_of)


def supported(rows):
    n = sum(r.y for r in rows)
    return len(rows) >= MIN and min(n, len(rows)-n) >= 5


def probability(p):
    require(type(p) is tuple and len(p) == 2 and all(
        type(v) in (int, float) and 0 <= v <= 1 for v in p)
        and abs(sum(p)-1) <= 1e-12)
    return min(1-1e-12, max(1e-12, p[1]))


def temperature(p, t):
    q = probability(p)
    require(type(t) in (int, float) and .25 <= t <= 4)
    z = 1/(1+exp((log(1-q)-log(q))/t))
    return (1-z, z)


def metrics(vectors, labels):
    require(type(vectors) is tuple and type(labels) is tuple
            and 0 < len(vectors) == len(labels) <= 128)
    bins = [[0, 0., 0] for _ in range(5)]
    brier = loss = 0.
    for vector, y in zip(vectors, labels):
        require(type(y) is int and y in (0, 1))
        q = probability(vector)
        brier += (q-y)**2
        loss -= log(q if y else 1-q)
        b = bins[int(5*q)]
        b[0] += 1
        b[1] += q
        b[2] += y
    return dict(brier=brier/len(labels), log_loss=loss/len(labels),
                reliability=tuple((n, s/n, hits/n) if n else (0, None, None)
                                  for n, s, hits in bins))


@dataclass(frozen=True)
class _Kernel:
    anchors: tuple
    fidelity: bool
    mask: int

    def vote(self, x):
        query = features(x)
        weights = [1., 1.]
        for anchor, y in self.anchors:
            d = (a-b for i, (a, b) in enumerate(zip(query, anchor)) if self.mask >> i & 1)
            weights[y] += prod(cos(v)**2 for v in d) if self.fidelity else exp(-sum(v*v for v in d))
        return tuple(v/sum(weights) for v in weights)


def _fit(rows, fidelity=True, mask=31):
    return _Kernel(tuple((features(r.x), r.y) for r in rows), fidelity, mask)


@dataclass(frozen=True)
class Guardian:
    kernel: _Kernel
    scale: float
    ready_after: int

    def predict(self, x, *, as_of):
        stamp(as_of)
        require(as_of > self.ready_after)
        return temperature(self.kernel.vote(x), self.scale)

    def decide(self, x, *, as_of):
        p = self.predict(x, as_of=as_of)
        return int(p[1] > .5) if max(p) >= .60 else None


def guardian(fold):
    """Return paired frozen models and optional test diagnostics. None means abstain."""
    require(type(fold) is Fold)
    rows = fold.calibration
    if not supported(fold.train) or not supported(rows):
        return None
    result = {}
    for name, fidelity in (("fidelity", True), ("rbf", False)):
        kernel = _fit(fold.train, fidelity)
        raw = tuple(kernel.vote(r.x) for r in rows)
        labels = tuple(r.y for r in rows)
        def score(t):
            return metrics(tuple(temperature(p, t) for p in raw), labels)["log_loss"]
        scale = min((1., .25, .5, .75, 1.5, 2., 3., 4.), key=score)
        model = Guardian(kernel, scale, max(r.matured for r in rows)+DAY)
        report = None
        if len(fold.test) >= MIN:
            predictions = tuple(model.predict(r.x, as_of=r.as_of) for r in fold.test)
            report = metrics(predictions, tuple(r.y for r in fold.test))
            report["coverage"] = sum(max(p) >= .60 for p in predictions)/len(predictions)
        result[name] = model, report
    return result


@dataclass(frozen=True)
class Search:
    mask: int
    tuning_brier: float
    evaluations: int


def _search(objective, seed, budget, anneal):
    rng = Random(seed)
    history = []
    def evaluate(mask):
        entry = objective(mask), mask
        history.append(entry)
        return entry

    replicas = [evaluate(rng.randrange(1, 32)) for _ in range(4)]
    for step in range(4, budget):
        if not anneal:
            evaluate(rng.randrange(1, 32))
            continue
        # Four coupled copies on a ring, with increasing alignment pressure.
        i = step % 4
        old, mask = replicas[i]
        trial = mask ^ (1 << rng.randrange(5))
        if not trial:
            trial = 31
        candidate = evaluate(trial)
        progress = (step-3)/(budget-4)
        def distance(m):
            return sum((m ^ replicas[j % 4][1]).bit_count() for j in (i-1, i+1))
        delta = candidate[0]-old + .02*progress*(distance(trial)-distance(mask))
        if delta <= 0 or rng.random() < exp(-delta/(.101-.1*progress)):
            replicas[i] = candidate
    best_loss, best_mask = min(history)
    return Search(mask=best_mask, tuning_brier=best_loss, evaluations=len(history))


@dataclass(frozen=True)
class Proposal:
    annealing: Search
    random_search: Search
    prevalence_shift: float
    drift: bool
    status: str = "manual_review_required"


def adapt(fold, *, seed=11, budget=24):
    """ML12 proposes feature masks for review only. No approval or application API."""
    require(type(fold) is Fold and type(seed) is int and 0 <= seed < 2**32
            and type(budget) is int and 8 <= budget <= 64)
    train, tune = fold.train, fold.calibration
    if not supported(train) or not supported(tune):
        return None
    def objective(mask):
        model = _fit(train, mask=mask)
        return sum((model.vote(r.x)[1]-r.y)**2 for r in tune)/len(tune)
    shift = abs(sum(r.y for r in train)/len(train)-sum(r.y for r in tune)/len(tune))
    return Proposal(_search(objective, seed, budget, True),
                    _search(objective, seed, budget, False), shift, shift >= .2)
