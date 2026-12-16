# WP03 standalone research candidate

NOT_CERTIFIED. WP02 integration and acceptance pending. No gate changes.
Based on OPUS-BRIEF-extracted.txt §§7–9 and WP03, and the local read-only
wp01-reviewed contracts, events and handoff notes. No network, credentials,
production changes, market data or order interfaces.

## Reproduce from the candidate root

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/srv/gdv2-research/inputs/wp01-reviewed python3 -m unittest discover -v
```

Python 3.12.3, final run 15 tests in 0.012s, OK. All inputs in
tests/test_execution.py are explicitly synthetic. No integration tests run.

## Replay conventions

- execution.replay consumes a WP01 Opportunity, matching RiskDecision and
  ordered one-minute Candle stream for one long CE or PE. Position ID uses
  the unique opportunity ID. A veto consumes nothing. Start at the first
  minute boundary strictly after approval, including when approval is exactly
  on a boundary. Supply contiguous open timestamps in an aware timezone.
  Assume a regular 09:15–15:30 IST session and a completed signal before approval.
- A standing bracket activates on entry. Opening gaps through the stop use
  the open. Favorable target gaps are capped at the target. Intrabar touches
  use the barrier as a model reference and are reported at completion.
  Unknown ordering defaults to stop first. Rerun with target_first_stress=True
  for the alternative. No intrabar timestamps, spreads or bid/ask are inferred.
- Apply next_stop and exit_after_close only after prior barriers survive.
  Close processing precedes the adjacent open at the shared boundary.
  A breached update commits to exit even on recovery. WP01 decision_at
  identifies original authorization throughout. State sequence records
  subsequent instructions, including EXIT_PENDING before a next-open fill.
- Defaults add 50 bps to buys and subtract 50 bps from sells, with INR 50
  per fill. Gross uses slipped WP01 prices times approved units. Net deducts
  both fees. Decimal arithmetic uses string representations of wire prices.
  No tick rounding, calibrated impact, exchange fees or partial fills.
- Supply independently evidenced open_units available at open, and completed
  volume in units for intrabar capacity. Never derive opening capacity from
  full-minute totals. These bounds cannot establish actual liquidity at a
  barrier. If required evidence is absent supply None for the missing slot.
  Source hashes cover a sorted inventory of proposal, risk and consumed bar
  digests. Caller must verify input bytes and freeze scenario settings.
- Missing, stale, off-contract or unusable entry observations abstain.
  Replay.valid means no unresolved exposure, including abstentions. A held
  gap or exhausted stream leaves UNRESOLVED, blocks_entry true and no P&L.
  Invalid schema inputs raise ValueError. Never score failed runs or carry
  forward an old price. Reconcile and replay from source.
- WP02 must validate listing, session calendar, provenance, availability
  and exact observations. The eventual coordinator must enforce cross-call
  blocking, unique IDs, persistence, risk limits and handover timing.
  The pure function has no account state or automatic end-of-day liquidation.
