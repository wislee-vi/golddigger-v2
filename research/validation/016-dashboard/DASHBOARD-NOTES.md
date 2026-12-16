# Golddigger V2 · GD-014 / WP12

**Standalone research candidate · NOT_CERTIFIED.** Reviewed the local extracted
Opus brief, especially §§14, 17, 19.15 and WP12, MILESTONES.md, directional
and data QA requirements, and staged handoff notes through learning and
valuation. Integration and historical coverage remain unverified. This work
supplies no market results, forward evidence, gate decisions or milestone change.

## Rules and architecture

A caller supplies one sanitized JSON snapshot. The standard-library renderer
validates its shape, escapes text into table cells and returns one static HTML
document. The CLI reads stdin and writes UTF-8 stdout. No scripts, external
assets, app integration, credentials, network, alerts, orders or state changes.
Astra is absent. Little Rat retains veto. Deep Mining independently evaluates
candidates. Proposal status records a review only, including when approved.

## Local runbook

From the candidate root with Python 3.10+ run the synthetic suite and an empty
synthetic smoke report in a fresh private directory.

```sh
python3 -B -m unittest discover -s tests -v
umask 077
out=$(mktemp -d) || exit 1
printf '%s\n' '{"source":"synthetic"}' |
  python3 -B -m dashboard.report > "$out/report.tmp" &&
  mv "$out/report.tmp" "$out/report.html" && printf '%s\n' "$out/report.html"
```

For an authorized local snapshot replace the printf pipeline with
`python3 -B -m dashboard.report < snapshot.json` and retain the temporary
output and success-only rename. Open the resulting file locally offline.
Check provenance, denominators, abstentions and gaps against the frozen
manifest before review. Never include private logs or secrets. On error
discard the temporary file, correct the export and rerun. Keep the previous
report and manifest for rollback. Removing the four candidate files reverts
this standalone addition.

## Snapshot contract v1

Use `dashboard.report.render_report(snapshot)` for the same HTML in memory.
Only source is required. Unknown keys and duplicate JSON keys fail validation.
Missing measures stay unknown. Supply zero only for a measured zero.

- `source` is observed, synthetic (including simulations), or estimated.
  Split mixed sources across files. Use observed only for verified records.
  Forecasts and cost assumptions always carry an estimated label.
- `counts` accepts nonnegative integer sessions, spot_minutes, option_minutes,
  trades, decisions, abstentions, forward_sessions and reconciled_trades.
  Supply actual deduplicated counts for the same population, including
  no-trade sessions. Count option minutes by exact contract and timestamp.
  The last three require their respective totals of decisions, sessions and
  trades. Only reconciled forward paper trades belong in reconciled_trades.
  Sample targets never supply counts.
- `risk` holds checked and passed counts for planned_risk, whole_lot and
  exposure on the same checked population, plus separate realized_breaches.
  Each compliance result covers only the supplied denominator. Zero checks
  cannot establish compliance. Record gap-through-stop events in notes.risk_gaps.
- `forecasts` is an array with unique minutes from 5, 15, 30, 60, 120.
  Include numeric up, down, range in [0,1] summing to one within 1e-9 and
  uncertainty text describing method and bounds. Alternatively supply only
  minutes and abstain with a reason. Upstream must abstain for stale,
  inadequate or out-of-distribution evidence. Absent horizons abstain.
  Keep option expectancy separate in comparison.
- `costs` takes text for fees, spread, slippage and latency. Specify units,
  side, model, stress case and unavailable quotes. No default zero friction.
- `notes` takes text fields listed in dashboard.report.PANELS. Include
  manifest ID, as-of time, model version, spot and option coverage gaps,
  quarantine reasons, player states, analog support and daily interpretation.
  Include measured timings only. Missing gaps do not imply complete coverage.
- `proposals` is an array of name, status (pending, approved or rejected)
  and optional reason text. Include evidence and reviewer reference there.
  The renderer cannot verify lineage, reconcile ledgers, detect stale inputs,
  validate calibration or authenticate reviews. Those checks remain upstream.

## Blocking release gates

All gates remain unevaluated here. Missing evidence blocks release.

| Gate | Required independent evidence |
|---|---|
| G01 | Unit, integration, causality, execution and operations regressions pass |
| G02 | Provenance, completeness, timestamps, expiry, strike and lot validated |
| G03 | Reproducible manifest and leakage audit |
| G04 | Positive independent stateful net expectancy with adequate sample and uncertainty |
| G05 | Untouched chronological holdout |
| G06 | Cost and latency stress with explicit spread and execution limitations |
| G07 | 100% planned risk, whole lots and exposure compliance across all applicable cases, with realized breaches and gaps disclosed |
| G08 | Concentration review including removal of largest winner |
| G09 | At least 30 forward paper sessions, more if needed |
| G10 | At least 50 reconciled forward paper trades, never forced |
| G11 | Reconciliation, kill switch, health, backup, restart and rollback drills |
| G12 | Explicit production approval with unchanged live permissions |
| G13 | Absent or failing optional Astra leaves ledgers, risk and metrics byte-identical |
| G14 | Every advisory concern resolved and approval independently justified |
| G15 | Before any flag use, at least 30 forward flag sessions, precision and lift versus base rate with uncertainty and independent approval. Otherwise shadow only |

## Verification

Eight synthetic unittest cases passed locally, including CLI parity and duplicate
key rejection. No historical replay, browser inspection or production testing.
