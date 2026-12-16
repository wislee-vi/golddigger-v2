"""Equal-weight, one matched historical path per earlier session."""
from dataclasses import dataclass
from datetime import datetime, timedelta
from math import ceil
from random import Random
from statistics import fmean, pvariance

from . import aware, finite, reject
from .fair_value import Contract, estimate


@dataclass(frozen=True)
class Path:
    contract: Contract
    start: datetime
    available: datetime
    spot_return: float
    # Each closed minute's bid low, high, close divided by historical entry ask.
    bids: tuple
    regime: str


def _outcome(path, horizon, ask, target, stop):
    if not isinstance(path.bids, tuple) or len(path.bids) != horizon:
        return "missing", None
    first = None
    for bar in path.bids:
        if not isinstance(bar, tuple) or len(bar) != 3 or not finite(*bar):
            return "missing", None
        low, high, close = bar
        if not 0 <= low <= close <= high:
            return "missing", None
        if first is None:
            if low*ask <= stop and high*ask >= target:
                return "ambiguous", None
            if low*ask <= stop:
                first = ("stop", low*ask)
            elif high*ask >= target:
                first = ("target", target)
    return first or ("neither", close*ask)


def _quantile(sorted_values, p):
    return sorted_values[ceil(p*len(sorted_values))-1]


def evaluate(at, s, paths, *, horizon, regime, target, stop, risk_allowed=False):
    """One-lot hypothetical long vs flat. No automatic entry or sizing."""
    quote = estimate(at,s)
    if "premium_band" not in quote:
        return quote
    if not (type(horizon) is int and 1 <= horizon <= 375 and regime
            and finite(target,stop) and 0 < stop < s.ask < target
            and at+timedelta(minutes=horizon) < s.contract.expiry):
        return reject("invalid_plan")
    counts = dict(target=0, stop=0, neither=0, ambiguous=0, missing=0)
    sessions = {}
    for p in paths:
        if not isinstance(p,Path) or not aware(p.available) or p.available > at:
            continue
        if not aware(p.start) or p.start >= at:
            continue
        day = p.start.astimezone(at.tzinfo).date()
        if day >= at.date() or p.regime != regime or p.contract != s.contract:
            continue
        if day in sessions:
            return reject("duplicate_session")
        finish = p.start+timedelta(minutes=horizon)
        if (finish > p.available or finish.astimezone(at.tzinfo).date() != day
                or not finite(p.spot_return) or p.spot_return <= -1):
            return reject("invalid_label")
        sessions[day] = p
    cash, spot = [], []
    lot = s.contract.lot
    for day in sorted(sessions):
        p = sessions[day]
        event, bid = _outcome(p,horizon,s.ask,target,stop)
        counts[event] += 1
        if bid is not None:
            cash.append((bid-s.ask-s.roundtrip_cost)*lot)
            spot.append(p.spot_return)
    n = len(sessions)
    result = dict(at=at, model="session-analog-v1", valuation=quote,
                  regime=regime, horizon_minutes=horizon, target=target, stop=stop,
                  sessions=n, counts=counts, flat_pnl=0, seed=17,
                  probabilities={k:v/n for k,v in counts.items()} if n else None)
    if len(cash) != n or n < 20:
        return result | reject("incomplete_or_sparse")
    risk = (s.ask-stop+s.roundtrip_cost)*lot
    capital = (s.ask+s.roundtrip_cost)*lot
    cash.sort()
    rng = Random(17)
    means = sorted(fmean(rng.choices(cash,k=n)) for _ in range(500))
    lower = _quantile(means,.05)
    mean = fmean(cash)
    tail = ceil(.05*n)
    result.update(underlying_mean_return=fmean(spot), premium_net_return=mean/capital,
                  expected_pnl=mean, expected_R=mean/risk, variance=pvariance(cash),
                  pnl_quantiles=tuple(_quantile(cash,p) for p in (.05,.5,.95)),
                  downside=sum(x < 0 for x in cash)/n, capital=capital,
                  var95=-cash[tail-1], cvar95=-fmean(cash[:tail]),
                  bootstrap_lower_pnl=lower)
    if risk_allowed is not True:
        return result | reject("risk_veto")
    if lower <= 0 or (target-s.ask-s.roundtrip_cost)*lot < 2*risk:
        return result | reject("weak_expectancy_or_reward")
    return result | dict(abstain=False, reason="research_only")
