# ML03 Big Bear and ML04 Reversal Star

Research only. GD-004 through GD-013 and GD-015 through GD-019 scope.
Inputs reviewed were QUANTUM-ML.md, OPUS-BRIEF-extracted.txt §§10 and 17,
and 028 QUANTUM-REVIEW.md. This standalone package tests two previously
deferred or blocked capabilities on synthetic inputs. No other ML IDs evaluated.

## Interface and time contract

Call `fit_pair("ML03", windows, labels, calibration_start=32*1440, test_start=48*1440)`
or use ML04. The tuple contains challenger first and comparator second.
Use one task-specific label table per fit. Window(as_of, history) takes a tuple
of five (availability minute, fractional return) pairs ending at as_of.
Times are integer UTC minutes. One UTC day represents one synthetic session.
Label(as_of, matured, value) links the decision to a binary outcome and its
first fully known time, including any reporting delay. Inputs must truthfully
encode availability. Content, vintages and actual session calendars cannot
be verified here.

Use ordered development days strictly before test_start. Training precedes
calibration_start. Calibration ends before test_start. Both boundaries are
midnight. Purge each partition where maturity plus embargo (default 30
minutes) reaches or crosses its end. Missing labels and incomplete histories
are excluded. Require both classes and at least 20 training and 8 calibration
sessions after filtering. These are illustrative minima. Test windows remain
external and their labels are for later scoring only.

`model.predict(window)` returns Confirmation(as_of, probability, confirmed).
False means abstain. Missing history, pre-test queries and insufficient fits
return no probability. Otherwise a positive calibration slope and probability
at least 0.65 are required for confirmation. ML04 also requires observed
change. There is no negative action, handover, opposite entry or policy path.

## Matched methods and limits

Both use training-only per-lag mean and population standard deviation
(floor 0.0001), then atan of standardized returns. This adapts the review's
fixed basis-point scaling. Five independent Ry(2θ) rotations give 32 real
amplitudes on CPU. Squared overlap is fidelity. No entanglement, sampling,
hardware or advantage claim. Saturation can alias extremes.

* ML03 compares fidelity with exp(−squared Euclidean angle distance).
* ML04 adds a shared one-sided CUSUM to fidelity or a linear angle kernel.
  Reset at each window. Require negative summed standardized first two
  returns, then accumulate the last three with positive increments capped
  at 4 before subtracting 0.25 drift and flooring the running sum at zero.
  Divide by three for the extra linear feature. Confirm only at or above
  0.5 at the current timestamp. This detects an upward shift after weakness,
  with no backdating or claim to detect every reversal.

Both arms use identical sessions, outcome definitions, zero simulated costs,
32 cyclic dual coordinate sweeps for soft-margin hinge loss with C=1 and
regularized bias (constant kernel addition), then 128 monotone logistic
calibration steps on disjoint scores. No convergence guarantee or tuning.
At most 128 development windows and labels each, five points per prediction,
at most 16,384 Gram entries local to one fit, no persistent cache.
Quadratic training storage and work per sweep, linear prediction in training
count. Equal iteration budgets do not imply equal CPU time.

## Synthetic regression evidence

Run from workspace root with `python3 -B -m unittest discover -s tests -v`.
First run had 6 passes and one failure in test_shifted_test_sessions at
original line 62, AssertionError on 0 < n < 24. ML03 fidelity confirmed
zero. Both ML03 arms had zero coverage on inspection. Preserved this negative
result as a regression expectation and added a separate familiar-pattern
replay check. No fixture, model or threshold tuning. Final run passed 8/8
in 1.379 s including maturity, embargo equality, missing data, invalid inputs,
calibration isolation, overlap arithmetic, determinism and causal change.
These inspected fixtures are development checks only.

32 training, 16 calibration and 24 shifted test days per task. Alternating
down/up or reversal patterns have deterministic jitter, label inversion
every 13th index and a +0.0008 test return offset. Synthetic outcomes mature
after 20 minutes for bear and 10 for reversal. Scores cover all test days,
including abstentions. Hits count positive labels among confirmations.

|ID and kernel|Brier|Natural log loss|Confirmed|Hits|Mean query µs|
|---|---:|---:|---:|---:|---:|
|ML03 fidelity|0.201624|0.571391|0/24|0|412.5|
|ML03 RBF|0.192360|0.552501|0/24|0|198.5|
|ML04 mapped CUSUM|0.117448|0.381308|10/24|9|497.6|
|ML04 linear CUSUM|0.080653|0.295934|10/24|9|188.3|

Both classical comparators scored better and ran faster here. Pair fits took
90.9 and 97.7 ms respectively. Process peak RSS was 16,256 KiB including
imports. Single local measurements, no deployment latency or cost inference.
Reproduce the measurement procedure with

```sh
PYTHONPATH=tests python3 -B - <<'PY'
from test_ml_bear_handover import *
import time, resource
for task in TASKS:
    d = data(task)
    q = fixture(task, 49)[0]
    start = time.perf_counter()
    pair = fit(task, *d)
    print(task, 'pair ms', 1000*(time.perf_counter()-start))
    for m in pair:
        start = time.perf_counter()
        for _ in range(1000):
            m.predict(q)
        print(m.kind, 'us', 1000*(time.perf_counter()-start))
print('peak KiB', resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
PY
```

## Blocked

Real ML03 barrier outcomes and ML04 independently qualified reversal labels
remain unavailable. Separate exit and opposite-entry outcomes would be
required. No verified exact-contract provenance, quote or fill reconstruction,
costs, ambiguity handling, vintage audit, walk-forward uncertainty, reliability
study, stateful net expectancy, risk evidence or untouched forward sample.
No previously seen market holdout used. WP09 and §17 release gates remain
unresolved, including forward paper evidence and operational checks. No
certification, promotion, execution integration or external service use.
