# Quantum-inspired mathematics review

Offline synthetic checks only. Run `python3 -B -m unittest discover -s tests -v` from the workspace root. Five tests passed. The standard-library calculations use fixed inputs and deterministic tie rules with no sampling or random seed. No market files, network, hardware quantum processor, orders, policy changes or model promotion. WP09 remains gated.

## Matched arithmetic checks

**Similarity.** Following 007 and 010 and the angle convention in 018, map five fractional returns to θ = atan(10,000r) componentwise. The squared overlap is the product of cos²(θᵢ−φᵢ). This is a classical quantum-inspired kernel. A separate classical CPU simulation expands the five independent Ry(2θ) rotations into 32 real amplitudes. The squared dot product agrees on all 16 ordered fixture pairs in `test_overlap`. There is no entanglement, shot noise or quantum execution. Periodicity can make opposite extreme returns look similar.

In `test_votes`, one anchor each at +1, −1 and 0 basis points repeated over five coordinates represents up, down and range. Querying the positive anchor gives up weights after smoothing and normalization of 0.496124 for fidelity and 0.494344 for exp(−||θ−φ||²). Both rank up first and fall below 010's illustrative 0.60 threshold. Each uses one pseudocount per class. This repeated-anchor check measures arithmetic only. Similarity is not calibrated probability. Votes scan at most 128 anchors per query. A full Gram matrix would scale quadratically. No fitted transforms or cache.

**Discrete choice.** Index zero is flat, followed by up to 12 prequalified synthetic alternatives with net integer scores bounded by ±1,000,000 ticks. Direct enumeration takes the first maximum. Independently minimize
`P(Σx−1)² − Σsᵢxᵢ` over binary masks, where P = 1 + Σ|sᵢ|. Every infeasible mask costs at least one and flat costs zero. Ascending masks resolve feasible ties identically. Exhaustive search checks at most 8,192 masks against at most 13 direct choices. Both agree on all 125 triples from −2 through 2 in `test_exact`.

Classical first-improvement search starts empty, scans candidates before flat and allows at most 32 passes. For [2, 7, −1] it takes 2 and loses 5 ticks versus both exact methods. The penalty traps single-bit moves once feasible, even on a losing first choice. This deliberately weak solver illustrates why encoding correctness cannot establish optimizer quality. Direct enumeration is simpler here. No annealer, eligibility engine or strike recommendation.

**Downside.** In `test_stress`, ten equally weighted synthetic sessions have gross outcomes −9, −3 and eight +3s. Fixed risk is 2 units. The exact empirical baseline sorts losses (cost − gross)/risk. VaR is the last loss included in the worst 15% mass. CVaR averages that mass with fractional boundary weight, so the base case gives (5 + 0.5 × 2)/1.5 = 4. Positive tail values denote losses.

|Case|Mean net R|Loss frequency|VaR in R|CVaR in R|
|---|---:|---:|---:|---:|
|Flat, zero cost|0|0|0|0|
|Cost 1|0.10|0.20|2|4|
|Cost 2|−0.40|0.20|2.5|4.5|

Default 5% CVaR is 5 at cost 1. A constant cost shift preserves population variance. The illustrative diagnostic abstains below ten sessions, at nonpositive mean or if even one net outcome is nonpositive. This conservative worst-case check supplies no statistical confidence guarantee or action permission. Up to 256 resolved outcomes only. Missing values fail validation. No path ordering, ambiguous barriers, quote reconstruction, session resampling, feasibility decisions or real capital assumptions.

## ML01–ML12 traceability

Tested means only the named synthetic component passed. Blocked identifies missing evidence or dependencies. Deferred work was outside this arithmetic review.

|ID|Status|Evidence or remaining prerequisite|
|---|---|---|
|ML01 regime|Tested|Fidelity classifier arithmetic in test_overlap and test_votes using directional proxies. Regime labels remain unvalidated.|
|ML02 bull|Deferred|Up vote only. Kernel SVC and matched bull labels outstanding.|
|ML03 bear|Deferred|Down vote only. Kernel SVC and matched bear labels outstanding.|
|ML04 handover|Blocked|Causal change-point labels and independent handover qualification missing.|
|ML05 entry|Blocked|No eligible entry cohort or matured net meta-labels.|
|ML06 strike|Tested|test_exact compares one-hot QUBO and direct enumeration. No contract evidence.|
|ML07 premium|Blocked|Kernel regression needs validated exact-contract premiums.|
|ML08 exit|Blocked|No action-specific exit paths for feature-map quantile regression. Empirical tails alone are insufficient.|
|ML09 duration|Blocked|Survival modeling needs durations and censoring records.|
|ML10 mistakes|Deferred|Kernel clustering and adjudicated error cohorts outstanding.|
|ML11 confidence|Blocked|No independent earlier calibration fold or frozen held-out predictions.|
|ML12 adaptation|Deferred|Single-bit search does not test annealing or equal-budget adaptation.|

## Evidence boundary

Reviewed QUANTUM-ML.md, WHAT-IF-MATHEMATICS.md and staged 007 RESEARCH, 010 ADVANCED-NOTES and 018 INDEX-EVALUATION. The 018 retrospective underlying study reported mixed results and lacked original vintage evidence. Its results are separate from these fixtures.

Any later evaluation needs validated availability and matured labels, separate underlying and contract histories, purged chronological folds with embargo, training-only fitting, earlier calibration and an untouched holdout. Match sessions, features, costs and budgets against classical baselines including logistic and boosting where appropriate. Measure coverage, reliability, Brier and log loss, session uncertainty, net risk, latency, RAM and cost. Freeze causal outputs for replay. None of those operational or predictive gates were evaluated here. No quantum advantage or champion change is supported.
