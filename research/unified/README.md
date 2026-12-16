# GoldDigger V2 unified research candidate

One offline verification entry point: `bash verify.sh` in the network-disabled research test sandbox.
This project pins Claude's handoff and the VPS NIFTY, VIX and option-candle archives. The saved Claude files are synthetic fixtures, not market observations. Retrospective market observations are price data, not authenticated execution evidence. Neither is promoted or mixed with the other. The native causal replay and append-only audit guard are retained; the live desk and rules are unchanged.

## Standing candle test rule
Use stop-first when a candle contains both stop and target and ordering is unknown. Report a separate adverse-low exit stress for triggered stops, with costs, not as a true or guaranteed worst fill. Preserve known ordering at the open. If an exact-contract quote or required continuation is absent, do not substitute, close the position or assign P&L; keep the unresolved risk veto. Never use a later candle to infer an earlier fill.

## Release gates still open
1. Feed a permissioned read-only capture of exact contract IDs, dated master, depth-packet receipt time, connection generation and sizes into the receipt checker. A valid local receipt still is not an exchange publication timestamp, and Dhan Full Data last-trade time must never substitute. No live capture is enabled by this project.
2. Reconcile live shadow position state with risk and execution, including disconnect and restart. Keep uncertain and missing outcomes unscored. Freeze signals before evaluating new candles; score directional performance separately from quote-dependent outcomes.
3. Gather forward paper evidence and complete independent release review before any production promotion. No approval to purchase securities or submit orders is implied.

## Verified
37 checks passed: 9 conservative/evidence, 6 native replay integration, 15 native execution, and 7 receipt-only checks. Claude's separate reference suite passed 37/37 previously. None proves profitability or paper/live readiness.
