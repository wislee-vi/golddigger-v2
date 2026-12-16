from dataclasses import dataclass, replace
from fractions import Fraction as F
from core.contracts import PositionState, Status, require
from .risk import Plan, Costs, number


@dataclass(frozen=True)
class Curve:
    equity: F
    peak: F
    worst: F = F(0)

    @property
    def drawdown(self):
        return (self.peak - self.equity) / self.peak

    def update(self, equity):
        point = Curve(equity, max(self.peak, equity), self.worst)
        return replace(point, worst=max(self.worst, point.drawdown))


@dataclass(frozen=True)
class Holding:
    state: PositionState
    plan: Plan
    costs: Costs
    strategy: str
    initial_risk: F
    breached_plan: bool

    def net(self, slipped_exit):
        return (number(slipped_exit) - number(self.state.entry)) * self.plan.quantity - self.costs.fees

    def net_r(self, slipped_exit):
        return self.net(slipped_exit) / self.initial_risk

    @property
    def breakeven(self):
        return (number(self.state.entry) + self.costs.fees / self.plan.quantity) / (1 - self.costs.slip)

    def _transition(self, at, source, status, reason, stop=None):
        s = self.state
        require(at >= s.timestamp and s.status is not Status.CLOSED, "invalid transition")
        stop = s.stop if stop is None else stop
        require(number(stop) >= number(s.stop), "stop widening")
        return replace(self, state=replace(s, timestamp=at, available_at=at, source_hash=source,
                                           status=status, reason_codes=(reason,), stop=stop))
