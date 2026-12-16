"""Offline minute-start coverage only. No execution or price substitution."""
import argparse
from collections import Counter, defaultdict
from datetime import date, datetime, time, timedelta, timezone
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path

IST = timezone(timedelta(hours=5, minutes=30))
COLUMNS = "session bar_start_epoch provisional_expiry strike side lot open high low close".split()
PIN = "c67ca41ff8015b3c6d1a93333d636159e7e9346828f8202ec76d8ba985320ec8"
LAST = 374


def index(rows):
    """Keep only evidence of presence, keyed by session and full identity."""
    days = defaultdict(dict)
    for day, epoch, expiry, strike, side, lot, o, h, low, close in rows:
        session = date.fromisoformat(day)
        start = datetime.combine(session, time(9, 15), IST)
        if type(epoch) is not int:
            raise ValueError("invalid epoch")
        minute, seconds = divmod(epoch - int(start.timestamp()), 60)
        if seconds or not 0 <= minute <= LAST:
            raise ValueError("outside regular minute grid")
        if (session.isoformat() != day or date.fromisoformat(expiry) < session
                or date.fromisoformat(expiry).isoformat() != expiry
                or side not in ("CALL", "PUT") or type(lot) is not int or lot <= 0
                or any(type(x) not in (int, float) or not isfinite(x) or x <= 0
                       for x in (strike, o, h, low, close))
                or not low <= min(o, close) <= max(o, close) <= h):
            raise ValueError("invalid identity or OHLC")
        key = (expiry, strike, side, lot)
        bars = days[day].setdefault(minute, set())
        if key in bars:
            raise ValueError("duplicate contract minute")
        bars.add(key)
    return days


def reconcile_held(grid, key, first, through):
    """Inclusive required minute offsets for an already held exposure."""
    if not 0 <= first <= through <= LAST or any(type(i) is not int for i in (first, through)):
        raise ValueError("invalid interval")
    gap = next((m for m in range(first, through + 1)
                if key not in grid.get(m, ())), None)
    return dict(status="UNRESOLVED" if gap is not None else "COVERED_TO_CUTOFF",
                first_missing=gap, blocks_entry=True, exit_price=None)


def reason(grid, minute, key):
    """Describe geometry at first absence only."""
    if not grid.get(minute):
        return "empty_minute"
    expiry, strike, side, lot = key
    band = sorted(k for e, k, s, l in grid[minute] if (e, s, l) == (expiry, side, lot))
    if not band:
        return "no_matching_series"
    if band[0] < strike < band[-1]:
        return "interior_hole"
    if len(band) == 7 and all(b-a == 50 for a, b in zip(band, band[1:])):
        return "outside_full_band"
    return "outside_irregular_band"


def clock(minute):
    return "%02d:%02d" % divmod(555 + minute, 60)


def diagnose(days):
    totals = Counter()
    sessions = {}
    episodes = Counter()
    widths = Counter()
    horizons = {n: Counter() for n in (1, 5, 15, 30)}
    for day, grid in sorted(days.items()):
        counts = Counter()
        tracks = defaultdict(list)
        empty = []
        for m in range(LAST + 1):
            keys = grid.get(m, ())
            if not keys:
                empty.append(clock(m))
            for side in ("CALL", "PUT"):
                width = sum(k[2] == side for k in keys)
                widths[width] += 1
                counts["shortfall_vs_seven"] += max(0, 7-width)
                counts["excess_vs_seven"] += max(0, width-7)
            for key in keys:
                tracks[key].append(m)
        counts["contract_sessions"] = len(tracks)
        for key, minutes in tracks.items():
            counts["rows"] += len(minutes)
            for i, m in enumerate(minutes):
                if m == LAST:
                    counts["last_minute_censored"] += 1
                    continue
                following = minutes[i+1] if i+1 < len(minutes) else None
                if following == m+1:
                    counts["next_present"] += 1
                    continue
                cause = reason(grid, m+1, key)
                counts["next_absent"] += 1
                counts[cause] += 1
                length = (following if following is not None else LAST+1) - m - 1
                outcome = "returned" if following is not None else "absent_to_cutoff"
                counts[outcome] += 1
                counts[outcome+"_minutes"] += length
                episodes[cause, outcome, length] += 1
            # Count contiguous future coverage in reverse, never bridge a hole.
            newer, run = None, 0
            for m in reversed(minutes):
                run = run + 1 if run and newer == m+1 else 1
                newer = m
                for n, hist in horizons.items():
                    hist["censored" if m+n > LAST else
                         "covered" if run > n else "gap"] += 1
        sessions[day] = dict(counts=counts, empty_starts_ist=empty)
        totals.update(counts)
    return dict(totals=totals, sessions=sessions, side_minute_widths=dict(widths),
                future_minutes=horizons, gap_lengths=[
                    dict(first_absence=c, outcome=o, minutes=n, episodes=v)
                    for (c, o, n), v in sorted(episodes.items())])


def audit(directory):
    raw = (directory / "candles.json").read_bytes()
    manifest_bytes = (directory / "manifest.json").read_bytes()
    manifest = json.loads(manifest_bytes)
    digest = sha256(raw).hexdigest()
    if digest != PIN or digest != manifest["snapshot_sha256"]:
        raise ValueError("snapshot digest mismatch")
    data = json.loads(raw)
    if data["columns"] != COLUMNS or len(data["rows"]) != manifest["rows"]:
        raise ValueError("schema or row count mismatch")
    days = index(data["rows"])
    if len(days) != manifest["sessions"]:
        raise ValueError("session count mismatch")
    return dict(snapshot_sha256=digest, manifest_sha256=sha256(manifest_bytes).hexdigest(),
                identity_status=data["identity_status"], scope=manifest["use"],
                missing_exchange_prints=None, executable_replay="BLOCKED",
                session_count=len(days), **diagnose(days))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    print(json.dumps(audit(parser.parse_args().directory), sort_keys=True, indent=2))
