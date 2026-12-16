# ML09 and ML10 | Offline synthetic research only

Scope follows QUANTUM-ML.md, OPUS-BRIEF-extracted.txt §§10 and 17 and the 028 quantum math review. Only these two later-stage capabilities were exercised. No other ML IDs evaluated here. WP09, release gates and model status remain unchanged.

## Interface and chronology

Use Observation with UTC minutes since epoch, one synthetic observation per UTC day in increasing order. Supply five causal numeric features and their latest availability, decision as_of, observed minutes (1–120), event flag, and matured time when all attached evidence including any adjudication was known. False means right-censored. Unknown reviews are explicit. net_r is audit-only. Timestamp checks cannot authenticate feature contents or source vintages.

Call partition(rows, calibration=..., test=..., as_of=..., embargo=30) with day boundaries for the first two cuts. It assigns by decision time and excludes records whose maturity reaches or crosses the next cut minus the embargo in minutes, including the final evaluation cutoff. Default gap is one minute. Repeat with later cuts for expanding folds. Pass only the returned training tuple to fit_duration or fit_mistakes with cutoff equal to calibration start. Direct fits enforce maturity but rely on callers to apply the split and embargo. Each returns a frozen challenger and comparator pair. Call each model's predict(x, available=..., as_of=...) without labels. Invalid inputs raise ValueError. None signals abstention for fewer than four training sessions, missing evaluation partitions, insufficient weighted support or failed clustering as applicable. These small thresholds test mechanics only.

Both methods use training ranges to map features to atan((x−min)/range), ignoring constant coordinates. The classical CPU simulator expands five independent Ry rotations of twice these angles to 32 real amplitudes. Fidelity is squared overlap. No entanglement, sampling, hardware or advantage claim. Extreme out-of-range inputs may alias. No shared cache or external dependencies.

## Tested capabilities

* ML09 uses query-specific fidelity weights versus unit-weight Kaplan–Meier on identical records. Weights at or below 1e−12 are omitted and at least four retained records are required. At each observed minute multiply survival by one minus weighted events divided by weighted risk. Tied censors remain at risk through that minute. Read the curve as right-continuous through last support only. No terminal event is imposed and no exit is issued. Independent censoring remains an assumption. Small late risk sets and unequal weights can yield unstable estimates.
* ML10 minimizes within-cluster sums of distances by alternating nearest assignment and medoid updates. Compare projector distance sqrt(2(1−fidelity)) with Euclidean angle distance. Both use seed 109, one initialization, k=2 by default (2–8), and 16 passes maximum. First minimum wins. Empty groups take the farthest uncovered row. Infeasible or unconverged pairs abstain. Local optima are possible. Counts follow TAXONOMY order in models.py. Only after clustering does a unique plurality of known adjudications describe each cluster. Ties and absent reviews yield unknown. Neither loss nor verdict enters distance fitting. No rule changes.
* Both pairs share rows, raw features, observation windows and sample ceilings. No cost model, trading simulation or tuning. At most 128 rows per input. ML09 scans at most 120 follow-up times over 128 rows per query. Each ML10 fit uses at most 16,384 matrix entries with quadratic storage and quadratic work per update. No persistent matrix. No production latency or peak RAM benchmark.

## Reproduction

Run from the workspace root with Python standard library only.

```
python3 -B -m unittest discover -s tests -v
```

Both runs passed 8 tests with zero failures (0.018 s and 0.014 s locally). Tests cover overlap arithmetic, maturity purge and embargo, future perturbations, invalid times and features, sample limits, tied censoring, all-censored tails, monotonicity, duplicate centers, impossible clusters, unknown and tied reviews, loss isolation and matched predictions.

test_metrics uses 24 generated days with 12 training, 4 reserved calibration and 8 test rows. No calibration or parameter selection performed. Five identical binary coordinates encode alternating groups. One group has events at minute 2, the other has observation through minute 6 with some censoring. All minute-2 statuses are known. Both review categories are determined by the same grouping.

|Synthetic test measure|Fidelity|Classical|
|---|---:|---:|
|ML09 survival Brier at minute 2|0.00091827|0.25000000|
|ML10 agreement with fixture adjudication|8/8|8/8|
|Predictions per model|8/8|8/8|

The pooled baseline cannot condition on the constructed groups. ML10 tied. These reproducible arithmetic checks provide no independent market evidence.

## Blocked

ML09 needs validated exact-contract paths, duration definitions and censoring provenance. ML10 needs separately adjudicated investigations and credible unknown handling on real cohorts. Both require execution and data prerequisites, verified point-in-time availability, expiry/strike/lot identity, cost and risk accounting, frozen causal predictions, walk-forward uncertainty and calibration evaluation and untouched forward evidence. No prior holdout was used. No real data, network, credentials, orders, production integration, certification or milestone promotion.
