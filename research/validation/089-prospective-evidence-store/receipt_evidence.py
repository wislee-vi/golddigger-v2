"""Receipt-only depth evidence. This tier cannot certify source time or a fill."""
from datetime import datetime, timedelta, timezone
from math import isfinite
import re
IST=timezone(timedelta(hours=5,minutes=30))
ID=("provider","segment","security_id","expiry","strike","side","lot")
def z(s):
    if not isinstance(s,str) or not s.endswith("Z"):raise ValueError("UTC timestamp required")
    return datetime.fromisoformat(s[:-1]+"+00:00")
def receipt_check(master,q,d,*,max_age=timedelta(seconds=3)):
    try:
        if not all(q[k]==master[k]==d[k] for k in ID):
            return "identity_mismatch"
        if not all(isinstance(q[k],str) and q[k] for k in ID[:4]) or q["side"] not in ("CE","PE") or any(type(q[k]) is not int or q[k]<=0 for k in ("strike","lot")):
            return "identity_mismatch"
        if q.get("packet_kind")!="depth":return "not_depth"
        if q.get("published_at") is not None:return "separate_source_time_review_required"
        if not re.fullmatch(r"[0-9a-f]{64}",master["sha256"]) or q.get("master_sha256")!=master["sha256"]:
            return "master_mismatch"
        if not isinstance(q["connection_generation"],str) or not q["connection_generation"] or q["connection_generation"]!=d["connection_generation"]:
            return "stale_connection"
        observed,at,online,master_at=map(z,(q["depth_received_at"],d["at"],d["connected_at"],master["received_at"]))
        if not online<=observed<=at or master_at>observed:return "invalid_clock"
        if at-observed>max_age:return "stale_depth"
        if not (master["session"]==observed.astimezone(IST).date().isoformat()==at.astimezone(IST).date().isoformat()):
            return "session_mismatch"
        bid,ask=q["bid"],q["ask"]
        if any(type(x) not in (int,float) or not isfinite(x) for x in (bid,ask)) or not 0<bid<=ask:
            return "invalid_quote"
        units=d["units"]
        if type(units) is not int or units<=0 or units%q["lot"]:return "invalid_units"
        if d["action"] not in ("buy","sell"):return "invalid_action"
        depth=q["ask_size" if d["action"]=="buy" else "bid_size"]
        if type(depth) is not int or depth<units:return "insufficient_side_size"
    except (KeyError,TypeError,ValueError,OverflowError):
        return "invalid_evidence"
    return "receipt_only_research"
def outcome_join(decision,outcome,review_at):
    try:
        if not decision["decision_id"] or outcome["decision_id"]!=decision["decision_id"] or any(outcome[k]!=decision[k] for k in ID):
            return "unmatched_outcome"
        a,b,c,cut=map(z,(decision["at"],outcome["ended_at"],outcome["available_at"],review_at))
        if not a<b<=c<=cut:return "unmatured_outcome"
        if outcome.get("complete_exact_contract_path") is not True:return "unresolved_quote_gap"
    except (KeyError,ValueError,TypeError):return "invalid_evidence"
    return "research_join_only"

