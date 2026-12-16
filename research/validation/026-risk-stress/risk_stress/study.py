"""Deterministic WP04 loss scenarios. All execution prices are already slipped."""
from dataclasses import replace
from datetime import date, datetime, timedelta

from core import contracts as c
from risk import Costs, Evidence, LittleRat

C, S = "c" * 64, "d" * 64
T = datetime(2026, 3, 5, 9, 30, tzinfo=c.IST)
M = timedelta(minutes=1)
DAY = timedelta(days=1)
CE = c.Instrument(date(2026, 4, 28), 25000, c.Side.CE, 50)
PE = replace(CE, side=c.Side.PE)
PROFILES = ("baseline", "conservative", "balanced", "aggressive")


def book(profile="baseline", slip=.005):
    return LittleRat(profile, C, Costs(slip, 100))


def meta(at, reason):
    return dict(schema_version=1, timestamp=at, available_at=at,
                candidate_hash=C, source_hash=S, reason_codes=(reason,))


def decide(b, at=T, leg=CE, *, intent=None, fresh=True, strategy="trend", **prices):
    o = c.Opportunity(**meta(at, c.Reason.PROPOSED), opportunity_id=at.strftime("%Y%m%d%H%M%S"),
                      instrument=leg, **({"entry": 100, "stop": 90, "target": 150} | prices))
    evidence = Evidence(leg, fresh, True, "golden", "trend", 95, False, strategy)
    return b.decide(o, evidence, S, intent)


def enter(b, at=T, leg=CE, price=100.5):
    d, plan, why = decide(b, at, leg)
    if not d.approved:
        raise AssertionError(why)
    event = c.ExecutionEvent(**meta(at + M, c.Reason.PAPER_FILL),
                             position=c.PositionRef(d.opportunity_id, leg, d.quantity),
                             action=c.Action.ENTRY, decision_at=at, price=price)
    b.fill(event)
    return event, plan


def trade(b, at=T, leg=CE, price=100.6):
    event, plan = enter(b, at, leg)
    exit_event = replace(event, timestamp=at+2*M, available_at=at+2*M,
                         action=c.Action.EXIT, price=price)
    _, net, multiple = b.fill(exit_event)
    return plan, net, multiple


def gaps():
    for profile in PROFILES:
        for price in (89.55, 75, 50):
            b = book(profile)
            p, net, multiple = trade(b, price=price)
            yield dict(profile=profile, exit=price, units=p.quantity, planned=p.risk,
                       allowance=p.allowance, loss=-net, net_R=multiple,
                       over_plan=max(0, -net-p.risk),
                       over_allowance=max(0, -net-p.allowance),
                       over_day=max(0, -net-b.profile["daily_loss_budget"]),
                       over_week=max(0, -net-b.profile["weekly_loss_budget"]),
                       closed_dd=b.closed.drawdown, marked_dd=b.marked.drawdown)


if __name__ == "__main__":
    import json
    for row in gaps():
        print(json.dumps(row, default=float, sort_keys=True))
