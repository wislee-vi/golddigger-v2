"""Offline research only. All times are integer UTC minutes."""
from dataclasses import dataclass
from math import atan, cos, exp, sin, sqrt


def _time(t):
    if type(t) is not int or not 0 <= t < 2**53:
        raise ValueError("expected UTC minute")
    return t


@dataclass(frozen=True)
class Window:
    as_of: int
    history: tuple  # consecutive (available minute, fractional return) pairs

    def __post_init__(self):
        _time(self.as_of)
        if type(self.history) is not tuple or len(self.history) > 5:
            raise ValueError("at most five observations")
        previous = -1
        for sample in self.history:
            if type(sample) is not tuple or len(sample) != 2:
                raise ValueError("invalid observation")
            t, r = sample
            if not previous < _time(t) <= self.as_of or t // 1440 != self.as_of // 1440:
                raise ValueError("invalid availability")
            if type(r) not in (float, int) or not -1 <= r <= 1:
                raise ValueError("invalid return")
            previous = t

    def complete(self):
        return len(self.history) == 5 and self.history[0][0] == self.as_of - 4


@dataclass(frozen=True)
class Label:
    as_of: int
    matured: int
    value: int

    def __post_init__(self):
        if _time(self.matured) <= _time(self.as_of):
            raise ValueError("outcome must follow observation")
        if type(self.value) is not int or self.value not in (0, 1):
            raise ValueError("binary label required")


@dataclass(frozen=True)
class Confirmation:
    as_of: int
    probability: float | None = None
    confirmed: bool = False  # False always means abstain


def _dot(a, b):
    return sum(x*y for x, y in zip(a, b))


def _state(angles):
    amplitudes = (1.,)
    for theta in angles:
        amplitudes = tuple(a*b for a in amplitudes for b in (cos(theta), sin(theta)))
    return amplitudes


def _features(window, scale, reversal, inspired):
    z = tuple((r-m)/s for (_, r), (m, s) in zip(window.history, scale))
    angles = tuple(atan(x) for x in z)
    if not reversal:
        return _state(angles) if inspired else angles
    # Upward CUSUM after a negative prefix. No retrospective peak dating.
    change = 0.
    for x in z[2:]:
        change = max(0., change + min(4., x) - .25)
    change = change if sum(z[:2]) < 0 else 0.
    return (_state(angles) if inspired else angles) + (change/3.,)


def _kernel(kind, a, b):
    if kind == "rbf":
        return exp(-sum((x-y)**2 for x, y in zip(a, b)))
    if kind == "fidelity":
        return _dot(a, b)**2
    if kind == "mapped-cusum":
        return _dot(a[:-1], b[:-1])**2 + a[-1]*b[-1]
    return _dot(a, b)


def _solve(kind, vectors, labels):
    # Box-constrained dual coordinate ascent. +1 regularizes the intercept.
    gram = [[1 + _kernel(kind, a, b) for b in vectors] for a in vectors]
    weights = [0.] * len(labels)
    for _ in range(32):
        for i, (row, y) in enumerate(zip(gram, labels)):
            sign = 2*y - 1
            alpha = sign*weights[i] + (1-sign*_dot(row, weights))/row[i]
            weights[i] = sign * min(1., max(0., alpha))
    return tuple(weights)


def _sigmoid(x):
    return 1/(1 + exp(-max(-40., min(40., x))))


def _calibrate(scores, labels):
    # Monotone logistic calibration with a bounded gradient step.
    a = b = 0.
    step = 1/(1 + max(abs(x) for x in scores)**2)
    for _ in range(128):
        residual = [_sigmoid(a*x+b)-y for x, y in zip(scores, labels)]
        a = max(0., a-step*(_dot(scores, residual)/len(labels)+.01*a))
        b -= step*sum(residual)/len(labels)
    return a, b


@dataclass(frozen=True)
class Model:
    ml_id: str
    kind: str
    ready_at: int
    scale: tuple = ()
    vectors: tuple = ()
    weights: tuple = ()
    calibration: tuple = ()
    counts: tuple = ()

    def _vector(self, window):
        return _features(window, self.scale, self.ml_id == "ML04",
                         self.kind in ("fidelity", "mapped-cusum"))

    def _score(self, v):
        return sum(w*(1 + _kernel(self.kind, u, v))
                   for u, w in zip(self.vectors, self.weights))

    def predict(self, window):
        if type(window) is not Window:
            raise ValueError("expected unlabeled window")
        t = window.as_of
        if t < self.ready_at or not self.calibration or not window.complete():
            return Confirmation(t)
        v = self._vector(window)
        a, b = self.calibration
        p = _sigmoid(a*self._score(v)+b)
        changed = self.ml_id != "ML04" or v[-1] >= .5
        return Confirmation(t, p, changed and a > 0 and p >= .65)


def fit_pair(ml_id, windows, labels, *, calibration_start, test_start, embargo=30):
    """Fit challenger and baseline as of test_start. Keep test data external."""
    kinds = {"ML03": ("fidelity", "rbf"), "ML04": ("mapped-cusum", "cusum")}
    if ml_id not in kinds or not _time(calibration_start) < _time(test_start):
        raise ValueError("invalid task or split")
    if calibration_start % 1440 or test_start % 1440 or _time(embargo) == 0:
        raise ValueError("day boundaries and positive embargo required")
    if any(type(seq) not in (tuple, list) or len(seq) > 128 for seq in (windows, labels)):
        raise ValueError("maximum 128 development sessions")
    if any(type(y) is not Label for y in labels):
        raise ValueError("invalid labels")
    outcomes = {y.as_of: y for y in labels}
    if len(outcomes) != len(labels):
        raise ValueError("duplicate label")
    train, cal = [], []
    previous = -1
    for w in windows:
        if type(w) is not Window or not previous < w.as_of//1440 or w.as_of >= test_start:
            raise ValueError("expected one ordered development window per session")
        previous = w.as_of//1440
        y = outcomes.pop(w.as_of, None)
        early = w.as_of < calibration_start
        cutoff = calibration_start if early else test_start
        if w.complete() and y and y.matured + embargo < cutoff:
            (train if early else cal).append((w, y.value))
    if outcomes:
        raise ValueError("unmatched labels")
    counts = len(train), len(cal)
    if any(len(rows) < minimum or len({y for _, y in rows}) < 2
           for rows, minimum in ((train, 20), (cal, 8))):
        return tuple(Model(ml_id, k, test_start, counts=counts) for k in kinds[ml_id])

    def normalize(values):
        m = sum(values)/len(values)
        return m, max(.0001, sqrt(sum((x-m)**2 for x in values)/len(values)))

    scale = tuple(normalize([w.history[i][1] for w, _ in train]) for i in range(5))

    def fit(kind):
        base = Model(ml_id, kind, test_start, scale)
        vectors = tuple(base._vector(w) for w, _ in train)
        weights = _solve(kind, vectors, [y for _, y in train])
        raw = Model(ml_id, kind, test_start, scale, vectors, weights)
        params = _calibrate([raw._score(raw._vector(w)) for w, _ in cal],
                            [y for _, y in cal])
        return Model(ml_id, kind, test_start, scale, vectors, weights, params, counts)

    return tuple(map(fit, kinds[ml_id]))
