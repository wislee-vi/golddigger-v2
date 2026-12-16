"""Single-writer, immutable research transitions. No execution interface."""
from dataclasses import dataclass, replace
from datetime import datetime, time
from decimal import Decimal as D
from hashlib import sha256
from math import isfinite
from re import fullmatch

from core.contracts import (IST, Action, ExecutionEvent, HandoverIntent, Instrument,
                            Opportunity, Reason, RiskDecision, Side, require)
from .directional import Leg, Signal, big_bear, big_bull
from .evidence import Horizon, MINUTE, golden_hour_window, indicators_friend, shadow
from .handover import Watch, candidate, reversal_star

BUY, SELL, FEES = D("1.005"), D(".995"), D(100)


@dataclass(frozen=True)
class Frame:
    at: datetime
    candidate_hash: str
    source_hash: str
    legs: tuple[Leg, ...]
    validated: bool = False  # calendar, provenance, frozen scenario inputs, quality
    forecasts: tuple[Horizon, ...] = ()


@dataclass(frozen=True)
class Reservation:
    proposal: Opportunity
    decision: RiskDecision
    intent: HandoverIntent | None


@dataclass(frozen=True)
class State:
    at: datetime | None = None
    candidate_hash: str | None = None
    entries: tuple[int, int] = (0, 0)
    losses: tuple[int, int] = (0, 0)
    switches: int = 0
    equity: D = D(100000)
    daily: D = D(0)
    weekly: D = D(0)
    closed: datetime | None = None
    reserved: Reservation | None = None
    opened: ExecutionEvent | None = None
    stop: float | None = None
    initial_risk: D | None = None
    exit_pending: bool = False
    unresolved: bool = False
    previous: Instrument | None = None
    transfer: Instrument | None = None
    watch: Watch | None = None
    intent: HandoverIntent | None = None
    last_fill: ExecutionEvent | None = None
    model_hash: str | None = None
    forecasts: tuple[Horizon, ...] = ()


@dataclass(frozen=True)
class Result:
    state: State
    action: str
    signals: tuple[Signal, ...] = ()
    proposal: Opportunity | None = None
    decision: RiskDecision | None = None
    reasons: tuple[str, ...] = ()


def _advance(s, at, digest):
    require(at.utcoffset() is not None and (s.at is None or at > s.at), "event order")
    require(s.candidate_hash in (None, digest), "candidate changed")
    day = at.astimezone(IST).date()
    if s.at and s.at.astimezone(IST).date() != day:
        require(not (s.opened or s.reserved or s.unresolved), "reconcile prior session")
        same_week = s.at.astimezone(IST).isocalendar()[:2] == day.isocalendar()[:2]
        s = State(equity=s.equity, weekly=s.weekly if same_week else D(0),
                  last_fill=s.last_fill, model_hash=s.model_hash)
    return replace(s, at=at, candidate_hash=digest)


def _index(side):
    return 0 if side == Side.CE else 1


def _increment(counts, side):
    result = list(counts)
    result[_index(side)] += 1
    return tuple(result)


def _valid(x):
    return type(x) in (float, int) and abs(x) <= 2**53 and isfinite(x)


def _screen(frame, leg):
    q = leg.quote
    inst = q.instrument
    today = frame.at.astimezone(IST).date()
    months = 12*(inst.expiry.year-today.year) + inst.expiry.month-today.month
    signal = (big_bull if inst.side == Side.CE else big_bear)(leg)
    checks = {
        "listing": leg.listing == inst and months in (1, 2),
        "liquidity": leg.liquid is True,
        "bracket": _valid(leg.stop) and _valid(leg.target) and 0 < leg.stop < q.close < leg.target,
        "scenario": _valid(leg.net_expectancy) and leg.net_expectancy > 0
                    and _valid(leg.tail_loss) and leg.tail_loss > 0,
    }
    reasons = signal.reasons + tuple(k for k, ok in checks.items() if not ok)
    return replace(signal, reasons=reasons, shooting=signal.shooting and not reasons,
                   exceptional_candidate=signal.exceptional_candidate and not reasons)


def _allowance(s):
    return min(D(5000), D(10000)+min(s.daily, 0), D(15000)+min(s.weekly, 0))


def _budget(s, p, qty):
    entry = D(str(p.entry))*BUY
    loss = (entry-D(str(p.stop))*SELL)*qty + FEES
    reward = (D(str(p.target))*SELL-entry)*qty - FEES
    return (entry*qty + FEES <= s.equity and loss <= _allowance(s)
            and reward >= 2*loss)


def _manage(s, signals, winner):
    held = s.opened.position
    leg = next((x.leg for x in signals if x.leg.quote.instrument == held.instrument), None)
    if not leg:
        return Result(replace(s, unresolved=True, transfer=None), "unresolved", signals)
    if s.exit_pending:
        return Result(s, "exit_pending", signals)
    price = D(str(leg.quote.close))
    entry = D(str(s.opened.price))
    net = (price*SELL-entry)*held.quantity - FEES
    bear = held.instrument.side == Side.PE
    elapsed = s.at - s.opened.timestamp
    why = []
    if price <= D(str(s.stop)):
        why.append("stop")
    if s.at.astimezone(IST).time() >= time(15, 30):
        why.append("session_end")
    if bear and (net >= 2*s.initial_risk or (elapsed >= 30*MINUTE and net > 0)):
        why.append("bear_book")
    if bear and elapsed >= 10*MINUTE and net > 0 and indicators_friend(
            s.at, leg.readings)["trend3"] == 1:
        why.append("bear_weakening")
    transfer = None
    if (winner and winner.side != held.instrument.side and reversal_star(winner)
            and s.previous == winner.leg.quote.instrument):
        why.append("reversal")
        if s.switches < 6:
            transfer = winner.leg.quote.instrument
    if why:
        return Result(replace(s, exit_pending=True, transfer=transfer), "exit", signals,
                      reasons=tuple(why))
    if net >= s.initial_risk:
        # Advice only. Little Rat owns any actual prospective stop update.
        return Result(s, "tighten", signals, reasons=("trail" if net >= D("1.5")*s.initial_risk
                                                      else "net_breakeven",))
    return Result(s, "hold", signals)


class OperatorX:
    def __init__(self, risk=None):
        self.risk = risk

    def step(self, frame, state):
        at = frame.at
        require(all(type(h) is str and fullmatch("[a-f0-9]{64}", h)
                    for h in (frame.candidate_hash, frame.source_hash)), "frame digest")
        require(at.second == at.microsecond == 0, "minute close required")
        s = _advance(state, at, frame.candidate_hash)
        require(len({l.quote.instrument.side for l in frame.legs}) == len(frame.legs),
                "one exact leg per side")
        s = replace(s, forecasts=())
        if s.unresolved:
            return Result(s, "unresolved")
        if s.reserved:
            # A timeout cannot prove absence of a fill. Keep the slot blocked.
            return Result(replace(s, intent=None, watch=None), "await_reconciliation")
        valid = frame.validated is True and all(
            l.quote.candidate_hash == frame.candidate_hash and
            l.quote.timestamp == l.quote.observed_at == at for l in frame.legs)
        if not valid:
            return Result(replace(s, unresolved=bool(s.opened), previous=None,
                                  watch=None, intent=None, transfer=None),
                          "unresolved" if s.opened else "wait", reasons=("data_quality",))
        forecasts = shadow(at, frame.forecasts)
        models = {f.model_hash for f in forecasts}
        if len(models) == 1:
            model = next(iter(models))
            if s.model_hash in (None, model) and fullmatch("[a-f0-9]{64}", model):
                s = replace(s, forecasts=forecasts, model_hash=model)
        legs = sorted(frame.legs, key=lambda l: l.quote.instrument.side.value)
        signals = tuple(_screen(frame, l) for l in legs)
        eligible = [x for x in signals if not x.reasons]
        winner = eligible[0] if len(eligible) == 1 else None
        if state.at != at-MINUTE:
            s = replace(s, previous=None)
        current = winner.leg.quote.instrument if reversal_star(winner) else None
        if s.exit_pending and s.transfer and current != s.transfer:
            s = replace(s, transfer=None)
        if s.opened:
            result = _manage(s, signals, winner)
            return replace(result, state=replace(result.state, previous=current))

        meta = dict(timestamp=at, available_at=at, schema_version=1,
                    candidate_hash=frame.candidate_hash, source_hash=frame.source_hash)
        watch, intent = candidate(s.watch, winner, at, meta)
        s = replace(s, watch=watch, intent=intent, previous=None)
        if not winner:
            return Result(s, "wait", signals, reasons=("conflict" if eligible else "no_setup",))
        leg = winner.leg
        inst = leg.quote.instrument
        key = f"{frame.candidate_hash}|{leg.quote.timestamp.isoformat()}|{inst.instrument_id}"
        p = Opportunity(opportunity_id=sha256(key.encode()).hexdigest(), instrument=inst,
                        entry=leg.quote.close, stop=leg.stop, target=leg.target,
                        reason_codes=(Reason.PROPOSED,), **meta)
        i = _index(inst.side)
        veto = []
        if (golden_hour_window(at+MINUTE) == "closed"
                or (intent and at+MINUTE >= intent.expires_at)):
            veto.append("no_fill_window")
        if s.closed and at < s.closed + (15 if intent else 30)*MINUTE:
            veto.append("cooldown")
        if s.entries[i] >= 6 or s.losses[i] >= 2 or (intent and s.switches >= 6):
            veto.append("cap")
        if leg.tail_loss > _allowance(s) or s.equity <= 0:
            veto.append("budget")
        if veto or self.risk is None:
            return Result(s, "wait", signals, p, reasons=tuple(veto or ["risk_missing"]))
        decision = self.risk(p, winner, replace(s, forecasts=(), model_hash=None))
        require(type(decision) is RiskDecision and decision.timestamp == at, "risk as-of")
        decision.check_opportunity(p)
        if not decision.approved:
            return Result(s, "wait", signals, p, decision,
                          tuple(r.value for r in decision.reason_codes))
        if not _budget(s, p, decision.quantity):
            return Result(s, "wait", signals, p, decision, ("risk_inconsistent",))
        return Result(replace(s, reserved=Reservation(p, decision, intent)),
                      "propose", signals, p, decision, ("shooting_star",) if winner.shooting else ())

    @staticmethod
    def cancel(state, opportunity_id):
        require(state.reserved and state.reserved.proposal.opportunity_id == opportunity_id,
                "unknown cancellation")
        return replace(state, reserved=None, watch=None, intent=None)

    @staticmethod
    def confirm(event, state):
        require(type(event) is ExecutionEvent, "paper fill required")
        if event == state.last_fill:
            return state
        s = _advance(state, event.timestamp, event.candidate_hash)
        pos = event.position
        side = pos.instrument.side
        require(state.at is not None and not s.unresolved and event.available_at >= state.at,
                "reconcile first")
        if event.action == Action.ENTRY:
            r = s.reserved
            require(r and not s.opened and pos.position_id == r.proposal.opportunity_id
                    and pos.instrument == r.proposal.instrument and pos.quantity == r.decision.quantity
                    and event.decision_at == r.decision.timestamp, "unmatched entry")
            require(event.timestamp == event.available_at == event.decision_at + MINUTE
                    and golden_hour_window(event.timestamp) in ("golden", "caution")
                    and (not r.intent or event.timestamp < r.intent.expires_at), "late entry")
            cost = D(str(event.price))*pos.quantity
            risk = cost - D(str(r.proposal.stop))*SELL*pos.quantity + FEES
            reward = D(str(r.proposal.target))*SELL*pos.quantity - cost - FEES
            breach = (reward < 2*risk or risk > _allowance(s) or cost+FEES > s.equity
                      or not r.proposal.stop < event.price < r.proposal.target)
            return replace(s, reserved=None, opened=event, last_fill=event,
                           stop=r.proposal.stop, initial_risk=risk, exit_pending=breach,
                           entries=_increment(s.entries, side), switches=s.switches+int(bool(r.intent)),
                           watch=None, intent=None)
        require(s.opened and event.decision_at >= s.opened.decision_at
                and event.available_at > s.opened.available_at, "unmatched exit")
        event.check_position(s.opened.position)
        net = (D(str(event.price))-D(str(s.opened.price)))*pos.quantity - FEES
        watch = Watch(pos, s.transfer, event.timestamp) if s.transfer else None
        return replace(s, opened=None, last_fill=event, initial_risk=None, stop=None,
                       closed=event.timestamp, exit_pending=False, previous=None,
                       transfer=None, watch=watch, equity=s.equity+net, daily=s.daily+net,
                       weekly=s.weekly+net, losses=_increment(s.losses, side) if net < 0 else s.losses)
