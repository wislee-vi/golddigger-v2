"""Single writer, fresh synthetic bracket study only."""
from dataclasses import replace
from decimal import Decimal, localcontext
from fractions import Fraction

from core import contracts as c
from integration.runner import Coordinator as Bracket, Result, digest, features, usable
from learning import record
from neural.evidence import MINUTE
from players import OperatorX, State
from .adapters import cache_window, direction, risk_input, valuation


class Coordinator:
    def __init__(self, db, candidate, memory, units, store, *, models=()):
        self.engine = Bracket(db, candidate, memory, units)
        self.book = self.engine.book
        self.store, self.models = store, models
        self.state = State()
        self.shadow = self.player = self.value = self.neural = None
        self.journal = []

    def run(self, frame, evidence, snapshot, openings, until, *, spot=None):
        e, b = self.engine, self.book
        if e.blocked or b.position or b.pending or not b.mark_valid or self.state.opened:
            return Result("blocked")
        c.require(frame.candidate_hash == b.candidate and until >= frame.at
                  and (e.clock is None or frame.at > e.clock), "invalid stream")
        e.clock = frame.at
        self.value = self.neural = self.player = None
        try:
            if self.state.at is not None:
                self._check()
            try:
                result = self._step(frame, evidence, snapshot, openings, until, spot)
            finally:
                self._cancel_unfilled()
            self._check()
            self.journal.append((frame, self.player, self.shadow, self.value,
                                 self.neural, result, self.state))
            return result
        except Exception:
            e.blocked = True
            if b.position:
                self.state = replace(self.state, unresolved=True)
            raise

    def _cancel_unfilled(self):
        if self.book.pending:
            self.book.cancel(self.book.pending[0].opportunity_id)
        if self.state.reserved and not self.book.position:
            proposal = self.state.reserved.proposal
            self.state = OperatorX.cancel(self.state, proposal.opportunity_id)

    def _step(self, frame, evidence, snapshot, openings, until, spot):
        b, e = self.book, self.engine
        at = frame.at
        valid = frame.validated is True and all(
            leg.quote.available_at <= at for leg in frame.legs)
        previous = self.shadow
        if previous and previous.end.astimezone(c.IST).date() != at.astimezone(c.IST).date():
            previous = None
        self.shadow = None
        if valid and self.models:
            self.shadow = direction(self.models, spot, frame, previous)
        context = {}

        def reserve(p, signal, state):
            f = features(e.db, p)
            ev = risk_input(signal, evidence)
            if not f or f.bars[-1].close != p.entry:
                ev = None
                context["gap"] = "missing_or_mismatched_signal"
            else:
                context["key"] = cache_window(self.store, f)
            source = digest([p.source_hash, context.get("key"), repr(evidence)])
            decision, plan, why = b.decide(p, ev, source, state.intent)
            context.update(plan=plan, reason=why, window=f)
            return decision

        r = self.player = OperatorX(reserve).step(replace(frame, validated=valid), self.state)
        self.state = r.state
        p = r.proposal
        if not p:
            reason = next(iter(r.reasons), r.action)
            for leg in frame.legs:
                name = leg.quote.instrument.instrument_id
                record(self.store, digest([frame.candidate_hash, at.isoformat(), name]), at,
                       name, b.candidate, frame.source_hash, "abstain", reason, False)
            return Result(reason)

        def audit(reason, decision="abstain"):
            record(self.store, p.opportunity_id, at, p.instrument.instrument_id, b.candidate,
                   context.get("key", frame.source_hash), decision, reason, False)
            return Result(reason)

        if r.action != "propose":
            reason = r.reasons[0]
            if r.decision and not r.decision.approved:
                reason = context.get("gap", context["reason"])
            return audit(reason)
        plan = context["plan"]
        if plan.quantity != e.units:
            return audit("scenario_quantity")
        self.value = valuation(at, p.instrument, snapshot)
        if self.value["abstain"] is not False:
            return audit(self.value["reason"])
        self.neural = e.memory.estimate(context["window"], 5, "enter",
                                        cost=100, risk=float(plan.risk))
        if self.neural["abstain"] is not False:
            return audit(self.neural["reason"])
        audit("reserved", "delayed")
        return self._execute(p, r.decision, openings, until)

    def _execute(self, p, decision, openings, until):
        e = self.engine
        at = p.timestamp + MINUTE
        if at > until:
            return Result("open_not_yet_available")
        e.clock = at
        q = openings.get(at)
        if not usable(q, p.instrument, at) or q.units < decision.quantity:
            return Result("unavailable_entry")
        with localcontext() as ctx:
            ctx.prec = 50
            price = float(Decimal(str(q.price)) * Decimal("1.005"))
        entry = c.ExecutionEvent(
            c.PositionRef(p.opportunity_id, p.instrument, decision.quantity),
            c.Action.ENTRY, p.timestamp, price, schema_version=1, timestamp=at,
            available_at=at, candidate_hash=p.candidate_hash,
            source_hash=digest([decision.source_hash, q.source_hash]),
            reason_codes=(c.Reason.PAPER_FILL,))
        e.blocked = True
        status = self.book.fill(entry).status
        self.state = OperatorX.confirm(entry, self.state)
        if status != c.Status.OPEN or self.state.exit_pending:
            self.state = replace(self.state, exit_pending=True)
            return Result("exit_pending", (entry,))
        # 008 consumes WP03 candles lazily, updates marks and checks exact net.
        result = e._settle(p, decision, entry, openings, until)
        if result.net is None:
            self.state = replace(self.state, unresolved=True)
        else:
            self.state = OperatorX.confirm(result.events[-1], self.state)
        return result

    def _check(self):
        s, b = self.state, self.book
        d = s.at.astimezone(c.IST).date()
        sides = (c.Side.CE, c.Side.PE)
        c.require((s.opened.position if s.opened else None) ==
                  (b.position.state.position if b.position else None)
                  and s.reserved is None and b.pending is None
                  and (s.opened is not None or s.last_fill == b.last_exit)
                  and Fraction(s.equity) == b.closed.equity
                  and Fraction(s.daily) == b.daily[d]
                  and Fraction(s.weekly) == b.weekly[d.isocalendar()[:2]]
                  and s.entries == tuple(b.entries[d, i] for i in sides)
                  and s.losses == tuple(b.losses[d, i] for i in sides)
                  and s.switches == b.handovers[d], "book divergence")
