# GD-001–019 priority 4 · research candidate only

**No promotion.** The user's approval in this task supersedes only the six CE and six PE daily entry ceilings in the original brief and profiles. It also settles the two disputed raw-input assertions from 014. No external approval record or release authorization is inferred. All paths below are relative to the read-only staging root `/srv/gdv2-research`. The patch targets disposable copies exclusively.

## Authority and implementation

| Evidence | Candidate decision and verification |
|---|---|
| inputs/OPUS-BRIEF-extracted.txt §7.1 lines 388–390, inputs/wp01-reviewed/config and validation/003 | Remove both keys in all four profiles and their identical mirrors. Exact schema tests reject either obsolete key. Refresh only the four SHA-256 pins in 006, retaining the byte check. No sentinel value or replacement ceiling. |
| §7.2 lines 424–433, 006 risk/little_rat.py and 009 players/coordinator.py | Remove the directional count predicates. Preserve actual fill counts, two realized net losses per side per IST day, strategy streaks, one position and reservation, sizing, costs, RR, expiry, drawdown and daily/ISO weekly budgets. The existing side_cap reason now denotes the loss limit. 006 and 026 tests cancel the newly approved reservation before probing the opposite side. |
| §5.3 lines 251–254 and 009 | Preserve the separate six-switch limit, five-minute intent window, confirmed close, independent target eligibility and 15-minute transfer versus 30-minute ordinary cooldown. A handover can be the seventh directional entry. The distinct Reverse Star setup ceiling also remains under the instruction to retain other controls. |
| §§5.1–5.2, D12, A08, validation/014-policy-regression/POLICY-REVIEW.md | Remove only six_entries_per_bot from four byte-identical selectors. Keep hunter, intelligence, sim4 flag propagation and 009 directional scoring unchanged. The v2 test replacement incorporates the 014 controls directly against pristine source. Do not stack 008 or 014. |
| 017 unified/coordinator.py, 021 hardening/settlement.py, 026 stress and 035 reconciliation | Reconciliation compares counts across books. Keep those invariants. A synthetic 017 target exit advances both ledgers from six to seven. 035 remains a separate candidate. No changes to historical reports, snapshots, 038 acceptance findings or gates. |

Baseline paper.py lines 255–269 has book-level loss checks and label-level re-entry logic. It does not implement the full WP04 net ledger. The older players.py variants count switch intents differently from 009 confirmed fills. These pre-existing differences remain. The selector alone cannot enforce all risk controls. The other three research variants were checked for selector identity, without running their complete simulators.

## Evidence and interpretation

The unchanged baseline passes 21/22. Missing hunter evidence fails test_valid and masks negative tests. Supplying eligible expansion evidence to the original fixture exposes daily, no_chase and premium (4/7 pass). The independent 014 patch yields 24/26 methods passing, with three failures across two methods. The runner checks these identities and prints the original tracebacks. The one sideless closed row proves neither exposure nor a realized loss. Candidate tests use named sides and retain a separate open-position rejection.

The revised tests require acceptance before mutations and compare complete rejection lists. Signed support of +2 alone passes. Signed opposition at −0.75 passes and −0.751 fails on both sides. A high-scoring continuation at 4 ATR5 passes and 4.01 loses hunter eligibility. These are existing branch boundaries. Prior 255 or absent history alone supplies no divergence veto and establishes no positive evidence of responsiveness. With favorable spot movement of 20 and ATR5 of 10, intelligence.quality accepts rising premium and flags flat or falling premium. Qualification rejects exactly premium_divergence. The 009 player still requires aligned premium evidence and limits directional travel.

## Offline reproduction

Run `bash validate.sh` here as a non-root user with Bash, GNU patch, coreutils, diffutils, Python 3 and the staged environment's Python dependencies including PyYAML. No downloads, secrets, orders or external data. The runner copies selected Python, YAML and evidence files into a private temporary directory, checks the historical failures separately, applies the single patch with zero fuzz, compares mirrors and runs synthetic tests. It checks staged file hashes against the pre-copy inventory before the final stress run, which uses only temporary copies. Temporary files are removed on exit.

Observed under UID 987. **106/106** passed across the eight new tests and config, risk, players, unified, hardening and reconciliation suites. **26/26** candidate baseline tests passed. **16/17** stress tests passed. **Expected overall exit 1** from the unchanged 026 test_cutoff_reconciliation assertion. At cutoff the coordinator blocks and marks unresolved while the risk holding remains OPEN instead of UNRESOLVED. This matches validation/026-risk-stress/RISK-STRESS.md and validation/035-risk-state-reconciliation/RISK-RECONCILIATION.md. No skip, expected-failure annotation or reconciliation substitution. Review each phase independently.

Eight sequential profitable synthetic fills per side and profile test real book transitions. Other tests seed counters for high-count, budget, switch and unified boundary cases. The player fixture uses its approval stub only for local coordinator behavior. Risk tests use LittleRat directly. No historical performance, full-session reachability of every seeded state, live execution or certification claim.

## Files

Workspace deliverables are POLICY-REVISION.md, policy-revision.patch, tests/test_policy_revision.py and validate.sh. No additional runtime module is needed. Exact patch targets follow.

```
inputs/research/golddigger-fast-model/code/selective.py
inputs/research/golddigger-risk-profiles/code/selective.py
inputs/research/golddigger-ten-player/code/selective.py
inputs/research/golddigger-v2-1m/code/selective.py
inputs/wp01-reviewed/config/aggressive.yaml
inputs/wp01-reviewed/config/balanced.yaml
inputs/wp01-reviewed/config/baseline.yaml
inputs/wp01-reviewed/config/conservative.yaml
validation/003-wp01-contracts/config/aggressive.yaml
validation/003-wp01-contracts/config/balanced.yaml
validation/003-wp01-contracts/config/baseline.yaml
validation/003-wp01-contracts/config/conservative.yaml
validation/003-wp01-contracts/tests/test_config.py
validation/006-wp04-risk/risk/little_rat.py
validation/009-strategy-players/players/coordinator.py
validation/009-strategy-players/tests/test_players_v2.py
validation/006-wp04-risk/tests/test_risk.py
validation/026-risk-stress/tests/test_risk_stress.py
inputs/research/golddigger-v2-1m/code/test_selective.py
```
