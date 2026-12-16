"""One chronological, single-writer synthetic book per candidate."""
from collections import Counter
from datetime import timedelta
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
from types import MappingProxyType

import yaml
from core import contracts as c
from .risk import Evidence, Costs, number, size
from .state import Curve, Holding

PINS = {
    "aggressive": "769ff80d19c5aa7555b08cb0aa36bd0dced2de2f2e9a8657379f3c79e8c2dff7",
    "balanced": "544c9c33e2f95bca32c2e32f8996e7ec0e76d7c39e6051659836098bfc5095d7",
    "baseline": "efc11df87d3a00d11a21bf8e5c637f7ded62fd5e0d63e974a39c1f9d0a782095",
    "conservative": "f0d896d6e851793db26ac905e69b15584d99cffeafdafce13f1f9942582ae381",
}


def day(at):
    return at.astimezone(c.IST).date()


class LittleRat:
    def __init__(self, profile, candidate_hash, costs):
        c.require(profile in PINS and type(costs) is Costs, "profile and costs required")
        raw = (Path(c.__file__).resolve().parents[1] / "config" / (profile + ".yaml")).read_bytes()
        c.require(sha256(raw).hexdigest() == PINS[profile], "unreviewed configuration")
        self.profile = MappingProxyType(yaml.safe_load(raw))
        self.candidate = candidate_hash
        self.costs = costs
        capital = F(self.profile["starting_capital"])
        self.closed = self.marked = Curve(capital, capital)
        self.entries, self.losses, self.streak = Counter(), Counter(), Counter()
        self.daily, self.weekly = Counter(), Counter()
        self.seen = set()
        self.last = self.pending = self.position = self.last_exit = None
        self.mark_valid = True
        self.handovers = Counter()

    def _gate(self, o, evidence, intent):
        p = self.profile
        d, i = day(o.timestamp), o.instrument
        key = d, i.side
        if self.position or self.pending or o.opportunity_id in self.seen:
            return "exposure_or_duplicate", None
        if type(evidence) is not Evidence or evidence.fresh is None:
            return "missing", None
        if evidence.fresh is not True:
            return "stale", None
        expiry = i.expiry
        months = (expiry.year - d.year) * 12 + expiry.month - d.month
        if not 1 <= months <= p["expiry_months_ahead"]:
            return "expiry", None
        if (self.entries[key] >= p["max_" + i.side.value.lower() + "_entries"]
                or self.losses[key] >= p["max_losses_per_side"]):
            return "side_cap", None
        if intent is not None:
            if not (type(intent) is c.HandoverIntent and self.last_exit
                    and intent.position == self.last_exit.position and intent.target == i
                    and intent.candidate_hash == self.candidate
                    and self.last_exit.timestamp <= intent.timestamp <= o.timestamp < intent.expires_at
                    and day(self.last_exit.timestamp) == d and self.handovers[d] < 6):
                return "invalid_handover", None
        if self.last_exit:
            clock = "ordinary" if intent is None else "handover"
            if o.timestamp < self.last_exit.timestamp + timedelta(minutes=p[clock + "_cooldown_minutes"]):
                return "cooldown", None
        if type(evidence.strategy) is not str:
            return "missing", None
        limit = evidence.limit(o, p, self.streak[d, evidence.strategy], self.closed.drawdown)
        equity = self.closed.equity
        cap = min(limit, 5000, equity, p["daily_loss_budget"] + min(0, self.daily[d]),
                  p["weekly_loss_budget"] + min(0, self.weekly[d.isocalendar()[:2]]))
        peak_stop = p["peak_drawdown_stop_pct"]
        if peak_stop is not None:
            cap = min(cap, equity - self.closed.peak * F(100 - peak_stop, 100))
        plan = size(o, self.costs, equity, cap, number(p["min_net_rr"]))
        return ("approved" if plan else "policy_or_size"), plan

    def decide(self, o, evidence, source_hash, intent=None):
        """source_hash identifies the caller's complete as-of evidence inventory."""
        c.require(type(o) is c.Opportunity and o.candidate_hash == self.candidate
                  and (self.last is None or o.timestamp >= self.last), "invalid proposal stream")
        why, plan = self._gate(o, evidence, intent)
        reason = {"approved": c.Reason.APPROVED, "cooldown": c.Reason.COOLDOWN,
                  "missing": c.Reason.MISSING_QUOTE, "stale": c.Reason.STALE_QUOTE}.get(why, c.Reason.BUDGET)
        decision = c.RiskDecision(schema_version=1, timestamp=o.timestamp, available_at=o.timestamp,
                                  candidate_hash=self.candidate, source_hash=source_hash, reason_codes=(reason,),
                                  opportunity_id=o.opportunity_id, instrument=o.instrument,
                                  approved=bool(plan), quantity=plan.quantity if plan else 0)
        self.last = o.timestamp
        self.seen.add(o.opportunity_id)
        if plan:
            self.pending = (o, plan, evidence.strategy, intent is not None)
        return decision, plan, why

    def cancel(self, opportunity_id):
        c.require(self.pending and self.pending[0].opportunity_id == opportunity_id, "no reservation")
        self.pending = None

    def fill(self, event):
        c.require(type(event) is c.ExecutionEvent and event.candidate_hash == self.candidate
                  and self.last is not None and event.available_at >= self.last, "invalid fill stream")
        d = day(event.timestamp)
        ref = event.position
        key = d, ref.instrument.side
        if event.action is c.Action.ENTRY:
            c.require(self.pending and not self.position, "no reservation")
            o, plan, strategy, switch = self.pending
            c.require(event.decision_at == o.timestamp and day(o.timestamp) == d
                      and ref == c.PositionRef(o.opportunity_id, o.instrument, plan.quantity), "entry mismatch")
            debit = number(event.price) * ref.quantity + self.costs.fees
            risk = debit - self.costs.sell(o.stop) * ref.quantity
            reward = self.costs.sell(o.target) * ref.quantity - debit
            breach = (risk <= 0 or risk > plan.allowance or debit > self.closed.equity
                      or reward < number(self.profile["min_net_rr"]) * risk or event.price <= o.stop)
            status = c.Status.EXIT_PENDING if breach else c.Status.OPEN
            state = c.PositionState(schema_version=1, timestamp=event.timestamp, available_at=event.available_at,
                                    candidate_hash=self.candidate, source_hash=event.source_hash,
                                    reason_codes=(c.Reason(status.value),), position=ref, status=status,
                                    entry=event.price, stop=o.stop)
            self.position = Holding(state, plan, self.costs, strategy, risk if risk > 0 else plan.risk, breach)
            self.entries[key] += 1
            self.handovers[d] += int(switch)
            self.pending = None
            self.mark_valid = False
            self.last = event.timestamp
            return state
        h = self.position
        c.require(h and ref == h.state.position and h.state.status is not c.Status.UNRESOLVED,
                  "exit mismatch or reconciliation required")
        closed = h._transition(event.timestamp, event.source_hash, c.Status.CLOSED, c.Reason.CLOSED)
        net = h.net(event.price)
        self.daily[d] += net
        self.weekly[d.isocalendar()[:2]] += net
        self.losses[key] += int(net < 0)
        sk = d, h.strategy
        self.streak[sk] = self.streak[sk] + 1 if net < 0 else 0
        self.closed = self.closed.update(self.closed.equity + net)
        self.marked = self.marked.update(self.closed.equity)
        self.last_exit, self.last = event, event.timestamp
        self.position = None
        self.mark_valid = True
        return closed.state, net, h.net_r(event.price)

    def observe(self, ref, at, source_hash, price, fresh, next_stop=None):
        """Completed observation. Test the prior stop before a prospective update."""
        h = self.position
        c.require(h and ref == h.state.position and at > self.last
                  and h.state.status is not c.Status.UNRESOLVED, "invalid observation")
        if (fresh is not True or type(price) not in (int, float) or not 0 < price <= 2**53):
            reason = c.Reason.STALE_QUOTE if fresh is False else c.Reason.MISSING_QUOTE
            self.position = h._transition(at, source_hash, c.Status.UNRESOLVED, reason)
            self.mark_valid = False
        else:
            pending = h.state.status is c.Status.EXIT_PENDING or price <= h.state.stop
            stop = h.state.stop if pending or next_stop is None else next_stop
            status = c.Status.EXIT_PENDING if pending or price <= stop else c.Status.OPEN
            self.position = h._transition(at, source_hash, status, c.Reason(status.value), stop)
            self.marked = self.marked.update(self.closed.equity + h.net(self.costs.sell(price)))
            self.mark_valid = True
        self.last = at
        return self.position.state
