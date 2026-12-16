"""Pinned research dependencies and separate synthetic and observed checks."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from types import ModuleType

ROOT = Path("/srv/gdv2-research/validation")
PINS = {
    "store": ("012-memory-performance/learning/store.py",
        "719a538500650d2fc74c533b7b5ccab5b4bb442368e3251a52ed6c6bd1588f78"),
    "cache": ("012-memory-performance/learning/cache.py",
        "8b7de3d8c8bacf10374951a60e6fd8b64e70e5b54300fdb1adf289eea56fa137"),
    "proposals": ("012-memory-performance/learning/proposals.py",
        "e35ad4f5f891611ebd3e6f9872fb41af53997da0614adcf56b1cd8be14a0ce2d"),
    "models": ("036-ml-unification/ml_shadow/models.py",
        "134dcea37a08bfde4e13bc9f99cfeaa629675a06189c767ba24d3e141ff69513"),
    "LABEL-READINESS": ("037-data-label-readiness/LABEL-READINESS.md",
        "0d6c647bac681f0ce6d0b952d8a63be9e05e3ebaa8b93492ec6229725b4da667"),
    "ML-CANDLE-RESULTS": ("040-ml-candle-integration/ML-CANDLE-RESULTS.json",
        "4c161dd6d0222c2257b69308dd0e7eb6cde0cd3837234f899c6143ced59fe3a5"),
}


def checked(key):
    path, expected = PINS[key]
    try:
        data = (ROOT / path).read_bytes()
    except OSError as exc:
        raise RuntimeError(f"BLOCKED unavailable staged evidence {path}") from exc
    if sha256(data).hexdigest() != expected:
        raise RuntimeError(f"BLOCKED changed staged evidence {path}")
    return data


def _load(key):
    source = checked(key)
    name = __package__ + "._staged." + key
    module = ModuleType(name)
    module.__package__ = name.rpartition(".")[0]
    sys.modules[name] = module
    try:
        exec(compile(source, PINS[key][0], "exec"), vars(module))
    except (ImportError, OSError) as exc:
        del sys.modules[name]
        raise RuntimeError(f"BLOCKED dependency of {key}: {exc}") from exc
    return module


_package = __package__ + "._staged"
sys.modules[_package] = ModuleType(_package)
sys.modules[_package].__path__ = []
memory = _load("store")
cache = _load("cache")
queue = _load("proposals")
shadow = _load("models")  # 036 verifies 034 and supplies native class identities.
native = shadow.REGISTRY["ML12"].api


def observed_summary():
    readiness = checked("LABEL-READINESS")
    report = json.loads(checked("ML-CANDLE-RESULTS"))
    calls = report["calls"]
    expected = {f"ML{i:02}": {"missing_labels" if i <= 4 else "missing_input": calls}
                for i in range(1, 13)}
    if (b"zero verified point-in-time labels" not in readiness
            or report["authenticated_labels"] != 0 or report["predictions"] != 0
            or report["status"] != "NOT_CERTIFIED"
            or calls != sum(report["calls_by_ist_day"].values())
            or report["native_abstentions"] != expected):
        raise ValueError("BLOCKED inconsistent observed evidence")
    return calls, expected


def synthetic(shift=False):
    """One decision per artificial UTC day. Features depend only on day."""
    rows = []
    for i in range(40):
        t = (i + 1 + int(i >= 20)) * native.DAY
        x = tuple(((i * j) % 7 - 3) / 10000 for j in range(1, 6))
        y = int(i % 4 != 0) if shift and i >= 20 else i % 2
        rows.append(native.Row(t, x, t + 300, y))
    return shadow.Development(rows[-1].matured, tuple(rows),
                              calibration=rows[20].as_of)


def replay(model, cutoff):
    t = cutoff + 2 * native.DAY
    return model.evaluate({"ML11": shadow.Query(t, t, (0.,) * 5),
                           "ML12": shadow.Query(t, cutoff)})
