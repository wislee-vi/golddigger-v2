# WP04 · Little Rat standalone candidate

**NOT_CERTIFIED. Parallel development only.** WP03 must pass before integration
acceptance. No WP03 import, replay, gate change, production action, order,
network access, credential access or protected-rule change.

Read the original local OPUS-BRIEF-extracted.txt §§0.4, 3, 5.7–5.8, 7, 9
and WP04 scope, WP01 reviewed contracts, notes and four YAML profiles.
Compared the local research risk5 and profiles modules. The package reads
only the four SHA-256 pinned YAMLs beside the imported WP01 core.

## Reproduce

From this directory with Python 3.12.3 and PyYAML 6.0.1

    PYTHONPATH=/srv/gdv2-research/inputs/wp01-reviewed python3 -B -m unittest discover -s tests

Initial synthetic run passed 13 tests. Expanded run passed 17 tests in
0.187s. No historical data, external services or integration fixtures used.

For ₹100 entry, ₹90 stop, ₹150 target, 50-unit lot, golden trend CE,
standard allowance, 0.5% adverse each way and ₹100 total fees

| Profile | Units | Initial risk INR | Net reward INR |
|---|---:|---:|---:|
| Baseline | 400 | 4,480 | 19,400 |
| Conservative | 50 | 647.50 | 2,337.50 |
| Balanced | 150 | 1,742.50 | 7,212.50 |
| Aggressive | 300 | 3,385 | 14,525 |

Baseline units at 0.25%, 0.5%, 1% and 2.5% slip were 450, 400, 400
and 300. A synthetic ₹75 slipped exit after a ₹100.50 fill on 400 units
lost ₹10,300, exceeding the daily limit and leaving ₹4,700 weekly room.
Planned limits cannot guarantee realized losses.

## Use and review assumptions

- Create one LittleRat per fresh ₹100,000 synthetic stream with explicit
  profile, candidate digest and Costs. Single chronological writer only.
  No persistence, recovery or external portfolio reconciliation. Caller
  freezes costs, verifies hashes and supplies complete as-of evidence.
  A new book must never substitute for missing prior history.
- decide consumes a WP01 Opportunity at its own timestamp, Evidence and
  the caller's source inventory digest. Require a verified monthly listing
  matching the entire instrument in the next two calendar months (offsets
  1 and 2). Freshness, liquidity, session eligibility, exceptional evidence
  including independent confirmation, and strategy identity are upstream
  attestations. No calendar or independent quote validation here.
- Approval reserves the only slot until matching fill or explicit cancel.
  IDs are single use. Veto detail accompanies WP01's limited reason set.
  Invalid records raise instead of producing fabricated decisions.
  Use slipped ExecutionEvent prices, original opportunity ID as position
  ID, full quantity and fixed round-trip fees once. Adverse entry breaches
  retain exposure as EXIT_PENDING. Return realized net R using filled entry
  against the initial slipped structural stop including fees, falling back
  to planned R denominator if the gap makes that distance nonpositive.
- observe takes a raw completed mark and optional prospective structural
  trail. The prior stop applies first. A breach latches EXIT_PENDING.
  Missing/stale marks invalidate the marked series and freeze exposure
  as UNRESOLVED pending separate reconciliation. No inferred fills.
  Marked equity assumes liquidation costs. Sampled peaks can miss intrabar
  extremes. No tick rounding, automatic trail calibration or exit signals.
- IST day and ISO week use net realized P&L. Gains restore at most the
  original budget. Side losses accumulate across wins. Separate consecutive
  losses reset on non-loss per strategy per day across sides. Two halve
  allowance, three suspend. Side caps still apply. A confirmed close starts
  30 minutes globally, or 15 for a matching, unexpired opposite intent
  issued at or after that close. Boundaries inclusive for re-entry.
  Handover generation, confirmation and intent lifetime belong upstream.
- Apply session, range, standard PE and streak reductions across profiles.
  Only challengers use reviewed score floors, closed drawdown bands and
  projected 5% peak floor. Baseline peak stop remains unset. Marked and
  closed curves report current and worst drawdown separately. No proposed
  score-tier experiment or automatic escalation from scores alone.
- These are interim research interpretations. Open decisions, probability
  calibration, tail-risk estimates, independent replay, gap reconciliation
  and G07 evidence remain outstanding. No profile selected or promoted.

Rollback by removing only this note, risk/ and tests/ added in this isolated
candidate workspace.
