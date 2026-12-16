"""Research only. Times are integer UTC minutes, one observation per UTC day."""
from dataclasses import dataclass
from math import atan2, cos, dist, fsum, sin
from random import Random

TAXONOMY = ("data", "entry", "exit", "risk", "execution", "handover", "none", "unknown")
MAX_ROWS = 128
SEED = 109
STEPS = 16


def _integer(x, low=0, high=10**10):
    if type(x) is not int or not low <= x <= high:
        raise ValueError("integer outside supported range")


def _features(x):
    if type(x) is not tuple or len(x) != 5 or any(
        type(v) not in (int, float) or not -1e9 <= v <= 1e9 for v in x
    ):
        raise ValueError("expected five bounded numeric features")


@dataclass(frozen=True)
class Observation:
    as_of: int
    available: int
    x: tuple
    duration: int
    event: bool
    matured: int
    verdict: str = "unknown"
    net_r: float = 0.0  # audit only

    def __post_init__(self):
        _integer(self.as_of)
        _integer(self.available, high=self.as_of)
        _features(self.x)
        _integer(self.duration, 1, 120)
        _integer(self.matured, self.as_of + self.duration)
        if type(self.event) is not bool or type(self.verdict) is not str or self.verdict not in TAXONOMY:
            raise ValueError("invalid event or adjudication")
        if type(self.net_r) not in (int, float) or not -1e9 <= self.net_r <= 1e9:
            raise ValueError("invalid audit return")


def _rows(rows):
    if type(rows) not in (tuple, list) or len(rows) > MAX_ROWS:
        raise ValueError("expected at most 128 observations")
    if any(type(r) is not Observation for r in rows) or any(
        a.as_of // 1440 >= b.as_of // 1440 for a, b in zip(rows, rows[1:])
    ):
        raise ValueError("expected one observation per session in chronological order")


def partition(rows, *, calibration, test, as_of, embargo=1):
    """Return eligible train, calibration and test tuples, or abstain."""
    _rows(rows)
    _integer(embargo, 1)
    for t in (calibration, test, as_of):
        _integer(t)
    if calibration % 1440 or test % 1440 or not calibration < test < as_of:
        raise ValueError("use ordered UTC day boundaries for splits")
    groups = tuple(tuple(r for r in rows if lo <= r.as_of and r.matured < hi - embargo)
                   for lo, hi in ((0, calibration), (calibration, test), (test, as_of)))
    return groups if len(groups[0]) >= 4 and all(groups) else None


def _scale(rows):
    return tuple((min(c), max(c)) for c in zip(*(r.x for r in rows)))


def _angles(x, scale):
    return tuple(atan2(v - lo, hi - lo) if hi > lo else 0.0
                 for v, (lo, hi) in zip(x, scale))


def _state(angles):
    amplitudes = (1.0,)
    for a in angles:
        amplitudes = tuple(v * w for v in amplitudes for w in (cos(a), sin(a)))
    return amplitudes


def _fidelity(a, b):
    return min(1.0, fsum(x*y for x, y in zip(a, b)) ** 2)


@dataclass(frozen=True)
class _Model:
    cutoff: int
    scale: tuple
    quantum_inspired: bool

    def _query(self, x, available, as_of):
        _integer(as_of, self.cutoff)
        _integer(available, high=as_of)
        _features(x)
        angles = _angles(x, self.scale)
        return _state(angles) if self.quantum_inspired else angles


@dataclass(frozen=True)
class Duration(_Model):
    samples: tuple

    def predict(self, x, *, available, as_of):
        """Pairs (minute, survival) through last supported follow-up."""
        q = self._query(x, available, as_of)
        weighted = [(t, e, _fidelity(q, a) if self.quantum_inspired else 1.0)
                    for t, e, a in self.samples]
        weighted = [(t, e, w) for t, e, w in weighted if w > 1e-12]
        if len(weighted) < 4:
            return None
        survival = 1.0
        curve = [(0, survival)]
        for minute in sorted({t for t, _, _ in weighted}):
            risk = fsum(w for t, _, w in weighted if t >= minute)
            deaths = fsum(w for t, e, w in weighted if t == minute and e)
            survival *= 1 - deaths / risk
            curve.append((minute, survival))
        return tuple(curve)


def _distance(a, b, kernel):
    if a == b:
        return 0.0
    return (2 * (1 - _fidelity(a, b))) ** 0.5 if kernel else dist(a, b)


@dataclass(frozen=True)
class Mistakes(_Model):
    medoids: tuple
    evidence: tuple
    iterations: int

    def predict(self, x, *, available, as_of):
        """Cluster index and unique plurality of known reviews, if any."""
        q = self._query(x, available, as_of)
        j = min(range(len(self.medoids)),
                key=lambda i: _distance(q, self.medoids[i], self.quantum_inspired))
        counts = self.evidence[j][:-1]
        verdict = TAXONOMY[counts.index(max(counts))] if counts.count(max(counts)) == 1 else "unknown"
        return j, verdict


def _cluster(rows, cutoff, scale, kernel, k):
    points = tuple(_angles(r.x, scale) for r in rows)
    if kernel:
        points = tuple(map(_state, points))
    ids = range(len(rows))
    matrix = [[_distance(a, b, kernel) for b in points] for a in points]
    centers = Random(SEED).sample(ids, k)
    for step in range(1, STEPS + 1):
        groups = [[] for _ in centers]
        for i in ids:
            groups[min(range(k), key=lambda j: matrix[i][centers[j]])].append(i)
        if not all(groups):
            # Replace redundant centers by the farthest uncovered observation.
            active = [c for c, g in zip(centers, groups) if g]
            for j, group in enumerate(groups):
                if not group:
                    gaps = [min(matrix[i][c] for c in active) for i in ids]
                    if max(gaps) <= 1e-12:
                        return None
                    centers[j] = gaps.index(max(gaps))
                    active.append(centers[j])
            continue
        updated = [min(g, key=lambda i: fsum(matrix[i][h] for h in g)) for g in groups]
        if updated == centers:
            evidence = tuple(tuple(sum(rows[i].verdict == label for i in g)
                                   for label in TAXONOMY) for g in groups)
            return Mistakes(cutoff, scale, kernel, tuple(points[i] for i in centers), evidence, step)
        centers = updated
    return None


def _training(rows, cutoff):
    _rows(rows)
    _integer(cutoff)
    if cutoff % 1440 or any(r.matured >= cutoff for r in rows):
        raise ValueError("fit at a day boundary strictly after all labels mature")
    return _scale(rows) if len(rows) >= 4 else None


def fit_duration(rows, *, cutoff):
    """Return (fidelity-weighted KM, pooled KM) or None."""
    scale = _training(rows, cutoff)
    if scale is None:
        return None
    return tuple(Duration(cutoff, scale, kernel, tuple(
        (r.duration, r.event, _state(_angles(r.x, scale)) if kernel else ())
        for r in rows)) for kernel in (True, False))


def fit_mistakes(rows, *, cutoff, k=2):
    """Return (kernel k-medoids, Euclidean k-medoids) or abstain jointly."""
    _integer(k, 2, 8)
    scale = _training(rows, cutoff)
    if scale is None or k > len(rows):
        return None
    pair = tuple(_cluster(rows, cutoff, scale, kernel, k) for kernel in (True, False))
    return pair if all(pair) else None
