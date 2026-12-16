# ML01 and ML02 | synthetic research only

Scope follows QUANTUM-ML.md, OPUS-BRIEF §§10 and 17 and review 028. Standalone capability checks only. WP09, empirical validation and all release decisions remain gated. No hardware, external services, market records, order paths, promotion or advantage claim.

## Interface and data boundary

Call `fit_pair(task, snapshots, outcomes, calibration=400, test=600, as_of=810, embargo=2)` with the fixture's integer ticks or equivalent explicit boundaries. Returns two immutable fitted models in challenger/comparator order and the eligible test pairs. Use `model.predict(snapshot)` for a class or `unknown`. Inspect scale, mapped training vectors, class indices, params and threshold on each model. The offline harness validates both tables and separates test rows before fitting. Prediction takes no outcome.

Supply one Snapshot per strictly increasing session ID, with decision tick and six ordered (availability tick, positive close) tuples through decision time. Caller supplies consecutive observations and trustworthy session IDs. Features are five- and three-step fractional moves, signed path efficiency, population volatility of five fractional moves and drawdown from the window high. Training means and population deviations (floor 1e-10) produce five angles via 0.75 tanh(z). Each independent Ry(2θ) contributes cos² of the angle difference to fidelity. Limiting the angle span to 1.5 radians avoids the periodic reversal described in 028. The explicit statevector is a test oracle only.

Separate aligned Outcome rows join on decision tick. Maturity must follow decision and include all outcome and publication delays. Unresolved rows past the observation cutoff and unknown labels are excluded. Decision times split at calibration and test starts, inclusive on the right. Earlier rows require maturity plus positive embargo strictly before the next boundary. One decision per session prevents session splitting. Prediction rejects earlier ticks and reused calibration or training sessions by abstaining. This single fixed fold has no hyperparameter search.

## Model choices and limits

- ML01 uses class-mean fidelity votes for down/range/up versus inverse-frequency weighted multinomial logistic regression with intercept, step 0.4 and L2 coefficient 0.01 on slopes. The votes directly retain training anchors.
- ML02 uses no/yes labels. Both SVCs maximize sum(alpha) minus half the signed quadratic form with caps n/(2 class count), signed coefficients beta = y alpha and sum(beta) = 0. Pair updates optimize along the feasible interval, including flat curvature. Bias uses the midpoint of KKT bounds. Params store beta and bias. RBF uses exp(−squared Euclidean angle distance). The sweep cap allows approximate solutions with no convergence guarantee.
- Both sides share rows, features, labels, class balancing, calibration rule, zero tuning trials and a ceiling of 40 optimization passes. Votes need no iterative fitting. Work per pass and elapsed time differ. Up to 128 total rows, 16,384 Gram entries per solver, 8,128 pairs per sweep and at most 128 score updates per pair. Gram storage is local to one fit. No persistent cache, sampling or seed.
- Experimental minimums are three training and two calibration examples per class. Require a correct non-tied calibration example for every class. Otherwise abstain throughout. Threshold is sorted correct gap at zero-based index floor(count/4), excluding gaps ≤1e-8. Gap means top-two score difference or absolute SVC margin. This is a rejection heuristic without calibrated probabilities or a distribution-shift guarantee.

## Executed checks

`python3 -B -m unittest discover -s tests -v` passed 8 tests initially and 9 after adding degeneracy and label reversal checks (1.596 s final run). No failures. Tests include 16 ordered statevector comparisons, kernel bounds, symmetry and sample quadratic forms, feasible dual coefficients and positive objective, duplicate inputs, invalid timestamps, embargo equality, immature and unknown exclusions, low support, test perturbation, calibration isolation and deterministic refitting.

The 80 synthetic sessions cycle falling, near-flat, rising and near-flat templates with alternating perturbations. ML02 yes is assigned to the rising template. Labels encode fixture membership by construction. Reversing labels reverses the checked predictions. No inference about future direction follows. Train/calibration/test counts were 39/20/21.

|ID|Method|Covered / 21|Correct among covered|Abstained|Mean µs per prediction|
|---|---|---:|---:|---:|---:|
|ML01|Fidelity|16|16|5|199|
|ML01|Logistic|21|21|0|31|
|ML02|Fidelity|21|21|0|206|
|ML02|RBF|20|20|1|3349|

ML01 fidelity covered fewer cases than logistic. The small constructed fixture cannot rank models. One noisy local timing run measured pair fits of 88.7 and 100.2 ms respectively and process peak RSS of 15,616 KiB including Python and tests. No execution costs modeled. Reproduce timing from the workspace root with

```sh
PYTHONPATH=tests python3 -B - <<'PY'
from test_ml_regime_bull import fixture, fit_pair, CUTS
import resource, time
for task in ("ML01","ML02"):
    data = fixture(task)
    start = time.perf_counter()
    a,b,test = fit_pair(task,*data,**CUTS)
    print(task,(time.perf_counter()-start)*1000)
    for m in (a,b):
        start = time.perf_counter()
        for s,_ in test:
            m.predict(s)
        print(m.method,(time.perf_counter()-start)*1e6/len(test))
print(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
PY
```

## Blocked evidence

ML01 needs independently defined regime labels and vintage-verified underlying observations. ML02 needs qualified and rejected cohorts, exact-contract expiry, strike, lot and quote provenance, fixed barriers and horizon, intrabar ambiguity rules and net costs. Neither has independent walk-forward evidence, untouched forward sessions, probability reliability, session uncertainty, risk or stateful net expectancy results. Previously inspected history cannot confirm either model. Forward paper, operational and approval gates remain open. ML03–ML12 are outside this package. No certification or milestone change.
