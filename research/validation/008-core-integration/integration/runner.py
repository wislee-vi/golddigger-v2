"""Single-writer, synthetic-only bracket study. No live execution interface."""
from dataclasses import dataclass, replace
from datetime import datetime
from decimal import Decimal, localcontext
from fractions import Fraction
from hashlib import sha256

from core import contracts as c
from data import quote_at
from execution import Candle, replay
from neural.evidence import Bar, Features, MINUTE
from neural.model import Memory
from risk import Costs, LittleRat


def digest(value):
    return sha256(c.canonical(value).encode()).hexdigest()


@dataclass(frozen=True)
class Opening:
    """Independent synthetic trade and capacity, both known at the open."""
    instrument: c.Instrument
    at: datetime
    available_at: datetime
    price: float
    units: int
    source_hash: str


@dataclass(frozen=True)
class Result:
    reason: str
    events: tuple = ()
    net: Fraction | None = None


def closed_bar(db, instrument, end, cutoff):
    day = end.astimezone(c.IST).date().isoformat()
    row = quote_at(db, day, "synthetic", instrument.instrument_id,
                   end.isoformat(), cutoff.isoformat())
    if row is None:
        return None
    c.require(c.Instrument.from_dict(row["instrument"]) == instrument, "contract mismatch")
    # Exclude WP02's whole-partition digest from the intraday record.
    row.pop("source_hash")
    return row, digest(row)


def features(db, proposal):
    t = proposal.timestamp
    end = t.replace(second=0, microsecond=0)
    bars = []
    for offset in reversed(range(6)):
        at = end - offset * MINUTE
        item = closed_bar(db, proposal.instrument, at, t)
        if item is None:
            return None
        row, source = item
        bars.append(Bar(row["instrument_id"], at, datetime.fromisoformat(row["available_at"]),
                        row["close"], source))
    return Features(tuple(bars), t, proposal.candidate_hash)


def usable(q, instrument, at):
    return (type(q) is Opening and q.instrument == instrument and q.at == q.available_at == at
            and type(q.units) is int and q.units > 0
            and type(q.price) in (int, float) and 0 < q.price <= 2**53
            and type(q.source_hash) is str and len(q.source_hash) == 64
            and all(x in "0123456789abcdef" for x in q.source_hash))


class Coordinator:
    """One fresh synthetic stream. Memory values include slip and exclude fees."""

    def __init__(self, db, candidate, memory, units, profile="baseline"):
        c.require(type(memory) is Memory and type(units) is int and units > 0, "fixed scenario")
        self.db, self.memory, self.units = db, memory, units
        self.book = LittleRat(profile, candidate, Costs(.005, 100))
        self.blocked = False
        self.clock = None

    def run(self, p, evidence, openings, until):
        b = self.book
        if self.blocked or b.position or b.pending or not b.mark_valid:
            return Result("blocked")
        c.require(type(p) is c.Opportunity and p.candidate_hash == b.candidate
                  and (self.clock is None or p.timestamp >= self.clock)
                  and until >= p.timestamp, "invalid stream")
        self.clock = p.timestamp
        f = features(self.db, p)
        if f is None or f.bars[-1].close != p.entry:
            return Result("missing_or_mismatched_signal")
        source = digest([p.source_hash, [x.source_hash for x in f.bars], repr(evidence)])
        decision, plan, why = b.decide(p, evidence, source)
        if not decision.approved:
            return Result(why)
        try:
            if plan.quantity != self.units:
                return Result("scenario_quantity")
            estimate = self.memory.estimate(f, 5, "enter", cost=100, risk=float(plan.risk))
            if estimate["abstain"] is not False:
                return Result(estimate["reason"])
            at = f.end + MINUTE
            if at > until:
                return Result("open_not_yet_available")
            self.clock = at
            local = at.astimezone(c.IST)
            q = openings.get(at)
            if (local.hour * 100 + local.minute >= 1530 or not usable(q, p.instrument, at)
                    or q.units < plan.quantity):
                return Result("unavailable_entry")
            # WP03 needs a completed Candle. Book the independently evidenced
            # open first so a delayed/missing first close cannot erase exposure.
            with localcontext() as ctx:
                ctx.prec = 50
                price = float(Decimal(str(q.price)) * Decimal("1.005"))
            entry = c.ExecutionEvent(
                c.PositionRef(p.opportunity_id, p.instrument, plan.quantity),
                c.Action.ENTRY, p.timestamp, price, schema_version=1, timestamp=at,
                available_at=at, candidate_hash=b.candidate,
                source_hash=digest([source, q.source_hash]), reason_codes=(c.Reason.PAPER_FILL,))
            self.blocked = True
            state = b.fill(entry)
            if state.status is not c.Status.OPEN:
                return Result("exit_pending", (entry,))
            return self._settle(p, decision, entry, openings, until)
        finally:
            if b.pending:
                b.cancel(p.opportunity_id)

    def _settle(self, p, decision, entry, openings, until):
        b = self.book

        opening_sources = {}

        def candles():
            at = entry.timestamp
            while at + MINUTE <= until:
                end = at + MINUTE
                self.clock = end
                q = openings.get(at)
                item = closed_bar(self.db, p.instrument, end, end)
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
            if self.clock > b.last:
                b.observe(entry.position, self.clock, digest(["missing", self.clock.isoformat()]),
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
        self.blocked = False
        return Result(result.reason, (entry, exit_event), net)
