"""Closed-bar evidence adapter. All signed readings use positive for up."""
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from math import isfinite

from core.contracts import IST, require

MINUTE = timedelta(minutes=1)
LADDER = (3, 5, 15, 30, 60)
SIGNS = ("structure", "opening_break", "pressure", "ema9_21", "di", "regime",
         "expansion", "premium", "proxy_transition", "exhaustion")
UNITS = {**dict.fromkeys(SIGNS, "sign"),
         **{f"trend{n}": "sign" for n in LADDER},
         "proxy_distance": "ATR", "acceleration": "ATR", "move": "ATR",
         "efficiency": "ratio", "adx": "index", "rsi": "index", "vix": "index",
         "atr": "points", "iv": "percent", "oi": "units",
         "relative_volume": "ratio", "room": "ATR", "option_vwap": "INR"}


@dataclass(frozen=True)
class Reading:
    name: str
    value: float | None
    observed_at: datetime
    available_at: datetime
    lookback: int
    source: str
    units: str


def golden_hour_window(at):
    require(at.utcoffset() is not None, "aware timestamp")
    t = at.astimezone(IST).time()
    if time(9, 15) <= t < time(9, 30):
        return "observe"
    if not time(9, 30) <= t < time(14, 45):
        return "closed"
    if any(a <= t < b for a, b in ((time(9, 30), time(9, 45)),
                                    (time(11, 30), time(12)),
                                    (time(13), time(13, 30)))):
        return "golden"
    return "caution"


def indicators_friend(at, readings):
    """Each ladder value must reference the latest completed session-aligned bar."""
    require(at.utcoffset() is not None, "aware timestamp")
    local = at.astimezone(IST)
    start = local.replace(hour=9, minute=15, second=0, microsecond=0)
    values = dict.fromkeys(UNITS)
    seen = set()
    for r in readings:
        k, v = r.name, r.value
        require(k in values and k not in seen, "unknown or duplicate reading")
        seen.add(k)
        n = int(k[5:]) if k.startswith("trend") else 1
        end = start + ((local - start) // (n * MINUTE)) * n * MINUTE
        if (end <= start or end != r.observed_at or r.available_at.utcoffset() is None
                or not end <= r.available_at <= at or not r.source
                or type(r.lookback) is not int or r.lookback < n or r.units != UNITS[k]
                or type(v) not in (int, float) or abs(v) > 2**53 or not isfinite(v)):
            continue
        if r.units == "sign" and v not in (-1, 0, 1):
            continue
        if k in ("adx", "rsi") and not 0 <= v <= 100:
            continue
        if k == "efficiency" and not 0 <= v <= 1:
            continue
        if k in ("move", "room", "oi", "iv", "relative_volume") and v < 0:
            continue
        if k in ("atr", "option_vwap", "vix") and v <= 0:
            continue
        values[k] = v
    return values


@dataclass(frozen=True)
class Horizon:
    """Optional frozen underlying forecast. Never an option outcome or a vote."""
    minutes: int
    available_at: datetime
    trained_through: datetime
    model_hash: str
    probabilities: tuple[float, float, float]  # up, down, range
    expected_points: float
    quantiles: tuple[float, float, float]
    prior_sessions: int
    uncertainty: float
    in_distribution: bool
    invalidation: str


def shadow(at, forecasts):
    """Keep conflicts visible and abstain independently for each horizon."""
    end = at.astimezone(IST).replace(hour=15, minute=30, second=0, microsecond=0)
    result = []
    for n in (5, 15, 30, 60, 120):
        matches = [f for f in forecasts if type(f.minutes) is int and f.minutes == n]
        if len(matches) != 1 or at+n*MINUTE > end:
            continue
        f = matches[0]
        if (f.available_at != at or f.trained_through.utcoffset() is None
                or f.trained_through.astimezone(IST).date() >= end.date()
                or f.in_distribution is not True or not f.invalidation
                or type(f.prior_sessions) is not int or f.prior_sessions < 20
                or type(f.probabilities) is not tuple or type(f.quantiles) is not tuple
                or len(f.probabilities) != 3 or len(f.quantiles) != 3):
            continue
        numbers = (*f.probabilities, *f.quantiles, f.expected_points, f.uncertainty)
        if (all(type(x) in (int, float) and abs(x) <= 2**53 and isfinite(x) for x in numbers)
                and all(0 <= x <= 1 for x in (*f.probabilities, f.uncertainty))
                and abs(sum(f.probabilities)-1) <= 1e-9
                and tuple(sorted(f.quantiles)) == f.quantiles):
            result.append(f)
    return tuple(result)
