"""Pinned, CPU-only synthetic development and label-free shadow replay."""
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from types import MappingProxyType, ModuleType

_ROOT = Path('/srv/gdv2-research/validation')
_PINS = (
    ('029-ml01-02-regime-bull/ml_regime_bull/models.py',
     'f8714613975418207caa6140f68f016bab33ece05c44052a2f9515daf5fc221b'),
    ('030-ml03-04-bear-handover/ml_bear_handover/models.py',
     '754be24594c9e0de6cc23b7ca60cb189ee88d4855be6c1b6a1c2124940ab001e'),
    ('031-ml05-06-entry-strike/ml_entry_strike/models.py',
     '4cb55c01e47f46af99e0b420b84d327879ce76a2f94af0ca7289749c44a37757'),
    ('032-ml07-08-premium-exit/ml_premium_exit/models.py',
     '76e3a412e1102fa45eb4fea1ae7438dd8eaf85b1cd2b623bda88d392df859326'),
    ('033-ml09-10-duration-mistakes/ml_duration_mistakes/models.py',
     '86e1bfddf989eb672a358fbcd40ca93f841c7e0788d3d1164c719db019b946be'),
    ('034-ml11-12-confidence-adaptation/ml_confidence_adaptation/models.py',
     '0bcd19fabd0ae5f0c5d564d06fbb6ddfd945c835e38d61fd57252d0c8dfc828a'),
)


def _load(path, digest):
    source = (_ROOT / path).read_bytes()
    if sha256(source).hexdigest() != digest:
        raise ImportError(f"snapshot mismatch: {path}")
    module = ModuleType("ml_shadow." + path.split('/')[1])
    exec(compile(source, path, "exec", dont_inherit=True), module.__dict__)
    return module


@dataclass(frozen=True)
class Spec:
    name: str
    clock: str
    payload: type
    path: str
    sha256: str
    api: ModuleType


def _registry():
    modules = [_load(*pin) for pin in _PINS]
    a, b, c, d, _, _ = modules
    names = ("regime", "bull", "bear", "handover", "entry", "strike",
             "premium", "giveback", "duration", "mistakes", "confidence", "adaptation")
    clocks = ("ticks", "UTC minutes", "UTC seconds", "UTC datetime",
              "UTC minutes", "UTC seconds")
    types = (a.Snapshot, a.Snapshot, b.Window, b.Window, c.Candidate, tuple,
             d.Snapshot, d.Snapshot, tuple, tuple, tuple, type(None))
    return MappingProxyType({
        f"ML{i+1:02}": Spec(name, clocks[i//2], types[i], *_PINS[i//2], modules[i//2])
        for i, name in enumerate(names)
    })


REGISTRY = _registry()


@dataclass(frozen=True)
class Development:
    cutoff: int | datetime
    rows: tuple
    labels: tuple = ()
    calibration: int | datetime | None = None
    partition: str = "synthetic"


@dataclass(frozen=True)
class Query:
    as_of: int | datetime
    available: int | datetime
    payload: object = None


@dataclass(frozen=True)
class Result:
    model_id: str
    source_sha256: str
    fit_sha256: str | None
    as_of: int | datetime | None
    reason: str | None
    challenger: object = None
    baseline: object = None
    shadow_only: bool = True

    @property
    def abstained(self):
        return self.reason is not None


@dataclass(frozen=True)
class _Artifact:
    cutoff: object
    digest: str | None
    pair: object
    reason: str | None = None


def _time(spec, t):
    if spec.clock == "UTC datetime":
        return type(t) is datetime and t.tzinfo is timezone.utc
    return type(t) is int and 0 <= t < 2**63


def _fit(key, spec, data):
    m = spec.api
    x, y, c, t = data.rows, data.labels, data.calibration, data.cutoff
    if key in ("ML01", "ML02"):
        if all(r.label == "unknown" for r in y):
            raise _MissingLabels
        return m.fit_pair(key, x, y, calibration=c, test=t, as_of=t, embargo=2)[:2]
    if key in ("ML03", "ML04"):
        return m.fit_pair(key, x, y, calibration_start=c, test_start=t)
    if key == "ML05":
        if not any(r.resolved for r in y):
            raise _MissingLabels
        return m.fit_entry(x, y, calibration_start=c, as_of=t)
    if key in ("ML07", "ML08"):
        if m._split(x, y, c, t, t) is None:
            raise ValueError
        models = m.fit(x, y, calibration=c, test=t, as_of=t)
        return models and (models["inspired"], models["classical"])
    if y:
        raise ValueError
    if key in ("ML09", "ML10"):
        if c is not None or any(type(r) is not m.Observation for r in x):
            raise ValueError
        if key == "ML10" and all(r.verdict == "unknown" for r in x):
            raise _MissingLabels
        return (m.fit_duration if key == "ML09" else m.fit_mistakes)(x, cutoff=t)
    if any(type(r) is not m.Row for r in x):
        raise ValueError
    m.stamp(c)
    split = sum(r.as_of < c for r in x)
    if any(r.as_of >= c for r in x[:split]):
        raise ValueError
    fold = m.Fold(x[:split], x[split:], (), t)
    if key == "ML12":
        return m.adapt(fold)
    models = m.guardian(fold)
    return models and (models["fidelity"][0], models["rbf"][0])


class _MissingLabels(ValueError):
    pass


def _prepare(key, spec, data):
    if key == "ML06":
        return _Artifact(None, None, None, None if data is None else "unsupported_input")
    if data is None:
        return _Artifact(None, None, None, "missing_labels")
    try:
        if type(data) is not Development or data.partition != "synthetic":
            raise ValueError
        t, c = data.cutoff, data.calibration
        if not _time(spec, t) or (key not in ("ML09", "ML10") and
                                  (not _time(spec, c) or c >= t)):
            raise ValueError
        if any(type(a) is not tuple or len(a) > 128 for a in (data.rows, data.labels)):
            raise ValueError
        if not data.rows or (key <= "ML08" and not data.labels):
            raise _MissingLabels
        if key <= "ML08":
            label_type = spec.api.Outcome if key in ("ML01", "ML02", "ML05") else spec.api.Label
            if any(type(r) is not spec.payload for r in data.rows):
                raise ValueError
            if any(type(y) is not label_type for y in data.labels):
                raise ValueError
        for row in data.rows:
            if (row.decision if key == "ML05" else row.as_of) >= t:
                raise ValueError
        if any(r.matured > t for r in data.labels):
            raise ValueError
        pair = _fit(key, spec, data)
        digest = sha256(repr((key, spec.sha256, data, pair)).encode()).hexdigest()
        return _Artifact(t, digest, pair, None if pair else "insufficient_support")
    except _MissingLabels:
        return _Artifact(None, None, None, "missing_labels")
    except (ValueError, TypeError, AttributeError, ArithmeticError, IndexError):
        return _Artifact(None, None, None, "unsupported_development")


def _run(key, m, pair, q):
    x, t = q.payload, q.as_of
    if key in ("ML01", "ML02", "ML03", "ML04"):
        if type(x.history) is not tuple or len(x.history) > 6:
            raise ValueError
        if x.as_of != t or any(v[0] > q.available for v in x.history):
            raise ValueError
        a, b = (model.predict(x) for model in pair)
        if key in ("ML03", "ML04"):
            return a, b, None if a.confirmed else "unconfirmed"
        return a, b, "unknown" if a == "unknown" else None
    if key == "ML05":
        if x.available != q.available:
            raise ValueError
        values = pair.predict(x, as_of=t)
        return (*values, None) if values else (None, None, "ineligible")
    if key == "ML06":
        if not 1 <= len(x) <= 12 or any(v.available > q.available for v in x):
            raise ValueError
        a = m.solve(x, as_of=t)
        return a, m.enumerate_exact(x, as_of=t), "flat" if not a[0] else None
    if key in ("ML07", "ML08"):
        if x.available != q.available or x.as_of != t or not m._valid(x):
            raise ValueError
        i = int(key == "ML08")
        a, b = (model.predict(x, as_of=t)[i] for model in pair)
        return a, b, None
    if key in ("ML09", "ML10"):
        a, b = (model.predict(x, available=q.available, as_of=t) for model in pair)
        if a is None:
            return a, b, "insufficient_support"
        return a, b, "unknown_review" if key == "ML10" and a[1] == "unknown" else None
    if key == "ML11":
        a, b = (model.predict(x, as_of=t) for model in pair)
        return a, b, "low_confidence" if max(a) < .60 else None
    return pair, pair.random_search, None


def _one(key, spec, artifact, q):
    t = q.as_of if type(q) is Query and _time(spec, q.as_of) else None
    def result(reason, a=None, b=None):
        return Result(key, spec.sha256, artifact.digest, t, reason, a, b)

    if q is None:
        return result("missing_input")
    if type(q) is not Query or type(q.payload) is not spec.payload:
        return result("unsupported_input")
    if t is None or not _time(spec, q.available) or q.available > t:
        return result("invalid_timestamp")
    if artifact.reason:
        return result(artifact.reason)
    if artifact.cutoff is not None and t < artifact.cutoff:
        return result("before_cutoff")
    if key == "ML12" and (q.available != artifact.cutoff or t >= 2**40):
        return result("invalid_timestamp")
    try:
        a, b, reason = _run(key, spec.api, artifact.pair, q)
        return result(reason, a, b)
    except (ValueError, TypeError, AttributeError, ArithmeticError, IndexError):
        return result("unsupported_input")


@dataclass(frozen=True)
class _Shadow:
    artifacts: tuple

    def evaluate(self, queries):
        return {k: _one(k, REGISTRY[k], a, queries.get(k)) for k, a in self.artifacts}


def freeze(development):
    """Fit once on declared synthetic development records only."""
    return _Shadow(tuple((k, _prepare(k, spec, development.get(k)))
                         for k, spec in REGISTRY.items()))
