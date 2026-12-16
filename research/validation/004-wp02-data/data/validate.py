"""Closed one-minute bars. The dated calendar and expected universe are external inputs."""
from datetime import date, datetime, timedelta
import re

from core.contracts import IST, STAMP, canonical, parse, require
from .contract_map import contract_map, resolve

META = {"session_date", "exchange", "kind"}
PRICES = {"open", "high", "low", "close"}
OPTIONAL = {"volume", "oi", "iv", "bid", "ask"}
REQUIRED = {"instrument_id", "instrument", "observed_at", "published_at", "ingested_at", "available_at"}


def instant(value):
    require(type(value) is str and STAMP.fullmatch(value) and not value.endswith("-00:00"),
            "timestamp")
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(IST)


def partition(day, kind):
    require(type(day) is str and date.fromisoformat(day).isoformat() == day
            and kind in ("synthetic", "observed"), "partition")


def document(raw, day, kind, fields):
    obj = parse(raw.decode("utf-8"))
    require(type(obj) is dict and obj.keys() == META | fields and obj["session_date"] == day
            and obj["kind"] == kind and obj["exchange"] == "NSE", "metadata")
    return obj


def session(raw, day, kind):
    cal = document(raw, day, kind, {"opens", "closes", "available_at"})
    def boundary(key):
        return instant(day + "T" + cal[key] + ":00+05:30")
    start, end = boundary("opens"), boundary("closes")
    require(instant(cal["available_at"]) <= start < end, "calendar")
    minutes = int((end-start).total_seconds() // 60)
    return start, {start + timedelta(minutes=i) for i in range(1, minutes+1)}


def measurements(row, name):
    for key in PRICES | OPTIONAL:
        value = row.get(key)
        if key in OPTIONAL and value is None:
            continue
        require(type(value) in (int, float) and 0 <= value <= 2**53, "number")
        if key in PRICES | {"bid", "ask"}:
            require(value > 0, "price")
    for key in ("open", "close"):
        require(row["low"] <= row[key] <= row["high"], "OHLC")
    if row.get("bid") is not None and row.get("ask") is not None:
        require(row["bid"] <= row["ask"], "crossed")
    if name in ("NIFTY", "VIX"):
        require(row.get("volume") is None, "index volume")


def validate(raw, day, kind, cutoff):
    """Return normalized rows, reason codes and every absent expected key."""
    errors = set()
    seen = {}
    stage = "calendar"
    try:
        start, times = session(raw["calendar"], day, kind)
        stage = "master"
        master = document(raw["master"], day, kind, {"monthly", "indices", "available_at"})
        require(instant(master["available_at"]) <= start, "late master")
        listings = contract_map(master, day)
        stage = "source"
        source = document(raw["source"], day, kind, {"source_id", "rows"})
        require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}", source["source_id"])
                and type(source["rows"]) is list, "source")
    except (ValueError, TypeError, KeyError, OverflowError, RecursionError):
        return [], [stage], []

    for row in source["rows"]:
        stage = "schema"
        try:
            require(type(row) is dict and row.keys() <= REQUIRED | PRICES | OPTIONAL | {"revised_at"},
                    "schema")
            stage = "timestamp"
            obs, pub, received, avail = (instant(row[k]) for k in
                               ("observed_at", "published_at", "ingested_at", "available_at"))
            rev = instant(row["revised_at"]) if "revised_at" in row else pub
            stage = "session"
            require(obs in times, "session")
            stage = "chronology"
            require(obs <= pub <= rev <= received <= avail, "time order")
            stage = "future"
            require(avail <= cutoff, "future")
            stage = "contract"
            name = resolve(row, listings)
            stage = "measurement"
            measurements(row, name)
            bar = dict(row, observed_at=obs.isoformat(), published_at=pub.isoformat(),
                       ingested_at=received.isoformat(), available_at=avail.isoformat(), source_id=source["source_id"],
                       kind=kind, session_date=day,
                       missing_mask=sorted(k for k in OPTIONAL if row.get(k) is None))
            if "revised_at" in bar:
                bar["revised_at"] = rev.isoformat()
            key = name, obs
            if key in seen:
                errors.add("duplicate" if canonical(seen[key]) == canonical(bar) else "conflict")
            else:
                seen[key] = bar
        except (ValueError, TypeError, KeyError, OverflowError):
            errors.add(stage)
    gaps = [[name, t.isoformat()] for name in sorted(listings) for t in sorted(times)
            if (name, t) not in seen]
    if gaps:
        errors.add("missing_quote")
    return [seen[k] for k in sorted(seen)], sorted(errors), gaps
