"""Reversal Star never owns an entry. Watch, then independently requalify."""
from dataclasses import dataclass
from datetime import datetime

from core.contracts import HandoverIntent, Instrument, PositionRef, Reason, Side
from .evidence import MINUTE, indicators_friend


@dataclass(frozen=True)
class Watch:
    origin: PositionRef
    target: Instrument
    closed: datetime


def reversal_star(signal):
    if not signal or signal.reasons:
        return False
    leg = signal.leg
    v = indicators_friend(leg.quote.timestamp, leg.readings)
    sign = 1 if signal.side == Side.CE else -1
    return (v["trend3"] == sign and v["proxy_transition"] == sign
            and v["premium"] == sign and v["regime"] == sign)


def candidate(watch, signal, at, metadata):
    """Single fixed half-open window. Never renew its deadline on retries."""
    if not watch or not reversal_star(signal) or signal.leg.quote.instrument != watch.target:
        return None, None
    start = watch.closed + 15*MINUTE
    end = start + 5*MINUTE
    if at >= end:
        return None, None
    if at < start:
        return watch, None
    return watch, HandoverIntent(position=watch.origin, target=watch.target,
                                 expires_at=end, reason_codes=(Reason.HANDOVER,), **metadata)
