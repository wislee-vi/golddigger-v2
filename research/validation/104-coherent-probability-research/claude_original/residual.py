"""GD-101: prior-anchored residual multiclass softmax classifier.

Isolated research implementation. Standard library only.

Model
-----
    logit_k(x) = log(prior_k) + sum_j W[k][j] * z_j(x)
    p(k | x)   = softmax(logit(x))_k

* ``prior_k`` is the Laplace-smoothed training class prevalence
  (alpha = 1). It is a fixed intercept: there is no free bias term.
* ``z_j`` is the feature standardized with mean / population std computed on
  the training split only, then clipped to [-Z_CLIP, Z_CLIP]. Features that
  are constant on the training split always map to z = 0.
* ``W`` (the residual weights) is fit by minimizing
      mean_i NLL_i + (lambda / (2 n)) * ||W||^2
  with deterministic full-batch Nesterov accelerated gradient descent with
  gradient-based restart.
* Candidates: exact prior fallback (W = 0) and lambda in LAMBDA_GRID.
  Selection uses only the mean log loss on the chronological calibration
  split. Ties (within TIE_TOL) prefer the prior fallback, then the larger
  lambda.

Data hygiene
------------
* Every row carries ``decision_ts`` (when the prediction would have been made)
  and ``label_mature_ts`` (when the outcome becomes known);
  ``label_mature_ts >= decision_ts`` is required.
* Decision timestamps must be unique across train and calibration.
* Every training decision must precede every calibration decision, and every
  training label must be mature strictly before the first calibration
  decision. Otherwise the fit is rejected.
* Optional ``as_of_ts``: all labels used must be mature at that time.
* Inputs must be finite real numbers (not bool) with |x| <= feature_bound.
* Prediction accepts only a mapping with exactly the validated feature names;
  outcomes / labels / rows are never consumed at prediction time.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, Hashable, List, Mapping, Optional, Sequence, Tuple

LAMBDA_GRID: Tuple[float, ...] = (0.1, 1.0, 10.0, 100.0)
LAPLACE_ALPHA = 1.0
DEFAULT_FEATURE_BOUND = 1e6
Z_CLIP = 10.0
TIE_TOL = 1e-12
CONSTANT_STD_REL_TOL = 1e-12
RESERVED_FEATURE_NAMES = frozenset(
    {"label", "outcome", "target", "y", "decision_ts", "label_mature_ts"}
)

__all__ = [
    "LAMBDA_GRID",
    "Row",
    "FittedResidualModel",
    "fit",
]


@dataclass(frozen=True, eq=False)
class Row:
    """One labelled observation.

    decision_ts:      time at which the decision/prediction is made.
    label_mature_ts:  time at which ``label`` becomes known (>= decision_ts).
    features:         mapping feature name -> bounded finite number.
    label:            class label (must be one of the declared classes).
    """

    decision_ts: float
    label_mature_ts: float
    features: Mapping[str, float]
    label: Hashable


# --------------------------------------------------------------------------- #
# Validation helpers
# --------------------------------------------------------------------------- #


def _finite_real(value: object, what: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{what} must be an int or float, got {type(value).__name__}")
    out = float(value)
    if not math.isfinite(out):
        raise ValueError(f"{what} must be finite, got {value!r}")
    return out


def _bounded_feature(value: object, what: str, bound: float) -> float:
    out = _finite_real(value, what)
    if abs(out) > bound:
        raise ValueError(f"{what}={out!r} exceeds bound {bound!r}")
    return out


def _validate_feature_names(feature_names: Sequence[str]) -> Tuple[str, ...]:
    if isinstance(feature_names, str):
        raise ValueError("feature_names must be a sequence of strings, not a string")
    names = tuple(feature_names)
    if not names:
        raise ValueError("at least one feature name is required")
    for name in names:
        if not isinstance(name, str) or not name:
            raise ValueError(f"feature names must be non-empty strings, got {name!r}")
        if name.lower() in RESERVED_FEATURE_NAMES:
            raise ValueError(f"feature name {name!r} is reserved (outcome/timing field)")
    if len(set(names)) != len(names):
        raise ValueError("duplicate feature names")
    return names


def _validate_classes(classes: Sequence[Hashable]) -> Tuple[Hashable, ...]:
    if isinstance(classes, str):
        raise ValueError("classes must be a sequence, not a string")
    out = tuple(classes)
    if len(out) < 2:
        raise ValueError("at least two classes are required")
    if len(set(out)) != len(out):
        raise ValueError("duplicate classes")
    return out


def _validate_features(
    features: object, feature_names: Tuple[str, ...], bound: float
) -> Tuple[float, ...]:
    if not isinstance(features, Mapping):
        raise ValueError("features must be a mapping of feature name -> number")
    keys = set(features.keys())
    expected = set(feature_names)
    if keys != expected:
        missing = sorted(map(str, expected - keys))
        extra = sorted(map(str, keys - expected))
        raise ValueError(f"feature keys mismatch; missing={missing} extra={extra}")
    return tuple(
        _bounded_feature(features[name], f"feature {name!r}", bound)
        for name in feature_names
    )


def _validate_split(
    rows: Sequence[Row],
    split: str,
    feature_names: Tuple[str, ...],
    class_index: Dict[Hashable, int],
    bound: float,
) -> List[Tuple[float, float, Tuple[float, ...], int]]:
    rows = list(rows)
    if not rows:
        raise ValueError(f"{split} split is empty")
    out = []
    for i, row in enumerate(rows):
        if not isinstance(row, Row):
            raise ValueError(f"{split}[{i}] is not a Row")
        d_ts = _finite_real(row.decision_ts, f"{split}[{i}].decision_ts")
        m_ts = _finite_real(row.label_mature_ts, f"{split}[{i}].label_mature_ts")
        if m_ts < d_ts:
            raise ValueError(
                f"{split}[{i}]: label_mature_ts {m_ts!r} precedes decision_ts {d_ts!r}"
            )
        try:
            y = class_index[row.label]
        except (KeyError, TypeError):
            raise ValueError(f"{split}[{i}]: label {row.label!r} not in declared classes")
        x = _validate_features(row.features, feature_names, bound)
        out.append((d_ts, m_ts, x, y))
    out.sort(key=lambda r: r[0])  # unique timestamps => total order
    return out


def _validate_chronology(train, cal, as_of_ts: Optional[float]) -> None:
    all_ts = [r[0] for r in train] + [r[0] for r in cal]
    if len(set(all_ts)) != len(all_ts):
        raise ValueError("duplicate decision timestamps across train/calibration rows")
    first_cal = cal[0][0]
    last_train_decision = train[-1][0]
    if last_train_decision >= first_cal:
        raise ValueError(
            "overlapping splits: training decision at "
            f"{last_train_decision!r} is not before first calibration decision {first_cal!r}"
        )
    last_train_maturity = max(r[1] for r in train)
    if last_train_maturity >= first_cal:
        raise ValueError(
            "label maturity overlap: a training label matures at "
            f"{last_train_maturity!r}, not strictly before first calibration "
            f"decision {first_cal!r}"
        )
    if as_of_ts is not None:
        as_of = _finite_real(as_of_ts, "as_of_ts")
        latest = max(max(r[1] for r in train), max(r[1] for r in cal))
        if latest > as_of:
            raise ValueError(
                f"label matures at {latest!r}, after as_of_ts {as_of!r}; immature labels"
            )


# --------------------------------------------------------------------------- #
# Numerics
# --------------------------------------------------------------------------- #


def _logsumexp(values: Sequence[float]) -> float:
    m = max(values)
    return m + math.log(math.fsum(math.exp(v - m) for v in values))


class _Standardizer:
    """Training-only standardization. Constant features map to 0."""

    def __init__(self, train_x: Sequence[Tuple[float, ...]], n_features: int):
        n = len(train_x)
        means: List[float] = []
        scales: List[Optional[float]] = []
        for j in range(n_features):
            col = [x[j] for x in train_x]
            mu = math.fsum(col) / n
            var = math.fsum((v - mu) * (v - mu) for v in col) / n
            sd = math.sqrt(var)
            if sd <= CONSTANT_STD_REL_TOL * max(1.0, abs(mu)):
                scales.append(None)
            else:
                scales.append(sd)
            means.append(mu)
        self.means = tuple(means)
        self.scales = tuple(scales)
        self.active = tuple(j for j, s in enumerate(scales) if s is not None)

    def transform(self, x: Tuple[float, ...]) -> List[float]:
        z = []
        for j in self.active:
            v = (x[j] - self.means[j]) / self.scales[j]
            if v > Z_CLIP:
                v = Z_CLIP
            elif v < -Z_CLIP:
                v = -Z_CLIP
            z.append(v)
        return z


def _objective_and_grad(
    w: List[float],
    Z: List[List[float]],
    Y: List[int],
    log_prior: Tuple[float, ...],
    lam: float,
) -> Tuple[float, List[float]]:
    n = len(Z)
    k_classes = len(log_prior)
    d = len(Z[0]) if Z else 0
    grad = [0.0] * (k_classes * d)
    losses = []
    for z, y in zip(Z, Y):
        logits = []
        for k in range(k_classes):
            base = k * d
            s = log_prior[k]
            for j in range(d):
                s += w[base + j] * z[j]
            logits.append(s)
        lse = _logsumexp(logits)
        losses.append(lse - logits[y])
        for k in range(k_classes):
            coeff = math.exp(logits[k] - lse) - (1.0 if k == y else 0.0)
            if coeff != 0.0:
                base = k * d
                for j in range(d):
                    grad[base + j] += coeff * z[j]
    reg = lam / n
    obj = math.fsum(losses) / n + 0.5 * reg * math.fsum(v * v for v in w)
    grad = [g / n + reg * v for g, v in zip(grad, w)]
    return obj, grad


def _fit_residual(
    Z: List[List[float]],
    Y: List[int],
    log_prior: Tuple[float, ...],
    lam: float,
    max_iter: int,
    tol: float,
) -> Tuple[List[float], bool, int]:
    """Deterministic Nesterov AGD with gradient restart. Returns (w, converged, iters)."""
    n = len(Z)
    d = len(Z[0]) if Z else 0
    size = len(log_prior) * d
    w = [0.0] * size
    if size == 0:
        return w, True, 0
    max_sq = max(math.fsum(v * v for v in z) for z in Z)
    if max_sq == 0.0:
        return w, True, 0
    # Softmax NLL Hessian per row is (diag(p) - pp^T) (x) zz^T with spectral norm <= 0.5 ||z||^2.
    lipschitz = 0.5 * max_sq + lam / n
    step = 1.0 / lipschitz
    v = list(w)
    t = 1.0
    for it in range(1, max_iter + 1):
        _, g = _objective_and_grad(v, Z, Y, log_prior, lam)
        if max(abs(x) for x in g) < tol:
            return v, True, it
        w_new = [vi - step * gi for vi, gi in zip(v, g)]
        delta = [a - b for a, b in zip(w_new, w)]
        if math.fsum(gi * di for gi, di in zip(g, delta)) > 0.0:
            t = 1.0
            v = list(w_new)
        else:
            t_new = 0.5 * (1.0 + math.sqrt(1.0 + 4.0 * t * t))
            mom = (t - 1.0) / t_new
            v = [a + mom * di for a, di in zip(w_new, delta)]
            t = t_new
        w = w_new
    _, g = _objective_and_grad(w, Z, Y, log_prior, lam)
    return w, max(abs(x) for x in g) < tol, max_iter


def _mean_log_loss(
    w: Optional[List[float]],
    Z: List[List[float]],
    Y: List[int],
    log_prior: Tuple[float, ...],
) -> float:
    k_classes = len(log_prior)
    d = len(Z[0]) if Z else 0
    losses = []
    for z, y in zip(Z, Y):
        if w is None:
            losses.append(-log_prior[y])
            continue
        logits = []
        for k in range(k_classes):
            base = k * d
            s = log_prior[k]
            for j in range(d):
                s += w[base + j] * z[j]
            logits.append(s)
        losses.append(_logsumexp(logits) - logits[y])
    return math.fsum(losses) / len(Y)


# --------------------------------------------------------------------------- #
# Public API
# --------------------------------------------------------------------------- #


class FittedResidualModel:
    """Immutable fitted model. Predicts from validated features only."""

    def __init__(
        self,
        classes: Tuple[Hashable, ...],
        feature_names: Tuple[str, ...],
        feature_bound: float,
        prior: Tuple[float, ...],
        standardizer: _Standardizer,
        weights: Tuple[Tuple[float, ...], ...],
        selected_lambda: Optional[float],
        calibration_log_loss: Dict[Optional[float], float],
        converged: Dict[float, bool],
    ):
        self._classes = classes
        self._feature_names = feature_names
        self._feature_bound = feature_bound
        self._prior = prior
        self._log_prior = tuple(math.log(p) for p in prior)
        self._std = standardizer
        self._weights = weights  # K x n_features, zeros for constant features
        self._is_prior = selected_lambda is None or all(
            v == 0.0 for row in weights for v in row
        )
        self.selected_lambda = selected_lambda
        self.calibration_log_loss = dict(calibration_log_loss)
        self.converged = dict(converged)

    @property
    def classes(self) -> Tuple[Hashable, ...]:
        return self._classes

    @property
    def feature_names(self) -> Tuple[str, ...]:
        return self._feature_names

    @property
    def prior(self) -> Dict[Hashable, float]:
        return dict(zip(self._classes, self._prior))

    @property
    def weights(self) -> Tuple[Tuple[float, ...], ...]:
        return self._weights

    @property
    def standardization(self) -> Tuple[Tuple[float, ...], Tuple[Optional[float], ...]]:
        return self._std.means, self._std.scales

    @property
    def is_prior_fallback(self) -> bool:
        return self._is_prior

    def predict_proba(self, features: Mapping[str, float]) -> Dict[Hashable, float]:
        """Class probabilities from a feature mapping (exact validated keys only)."""
        if isinstance(features, Row):
            raise ValueError("pass a feature mapping, not a Row (outcomes are never used)")
        x = _validate_features(features, self._feature_names, self._feature_bound)
        if self._is_prior:
            return dict(zip(self._classes, self._prior))
        z = self._std.transform(x)
        active = self._std.active
        logits = []
        for k in range(len(self._classes)):
            row = self._weights[k]
            s = self._log_prior[k]
            for jj, j in enumerate(active):
                s += row[j] * z[jj]
            logits.append(s)
        m = max(logits)
        exps = [math.exp(v - m) for v in logits]
        total = math.fsum(exps)
        probs = [e / total for e in exps]
        if not all(math.isfinite(p) and 0.0 <= p <= 1.0 for p in probs):
            raise ArithmeticError("non-finite probability produced")
        return dict(zip(self._classes, probs))


def fit(
    train_rows: Sequence[Row],
    calibration_rows: Sequence[Row],
    feature_names: Sequence[str],
    classes: Sequence[Hashable],
    *,
    feature_bound: float = DEFAULT_FEATURE_BOUND,
    as_of_ts: Optional[float] = None,
    max_iter: int = 1000,
    tol: float = 1e-8,
) -> FittedResidualModel:
    """Fit residual weights on train, select candidate on calibration only."""
    names = _validate_feature_names(feature_names)
    cls = _validate_classes(classes)
    bound = _finite_real(feature_bound, "feature_bound")
    if bound <= 0.0:
        raise ValueError("feature_bound must be positive")
    if isinstance(max_iter, bool) or not isinstance(max_iter, int) or max_iter < 1:
        raise ValueError("max_iter must be a positive int")
    tol = _finite_real(tol, "tol")
    if tol <= 0.0:
        raise ValueError("tol must be positive")

    class_index = {c: i for i, c in enumerate(cls)}
    train = _validate_split(train_rows, "train", names, class_index, bound)
    cal = _validate_split(calibration_rows, "calibration", names, class_index, bound)
    _validate_chronology(train, cal, as_of_ts)

    # Fixed Laplace-smoothed prior intercept from training labels only.
    n = len(train)
    k_classes = len(cls)
    counts = [0] * k_classes
    for r in train:
        counts[r[3]] += 1
    prior = tuple(
        (counts[k] + LAPLACE_ALPHA) / (n + LAPLACE_ALPHA * k_classes)
        for k in range(k_classes)
    )
    log_prior = tuple(math.log(p) for p in prior)

    std = _Standardizer([r[2] for r in train], len(names))
    Z_tr = [std.transform(r[2]) for r in train]
    Y_tr = [r[3] for r in train]
    Z_cal = [std.transform(r[2]) for r in cal]
    Y_cal = [r[3] for r in cal]

    # Candidate order defines tie-breaking: prior first, then most regularized.
    cal_loss: Dict[Optional[float], float] = {None: _mean_log_loss(None, Z_cal, Y_cal, log_prior)}
    fitted: Dict[Optional[float], Optional[List[float]]] = {None: None}
    converged: Dict[float, bool] = {}
    best_key: Optional[float] = None
    best_loss = cal_loss[None]
    for lam in sorted(LAMBDA_GRID, reverse=True):
        w, ok, _ = _fit_residual(Z_tr, Y_tr, log_prior, lam, max_iter, tol)
        fitted[lam] = w
        converged[lam] = ok
        loss = _mean_log_loss(w, Z_cal, Y_cal, log_prior)
        cal_loss[lam] = loss
        if loss < best_loss - TIE_TOL:
            best_loss = loss
            best_key = lam

    d_active = len(std.active)
    full = [[0.0] * len(names) for _ in range(k_classes)]
    w_sel = fitted[best_key]
    if w_sel is not None:
        for k in range(k_classes):
            for jj, j in enumerate(std.active):
                full[k][j] = w_sel[k * d_active + jj]
    weights = tuple(tuple(row) for row in full)

    return FittedResidualModel(
        classes=cls,
        feature_names=names,
        feature_bound=bound,
        prior=prior,
        standardizer=std,
        weights=weights,
        selected_lambda=best_key,
        calibration_log_loss=cal_loss,
        converged=converged,
    )
