"""Network-free V2 paper admission monitor. Never synthesizes fills."""
import hashlib, json, os, re, sqlite3, tempfile
from datetime import datetime, time
from pathlib import Path
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")
SOURCE = Path("/run/gdv2-paper-input/golddigger-v2-shadow.json")
DB = Path("/var/lib/gdv2-paper-admission/admission.sqlite3")
STATUS = Path("/var/www/desk-v2/handover/gdv2-paper/status.json")
ID = ("provider", "segment", "security_id", "expiry", "strike", "side", "lot")
AUTHORITY = {"paper_monitor_enabled": True, "paper_fill_authority": False, "real_order_authority": False}

def utc_stamp(at):
    if not isinstance(at, str) or len(at) > 48:
        raise ValueError("timestamp")
    d = datetime.fromisoformat(at)
    if d.utcoffset() is None:
        raise ValueError("timezone")
    return d

def reasons(candidate):
    contract = candidate.get("contract")
    if not isinstance(contract, dict) or not all(contract.get(k) for k in ID):
        return ("exact_contract_unavailable", "source_depth_time_unavailable")
    return ("dated_master_unverified", "source_depth_time_unavailable", "risk_reconciliation_unverified")

def evaluate(raw, now):
    if not isinstance(raw, dict) or raw.get("mode") != "SHADOW_READ_ONLY":
        raise ValueError("unexpected source")
    at = utc_stamp(raw.get("at")).astimezone(IST)
    now = now.astimezone(IST)
    delta = (now-at).total_seconds()
    if not 0 <= delta <= 60 or now.date() != at.date():
        return "waiting_for_fresh_source", at, []
    if (raw.get("market_open") is not True or at.weekday() >= 5 or
        not time(9,30) <= now.time() < time(15,25) or
        not time(9,30) <= at.time() < time(15,25)):
        return "outside_paper_session", at, []
    if raw.get("entry_window") is not True or now.time() >= time(14,45) or at.time() >= time(14,45):
        return "entry_cutoff", at, []
    rows = raw.get("decisions")
    if not isinstance(rows, list) or len(rows) > 1000:
        raise ValueError("invalid decisions")
    out, seen = [], set()
    for x in rows:
        if not isinstance(x, dict):
            raise ValueError("invalid decision")
        if x.get("type") != "ENTRY" or x.get("action") != "BUY":
            continue
        key = x.get("decision_id")
        if not isinstance(key, str) or not re.fullmatch("[0-9a-f]{20}", key) or key in seen or x.get("side") not in ("CE","PE"):
            raise ValueError("invalid candidate identity")
        seen.add(key)
        out.append({"candidate_id": key, "side": x["side"], "decision": "WAIT", "gates": list(reasons(x))})
    return ("candidate_blocked" if out else "watching_no_candidates"), at, out

def write_audit(path, at, source_sha, candidates):
    stamp = at.replace(second=0, microsecond=0).isoformat()
    day = at.date().isoformat()
    with sqlite3.connect(path, timeout=2) as db:
        db.execute("CREATE TABLE IF NOT EXISTS minutes(minute TEXT PRIMARY KEY, day TEXT NOT NULL, source_sha TEXT NOT NULL, audit TEXT NOT NULL, candidates INTEGER NOT NULL)")
        db.execute("CREATE TRIGGER IF NOT EXISTS minutes_no_delete BEFORE DELETE ON minutes BEGIN SELECT RAISE(ABORT,'append-only'); END")
        db.execute("CREATE TRIGGER IF NOT EXISTS minutes_no_update BEFORE UPDATE ON minutes BEGIN SELECT RAISE(ABORT,'append-only'); END")
        db.execute("INSERT INTO minutes VALUES(?,?,?,?,?) ON CONFLICT(minute) DO NOTHING",
            (stamp, day, source_sha, json.dumps(candidates, sort_keys=True, separators=(",",":")), len(candidates)))
        db.commit()
        count, blocked = db.execute("SELECT COUNT(*),COALESCE(SUM(candidates),0) FROM minutes WHERE day=?", (day,)).fetchone()
    return count, blocked

def daily_totals(path, now):
    """Read persistent IST-day counters independently of source freshness.

    None means audit evidence unavailable, rather than a confirmed zero.
    Opening read-only prevents creating a replacement database on failure.
    """
    try:
        with sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=2) as conn:
            return conn.execute("SELECT COUNT(*),COALESCE(SUM(candidates),0) FROM minutes WHERE day=?", (now.astimezone(IST).date().isoformat(),)).fetchone()
    except (sqlite3.Error, OSError):
        return None, None

def process(src, db, now):
    summary = dict(AUTHORITY, schema=1, as_of=now.astimezone(IST).isoformat(),
                   mode="paper_admission_only", state="waiting_for_source",
                   scored_fills=0, pnl=None, audited_cycles_today=None, audit_totals_available=False,
                   current_candidates=0, current_candidates_by_side={"CE":0,"PE":0}, blocked_candidate_observations_today=None,
                   blocked_by=["verified_contract_and_dated_master","quote_depth_publication_time","position_risk_reconciliation"])
    try:
        with src.open("rb") as fp:
            data = fp.read(262145)
        if len(data) > 262144:
            raise ValueError("snapshot too large")
        state, at, candidates = evaluate(json.loads(data), now)
        summary.update(state=state, source_as_of=at.isoformat(), current_candidates=len(candidates),
                       current_candidates_by_side={side:sum(x["side"]==side for x in candidates) for side in ("CE","PE")})
        if state in ("candidate_blocked","watching_no_candidates","entry_cutoff"):
            count, total = write_audit(db, at, hashlib.sha256(data).hexdigest(), candidates)
            summary.update(audited_cycles_today=count, blocked_candidate_observations_today=total)
    except FileNotFoundError:
        pass
    except (sqlite3.Error, OSError):
        summary["state"] = "waiting_for_audit_reconciliation"
    except (ValueError, TypeError, OverflowError, RecursionError):
        summary["state"] = "invalid_shadow_source"
    count, total = daily_totals(db, now)
    summary.update(audited_cycles_today=count, blocked_candidate_observations_today=total,
                   audit_totals_available=count is not None)
    return summary

def publish(status, summary):
    fd, tmp = tempfile.mkstemp(dir=status.parent, prefix=".paper-status.")
    try:
        with os.fdopen(fd, "w") as fp:
            json.dump(summary, fp, separators=(",",":"), allow_nan=False)
            fp.write("\n")
            fp.flush()
            os.fsync(fp.fileno())
            os.fchmod(fp.fileno(), 0o644)
        os.replace(tmp, status)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)

if __name__ == "__main__":
    publish(STATUS, process(SOURCE, DB, datetime.now(IST)))
