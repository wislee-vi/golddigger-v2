"""Exact INR calculations from decimal representations of WP01 prices."""
from fractions import Fraction as F
from dataclasses import dataclass
from core.contracts import Instrument, Side, require


def number(x):
    require(type(x) in (int, float, F) and abs(x) <= 2**53, "finite number required")
    return F(str(x))


@dataclass(frozen=True)
class Costs:
    slip: F
    fees: F

    def __post_init__(self):
        for key in ("slip", "fees"):
            object.__setattr__(self, key, number(getattr(self, key)))
        require(0 <= self.slip < 1 and self.fees >= 0, "invalid costs")

    def sell(self, price):
        return number(price) * (1 - self.slip)


@dataclass(frozen=True)
class Plan:
    quantity: int
    premium_with_fees: F
    risk: F
    reward: F
    breakeven: F
    allowance: F

    @property
    def net_rr(self):
        return self.reward / self.risk


def size(o, costs, cash, allowance, minimum):
    buy = number(o.entry) * (1 + costs.slip)
    downside = buy - costs.sell(o.stop)
    lot = o.instrument.lot_size
    units = min((cash - costs.fees) // buy, (allowance - costs.fees) // downside)
    q = units // lot * lot
    if q <= 0:
        return None
    debit = buy * q + costs.fees
    risk = debit - costs.sell(o.stop) * q
    reward = costs.sell(o.target) * q - debit
    if reward < minimum * risk:
        return None
    return Plan(q, debit, risk, reward, debit / q / (1 - costs.slip), allowance)


def band(dd):
    return max(0, 4 - sum(dd >= F(i, 100) for i in range(2, 6))) * F(1, 4)


@dataclass(frozen=True)
class Evidence:
    monthly_contract: Instrument
    fresh: bool
    valid: bool
    session: str
    regime: str
    score: float
    exceptional_verified: bool
    strategy: str

    def limit(self, o, profile, streak, dd):
        if (self.valid is not True or self.fresh is not True
                or type(self.monthly_contract) is not Instrument or self.monthly_contract != o.instrument
                or self.session not in ("golden", "caution")
                or self.regime not in ("trend", "range")
                or type(self.exceptional_verified) is not bool
                or type(self.strategy) is not str or not self.strategy.strip()
                or type(self.score) not in (int, float) or not 0 <= self.score <= 100
                or streak >= 3):
            return 0
        challenger = profile["peak_drawdown_stop_pct"] is not None
        if challenger and self.score < profile[self.session + "_score"]:
            return 0
        exceptional = self.exceptional_verified and self.score >= 90
        base = profile["exceptional_risk" if exceptional else "standard_risk"]
        if challenger:
            base *= band(dd)
        if self.session == "caution":
            base *= F(3, 4)
        if self.regime == "range":
            base *= F(1, 2)
        if o.instrument.side is Side.PE and not exceptional:
            base *= F(3, 4)
        return base * (F(1, 2) if streak >= 2 else 1)
