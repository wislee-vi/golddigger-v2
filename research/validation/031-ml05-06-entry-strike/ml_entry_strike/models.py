"""ML05 and ML06 synthetic shadow diagnostics. Times are UTC Unix seconds."""
from dataclasses import dataclass
from math import atan, cos, exp, isfinite, sqrt, prod

DAY = 86400


def require(condition):
    if not condition:
        raise ValueError("invalid synthetic research input")


def integer(x, low=0, high=10**10):
    require(type(x) is int and low <= x <= high)


def batch(xs, size):
    require(type(xs) in (list, tuple) and len(xs) <= size)


def identity(key):
    require(type(key) is str and 0 < len(key) <= 64 and key.isidentifier())


@dataclass(frozen=True)
class Candidate:
    key: str
    decision: int
    available: int
    eligible: bool
    features: tuple

    def validate(self):
        identity(self.key)
        integer(self.decision)
        integer(self.available, 0, self.decision)
        require(type(self.eligible) is bool)
        require(type(self.features) is tuple and len(self.features) == 5)
        for x in self.features:
            require(type(x) in (int, float) and abs(x) <= 10**6 and isfinite(x))


@dataclass(frozen=True)
class Outcome:
    key: str
    matured: int
    resolved: bool
    gross: int
    fees: int


def dot(a, b):
    return sum(x*y for x, y in zip(a, b))


def fidelity(a, b):
    """Squared overlap of five independent Ry(2 angle) states."""
    return prod(cos(x-y)**2 for x, y in zip(a, b))


def sigmoid(z):
    return 1 / (1 + exp(-max(-35, min(35, z))))


def transform(xs, center, scale):
    return tuple(atan((x-m)/s) for x, m, s in zip(xs, center, scale))


@dataclass(frozen=True)
class Head:
    weights: tuple
    bias: float
    offset: float

    def probability(self, row):
        return sigmoid(dot(self.weights, row) + self.bias + self.offset)


@dataclass(frozen=True)
class EntryPair:
    as_of: int
    train_ids: tuple
    calibration_ids: tuple
    center: tuple
    scale: tuple
    anchors: tuple
    kernel: Head
    logistic: Head

    def predict(self, candidate, *, as_of):
        require(type(candidate) is Candidate)
        candidate.validate()
        integer(as_of, self.as_of)
        require(candidate.decision == as_of)
        require(candidate.key not in self.train_ids + self.calibration_ids)
        if not candidate.eligible:
            return None
        x = transform(candidate.features, self.center, self.scale)
        return (self.kernel.probability(tuple(fidelity(x, a) for a in self.anchors)),
                self.logistic.probability(x))


def _fit(rows, labels, calibration, targets, kernel):
    # Logistic loss in RKHS (dual coefficients) or Euclidean feature space.
    n = len(rows)
    w = (0.,) * len(rows[0])
    bias = 0.
    for _ in range(64):
        errors = [(y-sigmoid(dot(w, x)+bias))/n for x, y in zip(rows, labels)]
        gradient = errors if kernel else [dot(errors, col) for col in zip(*rows)]
        w = tuple(.995*v + .5*g for v, g in zip(w, gradient))
        bias += .5*sum(errors)
    logits = [dot(w, x)+bias for x in calibration]
    offset = 0.
    for _ in range(32):
        offset += sum(y-sigmoid(z+offset) for y, z in zip(targets, logits))/len(targets)
    return Head(w, bias, offset)


def fit_entry(candidates, outcomes, *, calibration_start, as_of, embargo=DAY):
    """Expanding fold. Both boundaries are UTC midnights. None means abstain."""
    integer(calibration_start)
    integer(as_of, calibration_start+DAY)
    integer(embargo, 1, 30*DAY)
    require(calibration_start % DAY == as_of % DAY == 0)
    batch(candidates, 128)
    batch(outcomes, 128)
    events = {}
    for c in candidates:
        require(type(c) is Candidate)
        c.validate()
        require(c.key not in events)
        events[c.key] = c
    results = {}
    for o in outcomes:
        require(type(o) is Outcome)
        identity(o.key)
        require(o.key in events and o.key not in results and type(o.resolved) is bool)
        integer(o.matured, events[o.key].decision+1)
        integer(o.gross, -10**6, 10**6)
        integer(o.fees, 0, 10**6)
        results[o.key] = o
    train, cal = [], []
    for c in sorted(events.values(), key=lambda e: (e.decision, e.key)):
        o = results.get(c.key)
        if not c.eligible or not o or not o.resolved:
            continue
        group, end = (train, calibration_start) if c.decision < calibration_start else (cal, as_of)
        if o.matured < end - embargo:
            group.append((c, int(o.gross > o.fees)))
    for group, minimum in ((train, 8), (cal, 4)):
        if len({c.decision//DAY for c, _ in group}) < minimum or len({y for _, y in group}) < 2:
            return None
    columns = list(zip(*(c.features for c, _ in train)))
    center = tuple(sum(col)/len(col) for col in columns)
    scale = tuple(sqrt(sum((x-m)**2 for x in col)/len(col)) or 1.
                  for col, m in zip(columns, center))
    def mapped(group):
        return tuple(transform(c.features, center, scale) for c, _ in group)
    anchors, validation = mapped(train), mapped(cal)
    def gram(xs):
        return [tuple(fidelity(x, a) for a in anchors) for x in xs]
    labels, targets = ([y for _, y in g] for g in (train, cal))
    return EntryPair(as_of, tuple(c.key for c, _ in train), tuple(c.key for c, _ in cal),
                     center, scale, anchors,
                     _fit(gram(anchors), labels, gram(validation), targets, True),
                     _fit(anchors, labels, validation, targets, False))


@dataclass(frozen=True)
class Contract:
    symbol: str
    expiry: int
    strike: int
    right: str
    lot: int
    available: int
    eligible: bool
    gross: int
    fees: int
    spread: int
    risk: int


@dataclass(frozen=True)
class Qubo:
    scores: tuple
    allowed: int
    penalty: int
    linear: tuple

    def energy(self, mask):
        integer(mask, 0, (1 << len(self.scores))-1)
        k = mask.bit_count()
        # Each distinct pair contributes 2P.
        return self.penalty*(1+k*(k-1)) + sum(
            v for i, v in enumerate(self.linear) if mask & (1 << i))

    def feasible(self, mask):
        return mask.bit_count() == 1 and mask & self.allowed == mask


def encode(contracts, *, as_of):
    """One snapshot. Bit zero is flat. All amounts are integer ticks per lot."""
    integer(as_of)
    batch(contracts, 12)
    scores, allowed, seen = [0], 1, set()
    for i, c in enumerate(contracts, 1):
        require(type(c) is Contract)
        identity(c.symbol)
        integer(c.expiry, as_of+1)
        integer(c.available, 0, as_of)
        integer(c.strike, 1)
        integer(c.lot, 1, 10**6)
        require(type(c.right) is str and c.right in ('CE', 'PE') and type(c.eligible) is bool)
        key = (c.symbol, c.expiry, c.strike, c.right)
        require(key not in seen)
        seen.add(key)
        integer(c.gross, -10**6, 10**6)
        for cost in (c.fees, c.spread, c.risk):
            integer(cost, 0, 10**6)
        score = c.gross-c.fees-c.spread-c.risk
        integer(score, -10**6, 10**6)
        scores.append(score)
        if c.eligible:
            allowed |= 1 << i
    p = 1 + sum(map(abs, scores))
    linear = tuple(-s-p + (0 if allowed & (1 << i) else p)
                   for i, s in enumerate(scores))
    return Qubo(tuple(scores), allowed, p, linear)


def enumerate_exact(contracts, *, as_of):
    encode(contracts, as_of=as_of)  # common validation only
    best = (0, 0)
    for i, c in enumerate(contracts, 1):
        score = c.gross - (c.fees + c.spread + c.risk)
        if c.eligible and score > best[1]:
            best = (i, score)
    return best


def solve(contracts, *, as_of):
    """Return synthetic diagnostic (bit index, objective score)."""
    q = encode(contracts, as_of=as_of)
    mask = min(range(1 << len(q.scores)), key=q.energy)
    index = mask.bit_length()-1
    result = (index, q.scores[index])
    if not q.feasible(mask) or q.energy(mask) != -result[1] or result != enumerate_exact(contracts, as_of=as_of):
        raise ArithmeticError("inconsistent shadow objective")
    return result
