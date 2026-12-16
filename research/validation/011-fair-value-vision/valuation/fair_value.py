"""European spot Black-Scholes. All monetary inputs per unit except where named."""
from dataclasses import dataclass
from datetime import datetime, timedelta
from math import exp, log, sqrt
from statistics import NormalDist

from . import aware, finite, reject

YEAR = 365*86400
cdf = NormalDist().cdf


@dataclass(frozen=True)
class Contract:
    symbol: str
    side: str
    strike: float
    expiry: datetime
    lot: int


@dataclass(frozen=True)
class Snapshot:
    contract: Contract
    observed: datetime
    available: datetime
    spot: float
    bid: float
    ask: float
    depth: int
    rate: float
    dividend: float
    iv_low: float
    iv_high: float
    source: str
    verified_ex_quote: bool
    error_bound: float
    calibration_sessions: int
    roundtrip_cost: float


def _price(s, spot, iv, seconds):
    c = s.contract
    t = seconds/YEAR
    sign = 1 if c.side == "CE" else -1
    x = spot*exp(-s.dividend*t)
    y = c.strike*exp(-s.rate*t)
    v = iv*sqrt(t)
    d = log(x/y)/v + v/2
    return max(0., sign*(x*cdf(sign*d)-y*cdf(sign*(d-v))))


def estimate(at, s):
    if not isinstance(s, Snapshot) or not isinstance(s.contract, Contract):
        return reject("missing_snapshot")
    c = s.contract
    if not (all(map(aware, (at,s.observed,s.available,c.expiry)))
            and s.observed <= s.available <= at < c.expiry
            and at-s.observed <= timedelta(seconds=60)):
        return reject("stale_or_unavailable")
    if not (c.symbol and c.side in ("CE","PE") and type(c.lot) is int
            and type(s.depth) is int and s.depth >= c.lot > 0
            and s.source and s.verified_ex_quote is True
            and type(s.calibration_sessions) is int and s.calibration_sessions >= 20
            and finite(c.strike,s.spot,s.bid,s.ask,s.rate,s.dividend,s.iv_low,
                       s.iv_high,s.error_bound,s.roundtrip_cost)
            and min(c.strike,s.spot,s.bid,s.error_bound) > 0 and s.ask >= s.bid
            and 0 < s.iv_low < s.iv_high and s.roundtrip_cost >= 0):
        return reject("invalid_market_or_uncertainty")
    seconds = (c.expiry-at).total_seconds()
    try:
        x = s.spot*exp(-s.dividend*seconds/YEAR)
        y = c.strike*exp(-s.rate*seconds/YEAR)
        if c.side == "PE":
            x,y = y,x
        floor = max(0., x-y)
        if s.ask < floor or s.bid > x:
            return reject("arbitrage_bounds")
        iv = (s.iv_low+s.iv_high)/2
        base = _price(s,s.spot,iv,seconds)
        lo = max(floor,_price(s,s.spot,s.iv_low,seconds)-s.error_bound)
        hi = min(x,_price(s,s.spot,s.iv_high,seconds)+s.error_bound)
        elapsed = min(86400,seconds/2)
        bumps = dict(spot_up_1pct=_price(s,s.spot*1.01,iv,seconds)-base,
                     spot_down_1pct=_price(s,s.spot*.99,iv,seconds)-base,
                     iv_up_1_point=_price(s,s.spot,iv+.01,seconds)-base,
                     time_decay=_price(s,s.spot,iv,seconds-elapsed)-base)
        if not finite(base,lo,hi,*bumps.values()) or not lo < hi:
            return reject("unstable")
    except ArithmeticError:
        return reject("unstable")
    except ValueError:
        return reject("unstable")
    edge = lo-s.ask-s.roundtrip_cost
    rich = s.bid-hi-s.roundtrip_cost
    label = "under" if edge > 0 else "over" if rich > 0 else "overlap"
    return dict(abstain=label=="overlap", reason=label, at=at, inputs=s,
                premium_band=(lo,hi), theoretical=base, sensitivity=bumps,
                decay_seconds=elapsed, net_lower_edge=edge,
                residual_z=((s.ask+s.bid)/2-base)/((hi-lo)/2))
