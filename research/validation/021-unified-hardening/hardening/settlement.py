"""Synthetic continuation after a single 017 reservation."""
from dataclasses import replace
from decimal import Decimal, localcontext
from fractions import Fraction

from core import contracts as c
from execution import Candle, replay
from integration.runner import Result, closed_bar, digest, usable
from neural.evidence import MINUTE
from players import OperatorX
from integration.runner import Coordinator as Bracket, features
from learning import record
from players import State
from unified.adapters import cache_window, direction, risk_input, valuation
from .journal import Journal


class _Openings:
    """Pin each requested observation once, without scanning the inventory."""
    def __init__(self, source):
        self.source = source
        self.used = {}

    def get(self, at):
        if at not in self.used:
            self.used[at] = self.source.get(at)
        return self.used[at]


def settle(engine, p, decision, entry, openings, until):
    """Consume an already booked entry. Caller alone releases the block after reconciliation."""
    b = engine.book
    c.require(engine.blocked and b.position and not b.pending
              and decision.instrument == p.instrument and decision.opportunity_id == p.opportunity_id
              and entry.decision_at == p.timestamp and entry.available_at == entry.timestamp
              and decision.approved and decision.timestamp == p.timestamp
              and entry.action is c.Action.ENTRY and entry.timestamp == engine.clock == b.last
              and entry.timestamp == p.timestamp + MINUTE <= until
              and entry.candidate_hash == b.candidate == p.candidate_hash == decision.candidate_hash
              and entry.position == b.position.state.position ==
              c.PositionRef(p.opportunity_id, p.instrument, decision.quantity)
              and b.position.state.status is c.Status.OPEN
              and b.position.state.entry == entry.price and b.position.state.stop == p.stop
              and b.position.state.source_hash == entry.source_hash, "unmatched holding")
    opening_sources = {}

    def candles():
        at = entry.timestamp
        while at + MINUTE <= until:
            end = at + MINUTE
            engine.clock = end
            q = openings.get(at)
            item = closed_bar(engine.db, p.instrument, end, end)
            if item is None or not usable(q, p.instrument, at):
                return
            row, source = item
            volume = row.get("volume")
            if (row["open"] != q.price or type(volume) is not int
                    or volume < q.units):
                return
            opening_sources[at] = q.source_hash
            yield Candle(p.instrument, at, q.price, row["high"], row["low"],
                         row["close"], q.units, volume, digest([q.source_hash, source]))
            # WP03 requests another slot only after this bracket survived.
            b.observe(entry.position, end, source, row["close"], True)
            at = end

    result = replay(p, decision, candles(), slip_bps=50, round_trip_fee=100)
    if result.events:
        first = result.events[0]
        c.require((first.position, first.timestamp, first.price, first.action) ==
                  (entry.position, entry.timestamp, entry.price, entry.action), "entry mismatch")
    if result.net is None:
        # LittleRat requires strictly increasing observation times. Never
        # backdate a missing close or invent a mark past the study cutoff.
        if engine.clock > b.last:
            b.observe(entry.position, engine.clock, digest(["missing", engine.clock.isoformat()]),
                      None, None)
        return Result("unresolved", (entry,))
    exit_event = result.events[1]
    if exit_event.timestamp in opening_sources:
        # WP03 hashes the entire consumed candle even for a gap exit.
        # Only the independent opening trade is known at that instant.
        exit_event = replace(exit_event, source_hash=digest([
            entry.source_hash, opening_sources[exit_event.timestamp]]))
    c.require(exit_event.action is c.Action.EXIT and exit_event.position == entry.position
              and b.position.net(exit_event.price) == Fraction(result.net), "exit mismatch")
    _, net, _ = b.fill(exit_event)
    return Result(result.reason, (entry, exit_event), net)


class Coordinator:
    """Use a fresh Store and frozen inputs. Supply history in run argument order."""
    def __init__(self, db, candidate, memory, units, store, *, path, study,
                 history=(), models=()):
        self.engine = Bracket(db, candidate, memory, units)
        self.book = self.engine.book
        self.store, self.models = store, models
        self.state = State()
        self.shadow = self.player = self.value = self.neural = None
        self.journal = []
        self.log = Journal(path, study, candidate, units)
        self.tail = self.log.identity
        self.completed = {}
        try:
            for row, args in zip(self.log.history(), history, strict=True):
                self._apply(*args, expected=row)
                c.require(self.tail == row[-1], "recovery sequence mismatch")
        except BaseException:
            self.log.close()
            raise

    def run(self, frame, evidence, snapshot, openings, until, *, spot=None):
        return self._apply(frame, evidence, snapshot, openings, until, spot)

    def _apply(self, frame, evidence, snapshot, openings, until, spot=None, *, expected=None):
        stamp = frame.at.astimezone(c.IST).isoformat()
        # Frame.source_hash attests the frozen inventory. Never enumerate future openings.
        request = digest([repr(frame), repr(evidence), repr(snapshot), until.isoformat(), repr(spot)])
        if stamp in self.completed:
            original, used, result = self.completed[stamp]
            c.require(original == request and expected is None
                      and all(openings.get(at) == q for at, q in used.items()), "conflicting retry")
            return result
        e, b = self.engine, self.book
        if e.blocked:
            return Result("blocked")
        self.sequence = len(self.completed)+1
        self.recovering = expected is not None
        try:
            if expected:
                c.require(expected[:2] == (stamp, request), "recovery input mismatch")
            else:
                self.log.begin(self.sequence, self.tail, stamp, request)
            openings = _Openings(openings)
            result = self._process(frame, evidence, snapshot, openings, until, spot=spot)
            c.require(result.reason != "blocked", "unexpected block")
            events = [event.to_dict() for event in result.events]
            outcome = c.canonical(dict(reason=result.reason, events=events, net=str(result.net),
                clock=e.clock.isoformat(), blocked=e.blocked,
                openings=digest(repr(openings.used)),
                state=digest(repr((self.state, b.closed, b.marked, b.position, b.mark_valid,
                                   b.last, b.streak, sorted(b.seen), self.shadow)))))
            if expected:
                entry = c.canonical(events[0]) if events else None
                c.require(expected[2:4] == (entry, outcome), "recovery outcome mismatch")
                self.tail = expected[-1]
            else:
                self.tail = self.log.finish(self.sequence, outcome)
            self.completed[stamp] = request, openings.used, result
            return result
        except BaseException:
            e.blocked = True
            raise

    # Pinned 017 decision path. Settlement begins only after the delayed audit.
    def _process(self, frame, evidence, snapshot, openings, until, *, spot=None):
        e, b = self.engine, self.book
        if e.blocked or b.position or b.pending or not b.mark_valid or self.state.opened:
            return Result("blocked")
        c.require(frame.candidate_hash == b.candidate and until >= frame.at
                  and (e.clock is None or frame.at > e.clock), "invalid stream")
        e.clock = frame.at
        self.value = self.neural = self.player = None
        try:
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

    def _check(self):
        s, b = self.state, self.book
        d = (s.at or self.engine.clock).astimezone(c.IST).date()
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
        if s.opened:
            h = b.position
            c.require(s.last_fill == s.opened and s.opened.price == h.state.entry
                      and s.stop == h.state.stop and self.engine.blocked
                      and (s.exit_pending or Fraction(s.initial_risk) == h.initial_risk),
                      "holding divergence")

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
        if not self.recovering:
            self.log.checkpoint(self.sequence, entry)
        status = self.book.fill(entry).status
        self.state = OperatorX.confirm(entry, self.state)
        self._check()
        if status != c.Status.OPEN or self.state.exit_pending:
            self.state = replace(self.state, exit_pending=True)
            return Result("exit_pending", (entry,))
        result = settle(e, p, decision, entry, openings, until)
        if result.net is None:
            self.state = replace(self.state, unresolved=True)
        else:
            self.state = OperatorX.confirm(result.events[-1], self.state)
            self._check()
            e.blocked = False
        return result
