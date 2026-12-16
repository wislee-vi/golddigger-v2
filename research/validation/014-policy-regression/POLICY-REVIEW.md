# Selective policy regression review

**G01 remains NOT_MET. No certification or gate advancement.** The proposal changes only test_selective.py. It applies independently to the original code copy, without stacking 008. No runtime change is justified by these discrepancies.

Run `./reproduce.sh` here with Bash, Python 3, GNU patch and sha256sum. It verifies the 16 source files against the staged inventory before and after, runs in a disposable directory and propagates the final suite status. **Expected exit 1** while disputes remain. Only synthetic unit inputs were used.

| Local copy | Observed result |
|---|---|
| Original discovery | 21/22 passed. test_valid lacked hunter evidence. |
| validation/008-core-integration/BASELINE-FIX.patch alone | 22/22 passed. Missing hunter returned exactly (False, ['no_hunter_signal']), eligible CE expansion passed, explicit ineligibility failed qualification. |
| Original with shared eligible CE expansion | 4/7 selective tests passed. Daily, no_chase and premium failed. |
| policy-regression.patch alone | 26 methods, 24 passed. Three failures across two methods, including both premium subtests. |

The staged INTEGRATION-NOTES.md diagnosis reproduced. The plan exists and clears net RR 2. Missing hunter vetoed every original negative fixture and bypassed the expansion condition entirely. The new setup requires a clean acceptance before mutation. Exact rejection lists isolate trend, decay, freshness, eligibility, exposure, count, opposed distance and divergence. Direct probes on the shared fixture returned (True, []) for the control, the sideless closed row, CE +2, prior 255 and prior None separately. The original 255 assertion stopped execution before None.

## Authority and disposition

Sources below are relative to /srv/gdv2-research. Brief line numbers refer to inputs/OPUS-BRIEF-extracted.txt. The four inputs/wp01-reviewed/config profiles match validation/003-wp01-contracts/config. The WP05/06 implementation in validation/009-strategy-players is candidate evidence only.

**Daily count — correct the test.** Brief §7.1 lines 388–390 and all four profiles allow up to six CE and six PE entries per day, including handovers, with one open position. A blanket stop after one close conflicts with that allowance. The original row also lacks side, outcome and exit time. It cannot establish a directional count, two realized net losses or a cooldown. No malformed-ledger acceptance rule follows. The replacement uses a named side, allows one and five closed entries, excludes opposite-side and other-date rows, counts a sixth marked handover and blocks the seventh for both sides. A separate opposite-side open record blocks immediately. These are isolated qualifier checks. Brief §7.2 and WP01 retain two losses per side and distinct 30/15 minute ordinary/handover cooldowns. Candidate players/coordinator.py tracks fills and net losses. Baseline paper.py has separate book and label checks. Their equivalence and ledger validation remain unverified.

**Chase — open.** Brief lines 235–237 and D12 line 376 call for contextual anti-chase without defining a CE +2 proxy-distance veto. Baseline selective.py checks opposition below signed −0.75 for ordinary setups, with a separate Reverse Star threshold. Both ordinary directions are tested at equality and just beyond. Baseline hunter.signal_v2 measures directional travel from an extreme in ATR5 units. The test keeps continuation and sufficient score at 4 and 4.01 and checks eligibility through qualification. Candidate players/directional.py also separates move <=4 from signed proxy support. Neither measure equates to vwap_dist_atr15. Keep the +2 assertion red pending approved metric, threshold, route exceptions and enforcement layer.

**Premium — open.** Brief lines 235–244 and A08 favor responsive relative premium. Neither brief nor profiles define a strict one-step increase or missing-history veto. selective.qualify ignores previous_premium but rejects premium_divergence. Baseline sim4.py lines 546–547 supplies intelligence.quality flags. With favorable spot movement of 20 and ATR5 of 10, the test verifies rising premium passes and flat or falling premium produces the exact veto. Missing history cannot establish responsiveness. Candidate directional.py requires aligned premium evidence, which does not define a raw prior-price comparison. Keep both direct assertions red pending approval of the comparison window, required context, missing-data treatment and responsible layer.

Existing branch thresholds are characterization checks only. No candidate threshold was promoted. No network, production, credentials or order paths were used.
