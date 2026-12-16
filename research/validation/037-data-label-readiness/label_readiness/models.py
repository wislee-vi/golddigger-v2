"""Pinned snapshot audit. No training, inference or execution."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import math
from pathlib import Path
from statistics import pstdev

ROOT = Path("/srv/gdv2-research/inputs")
WORK = Path(__file__).resolve().parents[2]
IST = timezone(timedelta(hours=5, minutes=30))
SEEN = "2026-11-25"
HORIZONS = (5, 15, 30, 60, 120)
PINS = {
    "observed-index/manifest.json": "a1a59925811fdc3454dbd675fabf6d588341f39e2b3abcf11648130b1b275446",
    "observed-index/nifty.json": "bb3ffdc0e4dd7e21f5aa12a5cc38c35858117cdb5c48ca2dc9c6893c5334acb9",
    "observed-index/vix.json": "31722ace8b08a22f5be7d6f29e2c8d777c014f224e238aeb07ca52cf77110364",
    "observed-options/candles.json": "c67ca41ff8015b3c6d1a93333d636159e7e9346828f8202ec76d8ba985320ec8",
    "observed-options/manifest.json": "522dcbec029713dd41b03ee5d3d7dbbc5089859a3cc47984c66f85546d3680f3",
}
STAGED = {
    "018-index-evaluation/INDEX-EVALUATION.md": "c5ab363fa7fb68cd23b5167bed80c2c62372177f55b4a375e4b461e810328483",
    "018-index-evaluation/INDEX-RESULTS.json": "b6eca572ff39dacbc9612ff71638daa428f4d0a73a0500c0fd979d1938e73fc2",
    "022-options-diagnostic/OPTIONS-DIAGNOSTIC.md": "a9334596de3bb3c2ab839a79452abfe11a9ea45d858ae12bb01ecb92f6e29da1",
    "022-options-diagnostic/OPTIONS-RESULTS.json": "2118ccc8ced8b9f7a0fe0c78321c880cad229e431faca8c6d6f9de30fa574e56",
    "023-model-validation/MODEL-RESULTS.json": "1f04ea4f47369c96a99069063efe9661abc4e31902ba8bcccf44c518f133a189",
    "023-model-validation/MODEL-VALIDATION.md": "1fbc678f44ac14e588c4a7d222a22378b0c11e5f8b63a46146cf239184bea183",
    "027-execution-reconciliation/RECONCILIATION-RESULTS.json": "0d785bc55f475fd72cf12d2523c1d1c8a3cf6898f88e7d0d379266e21fa8d014",
    "027-execution-reconciliation/RECONCILIATION.md": "03c6a01d1798df65cad61854beba493ea2a51fb143fb75c31b78c9d3710a990e",
    "029-ml01-02-regime-bull/ML01-02-NOTES.md": "eca767cad66f64f6490c3c4fb10be0e0595a3af020aefed44692c41c28819206",
    "030-ml03-04-bear-handover/ML03-04-NOTES.md": "fc6e23c2bf78b09e5d0d3e41d66ecce0ab22c5e21f4503592b86bfdfdaab73c7",
    "031-ml05-06-entry-strike/ML05-06-NOTES.md": "d54b1ee303337009f0f2eb538c393f56f218f4a141607355f59ed093cbf5d949",
    "032-ml07-08-premium-exit/ML07-08-NOTES.md": "62288d7309d5030244250b5066ac0d7c34f7c11c56af91194fde586fdfe1caf1",
    "033-ml09-10-duration-mistakes/ML09-10-NOTES.md": "82a6772d23b0e7ff01f4a7b3bc541261bf1e1b2cfa072e49106972bfc83977a2",
    "034-ml11-12-confidence-adaptation/ML11-12-NOTES.md": "9029a76c0c73412aaebd79da8e34639acfb14a6c2fd6aa07c5679148ea71fd5a",
}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def verify(raw, digest):
    require(sha256(raw).hexdigest() == digest, "SHA-256 mismatch")
    return raw


def read(path, digest):
    with path.open("rb") as stream:
        return verify(stream.read(13_000_001), digest)


def eligible(decision, end, available, boundary, embargo):
    """Strict partition rule for independently supplied knowledge times."""
    require(all(type(x) is int for x in (decision, end, boundary, embargo))
            and decision < end and embargo >= 0, "invalid chronology")
    if available is None:
        return False
    require(type(available) is int and available >= end, "premature release")
    return available + embargo < boundary


def known_by(decision, closed, published, ingested, vintage_verified):
    """Timing screen only. Times refer to the same revision, in epoch seconds."""
    times = decision, closed, published, ingested
    return (vintage_verified is True and all(type(t) is int for t in times)
            and closed <= published <= ingested <= decision)


def slot(t):
    require(type(t) is int and t % 60 == 0, "minute start required")
    local = datetime.fromtimestamp(t, IST)
    minute = local.hour * 60 + local.minute - 555
    require(0 <= minute < 375, "outside regular grid")
    return local.date().isoformat(), minute


@dataclass(frozen=True)
class Direction:
    decision: int
    end: int
    horizon: int
    band: float
    direction: str
    available_at: None = None


def directions(day, horizon, as_of):
    """One IST session of NIFTY starts -> retrospective closed-window targets."""
    require(type(horizon) is int and horizon in HORIZONS and type(as_of) is int,
            "invalid horizon or cutoff")
    dates = {slot(t)[0] for t in day}
    require(len(dates) == 1 and min(dates) < SEEN, "outside development session")
    opening = min(day) - slot(min(day))[1] * 60
    for i in range(5, 375-horizon, horizon):
        t = opening + i*60
        end = t + (horizon+1)*60
        if end > as_of:
            break
        if any(s not in day for s in range(t-300, end, 60)):
            continue
        prices = [day[s] for s in range(t-300, t+60, 60)]
        target = day[end-60]
        require(all(math.isfinite(p) and p > 0 for p in prices+[target]), "bad close")
        band = pstdev(b/a-1 for a, b in zip(prices, prices[1:])) * math.sqrt(horizon)
        move = target/prices[-1]-1
        yield Direction(t+60, end, horizon, band,
                        "up" if move > band else "down" if move < -band else "range")


def validate_bar(o, h, l, c):
    require(all(math.isfinite(x) for x in (o, h, l, c))
            and 0 < l <= min(o, c) <= max(o, c) <= h, "invalid OHLC")


def index_days(data, manifest):
    days = defaultdict(dict)
    last = -1
    for t, *bar in data["rows"]:
        date, _ = slot(t)
        validate_bar(*bar)
        require(t > last, "duplicate or unordered start")
        days[date][t] = bar[-1]
        last = t
    require(len(days) == manifest["sessions"] and len(data["rows"]) == manifest["rows"],
            "index counts")
    return days


def coverage(groups):
    """Count consecutive future observations per provisional key-day."""
    stats = {str(h): Counter(covered=0, gap=0, censored=0) for h in (1, 5, 15, 30, 60, 120)}
    for minutes in groups:
        following = None
        run = 0
        for i in sorted(minutes, reverse=True):
            require(0 <= i < 375 and i != following, "invalid or duplicate minute")
            run = run+1 if following == i+1 else 0
            following = i
            for key, counts in stats.items():
                h = int(key)
                counts["censored" if i+h >= 375 else "covered" if run >= h else "gap"] += 1
    return stats


def options(data, manifest, probe, reconciliation):
    groups = defaultdict(list)
    dates = defaultdict(set)
    keys = set()
    for date, t, expiry, strike, side, lot, *bar in data["rows"]:
        actual, i = slot(t)
        require(date == actual and expiry >= date and strike > 0 and lot > 0
                and side in ("CALL", "PUT"), "bad provisional key")
        validate_bar(*bar)
        key = expiry, strike, side, lot
        keys.add(key)
        dates[date].add(i)
        groups[date, key].append(i)
    n = len(data["rows"])
    require(n == manifest["rows"] and len(dates) == manifest["sessions"], "option counts")
    future = coverage(groups.values())
    for h, counts in reconciliation["future_minutes"].items():
        require(future[h] == counts, "027 mismatch")
    probes = Counter(r["status"] for r in probe["records"])
    require(probes == probe["counts"] and len(groups) == len(probe["records"])
            and all((r["net_inr"] is None) == (r["status"] != "complete")
                    for r in probe["records"]), "022 mismatch")
    return dict(rows=n, sessions=len(dates), first=min(dates), last=max(dates),
                provisional_keys=len(keys), key_days=len(groups), missing_grid=375*len(groups)-n,
                minutes_without_any_key=sum(375-len(s) for s in dates.values()),
                future=future, probes=probes, verified_contracts=0, observed_bid_ask=0,
                identity=data["identity_status"])


TASKS = {
    "ML01": ("regime", "no independent regime taxonomy and adjudicated targets"),
    "ML02": ("bull", "no qualified/rejected CE cohort or target-first net R through 120m"),
    "ML03": ("bear", "no qualified/rejected PE cohort or 15–30m costed barrier paths"),
    "ML04": ("handover", "no confirmed exit and separately qualified opposite entry at 5–15m"),
    "ML05": ("entry", "no frozen baseline eligibility, rejects and gross-minus-fees outcomes"),
    "ML06": ("strike", "no simultaneous eligible strike universe and costed ranks versus flat"),
    "ML07": ("premium", "no verified 15m same-instrument premium, IV or expiry instant"),
    "ML08": ("giveback", "no held state, peak through decision or 15m action-specific paths"),
    "ML09": ("duration", "no risk-set origins, event times or documented right-censoring"),
    "ML10": ("mistakes", "no dated independent adjudications, unknown is not a verdict"),
    "ML11": ("confidence", "no frozen out-of-fold predictions joined to mature labels and calibration"),
    "ML12": ("adaptation", "no versioned drift history, isolated tuning and fresh forward evaluation"),
}


def readiness():
    common = ("unverified original availability and revision vintages",
              "no untouched qualification sample")
    option = ("provisional identity, no verified historical instrument mapping",
              "no executable quotes or reconciled matured costed outcomes")
    return {task: dict(name=name, qualified=False, verified_labels=0,
                       reasons=(reason,) + common + (() if task == "ML01" else option))
            for task, (name, reason) in TASKS.items()}


def audit():
    inputs = {name: json.loads(read(ROOT/name, pin)) for name, pin in PINS.items()}
    staged = {}
    for name, pin in STAGED.items():
        raw = read(WORK/name, pin)
        if name.endswith(".json"):
            staged[name[:3]] = json.loads(raw)
    manifest = inputs["observed-index/manifest.json"]
    series = {}
    for symbol in ("nifty", "vix"):
        path = f"observed-index/{symbol}.json"
        require(manifest[symbol]["snapshot_sha256"] == PINS[path], "index manifest")
        series[symbol] = index_days(inputs[path], manifest[symbol])
    days, vix = series["nifty"], series["vix"]
    require(days.keys() == vix.keys() and all(days[d].keys() == vix[d].keys() for d in days),
            "misaligned VIX")
    partial = {d: len(day) for d, day in days.items() if len(day) != 375}
    dev = [d for d in days if d < SEEN and d not in partial]
    seen = [d for d in days if d >= SEEN]
    require(seen == staged["018"]["folds"]["test"], "seen dates")
    for fold in staged["023"]["partitions"]["development"]:
        require(set(fold["evaluation"]).issubset(dev), "023 evaluation outside development")
    for study in ("018", "023"):
        require(staged[study]["manifest_sha256"] == PINS["observed-index/manifest.json"],
                "wrong index study")
    counts = {h: Counter(row.direction for d in dev
                         for row in directions(days[d], h, max(days[d])+60)) for h in HORIZONS}
    om = inputs["observed-options/manifest.json"]
    require(om["snapshot_sha256"] == PINS["observed-options/candles.json"]
            == staged["022"]["snapshot_sha256"] == staged["027"]["snapshot_sha256"],
            "wrong options snapshot")
    return dict(status="NOT_CERTIFIED", development_sessions=len(dev),
                index_rows_per_series=sum(map(len, days.values())), sessions=len(days),
                development_dates=dev, verified_vintages=0, partial=partial,
                seen_sessions=len(seen), direction=counts, tasks=readiness(),
                options=options(inputs["observed-options/candles.json"], om,
                                staged["022"], staged["027"]))


if __name__ == "__main__":
    print(json.dumps(audit(), indent=2))
