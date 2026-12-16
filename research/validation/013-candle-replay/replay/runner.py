"""Deterministic diagnostic signals and assumed long-option brackets."""
import argparse
from datetime import time, timedelta
from decimal import Decimal as D
import json

from core.contracts import require
from .adapter import load

MINUTE = timedelta(minutes=1)
COSTS = ((25, 100), (50, 100), (100, 100), (250, 100), (50, 200))


def price(row, key):
    return D(str(row[key]))


def signals(archive, name):
    window = []
    for t in archive.minutes:
        bar = archive.closed(name, t)
        if not bar:
            window.clear()
            continue
        window.append(price(bar, "close"))
        window = window[-6:]
        if len(window) == 6 and window[-1] > max(window[:-1]):
            yield t


def underlying(archive, times):
    changes = []
    for t in times:
        future = archive.closed("NIFTY", t + MINUTE)
        if future:
            changes.append(price(future, "close") - price(archive.closed("NIFTY", t), "close"))
    return dict(metric="next_close_change_index_points", labelled=len(changes),
                unavailable=len(times)-len(changes), positive=sum(x > 0 for x in changes),
                mean_points=sum(changes)/len(changes) if changes else None)


def exit_reference(row, stop, target):
    opening = price(row, "open")
    if opening <= stop:
        return opening, "gap_stop"
    if opening >= target:
        return target, "gap_target_capped"
    hit = price(row, "high") >= target
    if price(row, "low") <= stop:
        return stop, "both_stop_first" if hit else "stop"
    if hit:
        return target, "target"
    return None, None


def account(buy, sell, units, bps, fee):
    slip = D(bps) / 10000
    entry, exit_ = buy * (1 + slip), sell * (1 - slip)
    gross = (exit_ - entry) * units
    return dict(entry=entry, exit=exit_, gross=gross, fees=fee, net=gross-fee)


def reconcile(trades, name, lot, bps, fee):
    seen, previous, total = set(), None, D(0)
    for trade in trades:
        key = trade["trade_id"]
        require(key not in seen and trade["instrument_id"] == name, "trade identity")
        seen.add(key)
        start, end = trade["entry_open"], trade["confirmed_at"]
        require(start == trade["signal_at"] + MINUTE and start < end
                and (previous is None or previous <= trade["signal_at"]), "sequence")
        previous = end
        require(type(trade["units"]) is int and trade["units"] == lot
                and type(trade["exit_units"]) is int and trade["exit_units"] == lot, "quantity")
        require(key == f"{name}/{trade['signal_at'].isoformat()}", "trade key")
        buy = trade["buy_reference"] * (10000+bps) / 10000
        sell = trade["sell_reference"] * (10000-bps) / 10000
        gross = sell * trade["exit_units"] - buy * trade["units"]
        total += gross-fee
        require(trade["entry"] == buy and trade["exit"] == sell
                and trade["fees"] == fee and trade["gross"] == gross
                and trade["net"] == gross-fee and trade["cumulative_net"] == total,
                "cash mismatch")
    return total


def scenario(archive, name, times, bps, fee):
    lot = archive.listings[name].lot_size
    trades, skipped = [], []
    total, held, pending = D(0), None, None
    for t in archive.minutes:
        row = archive.closed(name, t)
        if pending and t == pending + MINUTE and not row:
            skipped.append([pending, "gap_before_entry"])
            pending = None
        if pending and t == pending + 2*MINUTE:
            if not row:
                skipped.append([pending, "entry_interval_unavailable"])
            else:
                buy = price(row, "open")
                held = dict(trade_id=f"{name}/{pending.isoformat()}", instrument_id=name,
                            signal_at=pending, entry_open=t-MINUTE, units=lot,
                            buy_reference=buy, stop=buy*D(".90"), target=buy*D("1.20"))
            pending = None
        if held:
            if not row:
                held.update(reason="missing_or_late_held_bar", blocked_at=t)
                break
            sell, reason = exit_reference(row, held["stop"], held["target"])
            if sell is not None:
                cash = account(held["buy_reference"], sell, lot, bps, fee)
                total += cash["net"]
                trades.append(dict(held, confirmed_at=t, exit_units=lot, sell_reference=sell,
                                   reason=reason, cumulative_net=total, **cash))
                held = None
        if t in times and not held and not pending:
            if time(9, 30) <= t.time() and (t+MINUTE).time() < time(14, 45):
                # First strictly later open, confirmed one minute after that.
                if t + 2*MINUTE <= archive.minutes[-1]:
                    pending = t
                else:
                    skipped.append([t, "no_execution_interval"])
    if held and "reason" not in held:
        held.update(reason="session_end_unresolved")
    checked = reconcile(trades, name, lot, bps, fee)
    require(checked == total, "session cash mismatch")
    return dict(bps_per_side=bps, round_trip_inr=fee, trades=trades, skipped=skipped,
                unresolved=held, reconciled_closed_net=checked,
                session_net=checked if not held and archive.audit["complete"] else None)


def run(archive, name="NIFTY"):
    require(name in archive.listings and name != "VIX", "select NIFTY or exact monthly ID")
    times = tuple(signals(archive, name))
    report = dict(status="RESEARCH_ONLY_NOT_CERTIFIED", promotion=False, audit=archive.audit,
                  instrument_id=name, signals=times, rule="six_close_breakout_v1",
                  executable_replay=dict(status="BLOCKED", reason="no_independent_fill_evidence"))
    if name == "NIFTY":
        report["underlying_only"] = underlying(archive, times)
    else:
        report["estimated_only"] = dict(model="assumed_open_one_lot_stop10_target20",
            liquidity="unknown", scenarios=[scenario(archive, name, set(times), *c) for c in COSTS])
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", help="local sanitized WP02 session directory")
    parser.add_argument("--instrument", default="NIFTY")
    args = parser.parse_args()
    try:
        result = run(load(args.archive), args.instrument)
    except (OSError, ValueError, KeyError, TypeError, OverflowError, RecursionError):
        parser.error("blocked: check sanitized files, pins, attestations, WP02 schema and identity")
    print(json.dumps(result, default=lambda x: str(x) if isinstance(x, D) else x.isoformat(),
                     sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
