"""WP03 isolated long-option candle replay. All fills are model estimates."""
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal, Context, localcontext
from math import isfinite
from hashlib import sha256
from core.contracts import canonical

from core.contracts import (Action, ExecutionEvent, Instrument, Opportunity,
                            PositionRef, PositionState, Reason, RiskDecision,
                            Status, IST, require)

MINUTE = timedelta(minutes=1)


def positive(x):
    return type(x) in (float, int) and 0 < x <= 2**53 and isfinite(x)


@dataclass(frozen=True)
class Candle:
    instrument: Instrument
    at: datetime  # open
    open: float
    high: float
    low: float
    close: float
    open_units: int  # independently supplied capacity known at open
    volume: int  # completed candle units
    source_hash: str
    next_stop: float | None = None
    exit_after_close: bool = False

    def __post_init__(self):
        require(type(self.instrument) is Instrument and type(self.at) is datetime
                and self.at.utcoffset() is not None, "invalid identity or clock")
        require(all(map(positive, (self.open, self.high, self.low, self.close)))
                and self.low <= min(self.open, self.close)
                and max(self.open, self.close) <= self.high, "invalid OHLC")
        require(type(self.volume) is int and type(self.open_units) is int
                and self.volume >= self.open_units >= 0, "invalid volume")
        require(type(self.source_hash) is str and len(self.source_hash) == 64
                and all(c in "0123456789abcdef" for c in self.source_hash), "invalid source")
        require(self.next_stop is None or positive(self.next_stop), "invalid stop")
        require(type(self.exit_after_close) is bool, "invalid exit instruction")


@dataclass(frozen=True)
class Replay:
    reason: str
    events: tuple[ExecutionEvent, ...] = ()
    states: tuple[PositionState, ...] = ()
    fees: Decimal = Decimal(0)
    gross: Decimal | None = None
    ambiguous: bool = False

    @property
    def net(self):
        if self.gross is not None:
            with localcontext(Context(prec=50)):
                return self.gross - self.fees

    @property
    def valid(self):
        return not self.states or self.states[-1].status is Status.CLOSED

    @property
    def blocks_entry(self):
        return not self.valid


def replay(proposal: Opportunity, risk: RiskDecision, candles, *,
           slip_bps=50, round_trip_fee=100, target_first_stress=False):
    """Replay one approved opportunity from the first strictly later minute open."""
    require(type(proposal) is Opportunity and type(risk) is RiskDecision, "WP01 inputs required")
    risk.check_opportunity(proposal)
    require(type(slip_bps) is int and 0 <= slip_bps < 10000
            and (positive(round_trip_fee) or
                 (type(round_trip_fee) is int and round_trip_fee == 0))
            and type(target_first_stress) is bool, "invalid scenario")
    if not risk.approved:
        return Replay("veto")
    with localcontext(Context(prec=50)):
        return _run(proposal, risk, candles, Decimal(slip_bps) / 10000,
                    Decimal(str(round_trip_fee)) / 2, target_first_stress)


def _run(p, risk, candles, slip, fee, optimistic):
    position = PositionRef(p.opportunity_id, p.instrument, risk.quantity)
    common = dict(schema_version=1, candidate_hash=risk.candidate_hash,
                  source_hash=risk.source_hash, position=position)
    sources = [["proposal", p.source_hash], ["risk", risk.source_hash]]

    def provenance():
        common["source_hash"] = sha256(canonical(sorted(sources)).encode()).hexdigest()

    provenance()
    decision = risk.timestamp
    expected = decision.replace(second=0, microsecond=0) + MINUTE
    session = decision.astimezone(IST).date()
    stop = p.stop
    pending = None
    events, states = [], []

    def fill(action, reference, when):
        factor = 1 + slip if action is Action.ENTRY else 1 - slip
        price = float(Decimal(str(reference)) * factor)
        events.append(ExecutionEvent(**common, timestamp=when, available_at=when,
                      decision_at=decision, action=action, price=price,
                      reason_codes=(Reason.PAPER_FILL,)))

    def state(status, when, reason=None):
        states.append(PositionState(**common, timestamp=when, available_at=when,
                      status=status, entry=events[0].price, stop=stop,
                      reason_codes=(reason or Reason(status.value),)))

    def missing(label, reason=Reason.MISSING_QUOTE):
        if not events:
            return Replay("abstain_" + label)
        state(Status.UNRESOLVED, expected, reason)
        return Replay("unresolved_" + label, tuple(events), tuple(states), fee)

    stream = iter(candles)
    while True:
        local = expected.astimezone(IST)
        if local.date() != session or not 915 <= local.hour * 100 + local.minute < 1530:
            return missing("outside_session")
        bar = next(stream, None)
        if bar is None:
            return missing("missing_quote")
        require(type(bar) is Candle, "Candle required")
        sources.append([f"bars/{len(sources)-2:06}", bar.source_hash])
        provenance()
        if bar.instrument != p.instrument:
            return missing("wrong_contract")
        if bar.at < expected:
            return missing("stale_quote", Reason.STALE_QUOTE)
        if bar.at != expected:
            return missing("missing_quote")
        if not events and bar.open_units < risk.quantity:
            return missing("insufficient_volume")

        if not bar.volume:
            expected += MINUTE
            return missing("no_trades")
        entering = not events
        if entering:
            fill(Action.ENTRY, bar.open, expected)
            state(Status.OPEN, expected)

        end = expected + MINUTE
        ambiguous = False
        if pending:
            label, reference, when = pending, bar.open, expected
        elif bar.open <= stop:
            label, reference, when = "gap_stop", bar.open, expected
        elif bar.open >= p.target:
            label, reference, when = "target", p.target, expected
        elif bar.low <= stop or bar.high >= p.target:
            ambiguous = bar.low <= stop and bar.high >= p.target
            if bar.low <= stop and not (ambiguous and optimistic):
                label, reference = "stop", stop
            else:
                label, reference = "target", p.target
            when = end
        else:
            if bar.next_stop is not None:
                require(bar.next_stop >= stop, "stop widening")
                stop = bar.next_stop
            if bar.close <= stop:
                pending = "breached_update"
            elif bar.exit_after_close:
                pending = "requested_exit"
            if pending or bar.next_stop is not None:
                state(Status.EXIT_PENDING if pending else Status.OPEN, end)
            expected = end
            continue

        capacity = bar.open_units if when == expected else bar.volume
        if capacity < (2 if entering else 1) * risk.quantity:
            expected = when
            return missing("insufficient_exit_volume")
        fill(Action.EXIT, reference, when)
        state(Status.CLOSED, when)
        gross = (Decimal(str(events[1].price)) - Decimal(str(events[0].price))) * risk.quantity
        return Replay(label, tuple(events), tuple(states), 2 * fee, gross, ambiguous)
