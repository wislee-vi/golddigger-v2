# ML05 and ML06 | Synthetic shadow research only

Scope follows QUANTUM-ML.md, OPUS-BRIEF-extracted.txt §§10 and 17, and 028 QUANTUM-REVIEW.md. Standalone Python standard library. No external calls, sampling, credentials, orders, recommendations, hardware quantum execution, advantage claim, certification or promotion. Other ML IDs were outside this package. WP09 and release gates remain blocked.

## ML05 | Entry meta-label

Call fit_entry(candidates, outcomes, calibration_start=..., as_of=...) on a predeclared cohort. Candidate carries an immutable key, decision time, latest feature and eligibility availability, explicit eligibility and five causal numeric features. Outcome joins by key with resolution flag, maturity time, gross and total nonnegative fees in integer ticks. Missing outcomes can be omitted. A resolved positive requires gross strictly above fees. Break-even is negative. No sorting by results, picking a winner within a session or imputing unresolved outcomes. Invalid records raise ValueError. The caller must preserve the original cohort, frozen eligibility and truthful timestamps. The interface cannot detect hidden future-derived features or selective omissions.

Use UTC Unix seconds and UTC days as synthetic sessions. Before each midnight boundary, require maturity strictly before boundary minus embargo (default 86,400 seconds). Purge crossing windows without reassigning them. Training precedes calibration_start, calibration precedes as_of, and test starts at as_of. Advance both cutoffs for expanding folds. One fixed development fold was measured. At least eight training and four calibration days and both classes in each are illustrative minima, otherwise return None. EntryPair.predict(candidate, as_of=decision) takes no label and returns fidelity and logistic probabilities in that order, or None for exclusion.

Training means and population scales (unit fallback for constants) precede atan compression. The challenger uses the analytic squared overlap of five independent Ry rotations, checked against 32 real amplitudes. Extreme angles can alias. Kernel logistic descent updates coefficients along the residual expansion in the kernel space. Linear logistic descent uses the same angles. Both use the same rows, labels, 64 full steps at 0.5 with 0.01 weight regularization, then 32 intercept-only calibration steps at 1. No tuning or persistent cache. Equal iteration budgets have different compute costs. At most 128 candidates and 128 outcomes per call, at most 16,384 within-fold kernel entries, quadratic kernel work per step versus linear for fixed-width logistic.

The fixture uses day-index residues and a constant. Alternating gross 1 and 3 with fee 1 makes the first feature directly informative. Days 0–14 train, 16–22 calibrate, 24–31 test. Days 15 and 23 are embargoed. Both covered 8/8 and classified 8/8 correctly at 0.5.

|Model|Brier|Mean natural log loss|
|---|---:|---:|
|ML05 fidelity|0.115007|0.406275|
|Logistic|0.005412|0.073979|

The challenger scored worse on both probability metrics. These contrived development checks establish neither calibration reliability nor independent predictive evidence. Tests perturb future outcomes and features, isolate calibration from fitted weights, check session counts, cutoff equality, purging, unresolved and excluded rows, fees, input bounds and prediction timing.

## ML06 | Strike objective

Pass one synthetic snapshot to encode, solve or enumerate_exact with explicit as_of. Contract identifies symbol, expiry, strike, CE/PE and lot. Availability covers all estimates and the eligibility mask. Reject duplicates, expired or malformed contracts and future snapshots. Gross is a causal synthetic estimate. Subtract total fees, full spread and a nonnegative risk reserve once in ticks per lot. Scores are bounded by ±1,000,000. No pricing or risk estimation is inferred.

With flat at bit zero, minimize P(sum x − 1)² − s·x + P sum(excluded bits), where P = 1 + sum absolute scores. Each violation costs at least one tick after all possible gains. Flat costs zero. Qubo.energy evaluates expanded coefficients. Ascending mask search covers at most 8,192 masks for 12 contracts plus flat. Direct enumeration scans at most 13 choices with the same inputs and first-maximum tie rule. Both return only diagnostic (index, score). Flat wins zero ties. solve checks eligibility, cardinality, energy and direct parity. Direct enumeration is cheaper.

All 125 score triples from −2 through 2 crossed with eight eligibility masks agreed (1,000/1,000, zero objective gap). Tests also cover all energies on a mixed snapshot, empty, negative, tied and maximum-size sets, invalid fields and bounds.

## Reproduction and evidence limits

Run from workspace root. Initial nine tests passed. After adding the session minimum check, ten passed in 0.492 s with no failures.

```sh
python3 -B -m unittest discover -s tests -v
PYTHONPATH=tests python3 -B - <<'PY'
from test_ml_entry_strike import *
import resource, time
start=time.perf_counter()
print(metrics(),time.perf_counter()-start)
start=time.perf_counter()
print(solve([contract(i,i) for i in range(12)],as_of=100),time.perf_counter()-start)
print(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
PY
```

One local run measured 7.56 ms for the paired fixture including fit and scoring, 87.47 ms for maximum-size solve including validation and parity, and 15,232 KiB peak process RSS including imports. Timing varies. No latency or memory guarantee.

Both IDs remain empirically blocked. No market observations or previously seen holdout used. Required evidence includes complete timestamped baseline decisions and rejections, exact contract and quote provenance, expiry and lot history, validated option paths, fixed barriers and ambiguity handling, realistic costs and exposure, frozen causal replay, independent forward sessions and untouched evaluation. Stateful net expectancy, risk, uncertainty, execution stress, reconciliation and operational gates remain untested. No champion change.
