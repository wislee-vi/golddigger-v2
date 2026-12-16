"""Retrospective bar-clock diagnostic. No authenticated knowledge clock."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
from types import ModuleType

ROOT = Path("/srv/gdv2-research/validation")
SOURCES = {
    "036-ml-unification/ml_shadow/models.py": "134dcea37a08bfde4e13bc9f99cfeaa629675a06189c767ba24d3e141ff69513",
    "037-data-label-readiness/label_readiness/models.py": "ec7e1ccde868fb38b55cabc3e866df1d12b4b8bfaeefcb76254d40e79831a982",
}


def _load(path):
    file = ROOT / path
    with file.open("rb") as stream:
        raw = stream.read(100001)
    if sha256(raw).hexdigest() != SOURCES[path]:
        raise ImportError(path)
    module = ModuleType(path.split("/")[1] + ".models")
    module.__file__ = str(file)
    exec(compile(raw, str(file), "exec"), vars(module))
    return module


shadow, audit = map(_load, SOURCES)
require = audit.require
PINS = {k: v for k, v in audit.PINS.items() if k.startswith("observed-index/")}
BLOCKED = {
    "ML05": "no_candidate_or_authenticated_entry_outcome",
    "ML06": "no_verified_contract_universe_or_costs",
    "ML07": "no_verified_contract_or_premium_target",
    "ML08": "no_verified_position_or_giveback_target",
    "ML09": "no_duration_or_censoring_records",
    "ML10": "no_reviewed_mistakes",
    "ML11": "no_paired_forecasts_and_outcomes",
    "ML12": "no_authenticated_adaptation_fold",
}


def sessions():
    files = {k: json.loads(audit.read(audit.ROOT / k, v)) for k, v in PINS.items()}
    manifest = files["observed-index/manifest.json"]
    series = {}
    for symbol in ("nifty", "vix"):
        path = f"observed-index/{symbol}.json"
        require(manifest[symbol]["snapshot_sha256"] == PINS[path], "manifest mismatch")
        days = defaultdict(list)
        previous = -1
        for start, *bar in files[path]["rows"]:
            date, _ = audit.slot(start)
            if date >= audit.SEEN:
                break
            require(start > previous, "unordered starts")
            audit.validate_bar(*bar)
            days[date].append((start, bar[-1]))
            previous = start
        series[symbol] = days
    nifty, vix = series.values()
    require(nifty.keys() == vix.keys(), "session mismatch")
    for day, rows in nifty.items():
        require([t for t, _ in rows] == [t for t, _ in vix[day]], "grid mismatch")
    return nifty


def queries(rows, decision):
    """Six (start second, close) pairs, ending at the simulated decision."""
    require(len(rows) == 6 and type(decision) is int, "window size or clock")
    date, _ = audit.slot(rows[0][0])
    require(date < audit.SEEN, "outside development")
    for i, (start, _) in enumerate(rows):
        require(audit.slot(start)[0] == date and start == decision - (6-i)*60,
                "gap, session crossing or wrong decision")
    history = tuple(((t+60)//60, p) for t, p in rows)
    minute = decision//60
    a = shadow.REGISTRY["ML01"].api
    snap = a.Snapshot(int(date.replace("-", "")), minute, history)
    a.features(snap)  # Exercise native checks even when missing_labels short-circuits.
    returns = tuple((t, p/prev-1) for (_, prev), (t, p) in zip(history, history[1:]))
    window = shadow.REGISTRY["ML03"].api.Window(minute, returns)
    require(window.complete(), "incomplete return history")
    return {key: shadow.Query(minute, minute, payload)
            for key, payload in zip(("ML01", "ML02", "ML03", "ML04"),
                                    (snap, snap, window, window))}


def observed():
    days = sessions()
    frozen = shadow.freeze({})
    counts = {key: Counter() for key in shadow.REGISTRY}
    skipped, used = {}, {}
    trace = sha256()
    first = last = None
    for day, rows in days.items():
        if len(rows) != 375:
            skipped[day] = len(rows)
            continue
        used[day] = 0
        for end in range(5, len(rows)):
            decision = rows[end][0]+60
            batch = queries(rows[end-5:end+1], decision)
            results = frozen.evaluate(batch)
            require(results.keys() == counts.keys(), "registry mismatch")
            for key, r in results.items():
                expected = "missing_input" if key in BLOCKED else "missing_labels"
                require(r.shadow_only and r.reason == expected and r.model_id == key
                        and r.as_of == (None if key in BLOCKED else decision//60)
                        and r.fit_sha256 is r.challenger is r.baseline is None,
                        "unexpected observed result")
                counts[key][r.reason] += 1
            trace.update((repr(batch)+"\n").encode())
            first = first or decision
            last = decision
            used[day] += 1
    require(bool(used), "empty development")
    return dict(index_sha256=PINS, source_sha256=SOURCES, excluded_from_ist=audit.SEEN,
                development_rows_per_series=sum(map(len, days.values())),
                skipped_sessions_rows=skipped, calls_by_ist_day=used,
                warmup_bars=5*len(used), calls=sum(used.values()),
                first_decision_epoch_seconds=first, last_decision_epoch_seconds=last,
                query_repr_sha256=trace.hexdigest(), native_abstentions=counts,
                omitted_inputs=BLOCKED, authenticated_labels=0, predictions=0,
                clock="simulated close UTC minutes, publication and ingestion unknown",
                status="NOT_CERTIFIED")


if __name__ == "__main__":
    print(json.dumps(observed(), indent=2, sort_keys=True))
