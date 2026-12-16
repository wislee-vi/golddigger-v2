"""Render a single, homogeneous research snapshot. No data acquisition."""
import html
import json
import math
import sys

HORIZONS = (5, 15, 30, 60, 120)
COUNTS = {
    "sessions": "Sessions", "spot_minutes": "Underlying minutes",
    "option_minutes": "Exact option minutes", "trades": "Paper trades",
    "decisions": "Decisions", "abstentions": "Abstentions",
    "forward_sessions": "Forward paper sessions",
    "reconciled_trades": "Reconciled forward trades",
}
CHECKS = ("planned_risk", "whole_lot", "exposure")
PANELS = {
    "manifest": "Source manifest", "session": "Latest validated session",
    "health": "Data health", "gaps": "Coverage gaps", "qa": "Daily QA flags",
    "profile": "Champion / profile", "players": "Player status",
    "exposure": "Paper exposure", "risk_gaps": "Realized gap details",
    "abstention": "Abstention reasons", "analogs": "Analog evidence",
    "comparison": "Candidate comparison", "cache": "Cache timing",
    "queue": "Job queue", "resources": "Resource pressure",
    "release": "Release inventory", "rollback": "Rollback readiness",
}
COSTS = ("fees", "spread", "slippage", "latency")
UNKNOWN = "Unknown"
HEAD = """<!doctype html>
<html lang="en"><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Golddigger V2 | Research snapshot</title>
<style>
body{margin:auto;padding:3vw;max-width:68rem;background:#f4f6f8;color:#142c39;font:1rem/1.5 system-ui}
h1,h2{line-height:1.2}h2{margin-top:2rem;font-size:1.25rem}
header{background:#123644;color:white;padding:1.5rem;border-left:6px solid #efbb56}
div{overflow:auto}table{width:100%;border-collapse:collapse;background:white}
th,td{text-align:left;padding:.65rem;border-bottom:1px solid #d9e2e6;overflow-wrap:anywhere}
th{background:#e0edef}td{font-variant-numeric:tabular-nums}
@media print{div{overflow:visible}tr{break-inside:avoid}}
</style><body><header>GD-014 / WP12 · OFFLINE RESEARCH · NOT_CERTIFIED
<h1>Golddigger V2</h1>Paper only · No execution or promotion</header>"""


def _text(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("expected non-empty text")
    return value


def _count(value):
    if type(value) is not int or value < 0:
        raise ValueError("expected non-negative integer")
    return value


def _object(value, keys):
    if not isinstance(value, dict) or value.keys() - set(keys):
        raise ValueError("invalid object or unknown field")
    return value


def _table(title, columns, rows):
    def cells(tag, values):
        return "".join(f"<{tag}>{html.escape(str(v))}</{tag}>" for v in values)

    body = "".join("<tr>" + cells("td", row) + "</tr>" for row in rows)
    return (f"<h2>{html.escape(title)}</h2><div><table><thead><tr>"
            + cells("th", columns) + "</tr></thead><tbody>" + body
            + "</tbody></table></div>")


def _forecasts(items):
    rows = {}
    for item in items:
        _object(item, ("minutes", "up", "down", "range", "uncertainty", "abstain"))
        h = _count(item.get("minutes"))
        if h not in HORIZONS or h in rows:
            raise ValueError("invalid or duplicate horizon")
        if "abstain" in item:
            if len(item) != 2:
                raise ValueError("abstention must omit estimates")
            rows[h] = ("—", "—", "—", "Abstain · " + _text(item["abstain"]))
            continue
        p = [item.get(k) for k in ("up", "down", "range")]
        if (any(type(x) not in (int, float) or not 0 <= x <= 1 for x in p)
                or not math.isclose(sum(p), 1, abs_tol=1e-9)):
            raise ValueError("invalid probability distribution")
        rows[h] = (*p, _text(item.get("uncertainty")))
    return [(h, *rows.get(h, ("—", "—", "—", "Abstain · missing evidence")))
            for h in HORIZONS]


def render_report(snapshot):
    """Return deterministic HTML or raise ValueError for invalid input."""
    _object(snapshot, ("source", "counts", "risk", "forecasts", "proposals", "notes", "costs"))
    source = snapshot.get("source")
    if source not in ("observed", "synthetic", "estimated"):
        raise ValueError("explicit source required")
    counts = _object(snapshot.get("counts", {}), COUNTS)
    risk = _object(snapshot.get("risk", {}), (*CHECKS, "checked", "realized_breaches"))
    for group in (counts, risk):
        for value in group.values():
            _count(value)
    for part, total in (("abstentions", "decisions"), ("forward_sessions", "sessions"),
                        ("reconciled_trades", "trades")):
        if part in counts and (total not in counts or counts[part] > counts[total]):
            raise ValueError("invalid count denominator")
    checked = risk.get("checked", 0)
    checks = []
    for key in CHECKS:
        if key in risk and ("checked" not in risk or risk[key] > checked):
            raise ValueError("invalid compliance denominator")
        result = UNKNOWN
        if checked and key in risk:
            result = "Compliant" if risk[key] == checked else "Breach"
        checks.append((key.replace("_", " ").title(), risk.get(key, UNKNOWN),
                       risk.get("checked", UNKNOWN), result))

    notes = _object(snapshot.get("notes", {}), PANELS)
    costs = _object(snapshot.get("costs", {}), COSTS)
    forecasts = snapshot.get("forecasts", [])
    proposals = snapshot.get("proposals", [])
    if not isinstance(forecasts, list) or not isinstance(proposals, list):
        raise ValueError("expected arrays")
    reviews = []
    for proposal in proposals:
        _object(proposal, ("name", "status", "reason"))
        if proposal.get("status") not in ("pending", "approved", "rejected"):
            raise ValueError("invalid review status")
        reviews.append((_text(proposal.get("name")), proposal["status"],
                        _text(proposal.get("reason", UNKNOWN))))

    label = "synthetic (simulated)" if source == "synthetic" else source
    return "".join([
        HEAD, f"<p>Snapshot evidence · <strong>{label}</strong>. "
        "Observed, synthetic and estimated inputs must stay separate.</p>",
        _table(f"Reported counts · {label}", ("Measure", "Count"),
               [(name, counts.get(key, UNKNOWN)) for key, name in COUNTS.items()]),
        _table(f"Risk compliance · {label}", ("Check", "Passed", "Checked", "Result"), checks),
        f"<p>Realized breaches · {risk.get('realized_breaches', UNKNOWN)}</p>",
        _table(f"Underlying direction · estimated from {label} evidence",
               ("Minutes", "P(up)", "P(down)", "P(range)", "Uncertainty / abstention"),
               _forecasts(forecasts)),
        "<p>Direction probabilities do not measure option profitability.</p>",
        _table("Cost assumptions · estimated", ("Component", "Assumption"),
               [(k.title(), _text(costs.get(k, UNKNOWN))) for k in COSTS]),
        _table(f"Research and operations · {label}", ("Panel", "Detail"),
               [(name, _text(notes.get(k, UNKNOWN))) for k, name in PANELS.items()]),
        "<h2>Learning proposals</h2><p>Review only · pending / approved / rejected. "
        "Approval cannot activate a change.</p>",
        _table("Review records", ("Proposal", "Status", "Reason"), reviews)
        if reviews else "<p>No review records supplied.</p>",
        "<footer>G01–G15 · Release gates unevaluated</footer></body></html>"])


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate JSON key")
    return result


if __name__ == "__main__":
    try:
        report = render_report(json.load(sys.stdin.buffer, object_pairs_hook=_unique))
        sys.stdout.buffer.write(report.encode("utf-8"))
    except ValueError as error:
        sys.exit(f"Invalid snapshot: {error}")
