# ML11 and ML12 · research only

Standalone synthetic capability checks under GD-004–013 and GD-015–019. Scope follows QUANTUM-ML.md, OPUS-BRIEF-extracted.txt §§10 and 17, and 028 QUANTUM-REVIEW.md. All computation is classical Python stdlib. No hardware quantum execution, advantage claim, production integration, certification, promotion or change to WP09 gates.

## Reproduce from the workspace root

```sh
python3 -B -m unittest discover -s tests -v
PYTHONPATH=tests python3 -B -c 'from test_ml_confidence_adaptation import *; f=fixture(); print([(k,m.scale,r) for k,(m,r) in guardian(f).items()]); print(adapt(f))'
```

First run had 7 passes and one failure in test_budget, AssertionError 13 != 0. Search returned (loss, mask) positionally into (mask, tuning_brier). Corrected the output mapping with named fields and checked both fields. Final run passed all 8 tests in 1.412 s. The scores below come from the corrected run. Repeating this fixture supplies no independent confirmation.

## Data contract and bounds

Row(as_of, x, matured, y) represents five synthetic fractional returns available at the indicated UTC epoch second, plus a later binary outcome. Fold(train, calibration, test, as_of) takes ordered tuples and an explicit observation cutoff. One observation per UTC day proxies a session. All labels must mature by the cutoff. Pre-purge inputs so every earlier outcome matures strictly more than 86400 seconds before the next partition starts. Violations raise ValueError. No automatic sorting or trimming. Pass an empty test tuple for development. Timestamp checks cannot establish feature provenance.

Each block has at most 128 rows. Training and calibration/tuning each need 20 rows and at least five per class or both APIs abstain with None. ML11 suppresses reports below 20 test rows. Thresholds are illustrative. Fixed atan(10000x) angles require no learned scaling. Only training rows become anchors. No Gram matrix or persistent cache. At most 65536 anchor comparisons across both ML11 arms and 2097152 across both ML12 searches. Memory grows linearly in rows plus search history. No measured peak RAM, latency stress or monetary cost estimate.

## ML11 · Confidence Guardian

guardian(fold) returns frozen models paired with test reports. predict(x, as_of=...) accepts no labels and requires the calibration embargo to have elapsed. decide returns None below 0.60 maximum probability. Both arms use unit class pseudocounts, identical anchors and eight temperatures selected by minimum calibration log loss with first-grid tie breaking. Fidelity uses the analytic squared overlap of five independent rotated states, product of squared cosines of angle differences. RBF uses exp of negative squared angular distance. Fidelity can alias extreme angles. Probability scoring clips endpoints at 1e-12. Reliability bins are equal width on positive class probability. Scores include abstained rows.

Fixture seed 71 generates 32 rows per partition with a noisy two-feature sign label. Both temperatures were 0.25, the grid floor.

|Arm|Test Brier|Natural log loss|Decision coverage|Reliability counts, low to high|
|---|---:|---:|---:|---|
|Fidelity|0.227170|0.653337|25/32|3,10,7,8,4|
|RBF|0.210670|0.601044|24/32|2,10,8,6,6|

RBF scored better on both losses. The highest fidelity bin averaged 0.909 predicted versus 0.750 observed in only four rows. The metrics command prints all bin counts, means and observed fractions. Small bins cannot establish calibration.

## ML12 · Adaptive learning

adapt(fold, seed=11, budget=24) proposes nonempty five-bit feature masks for manual review only. Bit zero selects the first coordinate. Both optimizers score identical training-anchor fidelity votes by uncalibrated tuning Brier on the middle block. ML12 never selects on test scores or feeds masks into ML11. Each uses a local unsigned 32-bit seed, four identical initial draws and 8–64 objective calls including repeats. Ties favor smaller masks. Random search samples uniformly with replacement. The quantum-inspired heuristic uses four ring-coupled replicas, single-bit proposals (empty moves redirect to full mask), increasing Hamming alignment penalty and cooling Metropolis acceptance. This is a classical heuristic with no physical simulation guarantee.

At 24 calls each, annealing selected mask 11 at 0.178454 tuning Brier. Random search did better with mask 19 at 0.172588. These are selection scores only. Absolute training-to-tuning prevalence shift was 0.09375, below the illustrative 0.20 alarm. A separate 0.25 shift triggered drift. This monitor misses conditional changes at stable prevalence. Every proposal remains manual_review_required. There is no application, approval, persistence or retraining mechanism.

## Evidence boundary

Tests cover malformed vectors, metrics, maturity, overlap, embargo, session order, caps, support, abstention, calibration sensitivity, test mutation isolation, counted budgets, reproducibility, drift and immutable review status. Real-market ML11 and ML12 validation remains blocked pending validated vintages, exact-contract provenance, causal outcome windows and costs, independent walk-forward evidence and untouched forward data. Previously seen archives remain development-only. No net expectancy, risk, execution, operational or forward paper gates assessed. All §17 release requirements remain in force.
