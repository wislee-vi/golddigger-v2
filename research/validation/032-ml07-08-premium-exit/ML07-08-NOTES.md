# ML07 and ML08 synthetic research only

Scope follows QUANTUM-ML, OPUS brief §§10 and 17 and the 028 math review. Both paired estimators were tested on generated arithmetic fixtures only. All other ML IDs are outside this package. No market evidence, hardware, advantage claim, certification, promotion, orders or stop changes.

## Interface and assumptions

Use fit(xs, ys, calibration=..., test=..., as_of=test) on pre-test records only. Supply parallel Snapshot and Label sequences. Each frozen model's predict(snapshot, as_of=snapshot.as_of) returns a future premium and (lower, median, upper) giveback in premium units. evaluate uses a later explicit scoring cutoff and reports both models. None means abstention. Invalid partition configuration, ordering or size raises ValueError. UTC midnight boundaries and one synthetic observation per UTC date simplify session grouping. Inputs assert availability of all features by decision time, decimal IV, spot and strike in common ticks, and an observed running premium peak. Identity includes venue, underlying, instrument, expiry instant, strike, side and lot. Labels match identity and origin, end exactly 15 minutes later before or at expiry and mature at or after that end. Synthetic identity equality cannot authenticate a source or establish vintage.

At most 128 rows, minimum 20 train, 9 calibration and 5 scoring sessions. Earlier folds drop outcomes maturing at or beyond the next boundary minus one hour, including overlap and reporting delay. Training means and half-ranges with a small floor and clipping to ±3 are frozen. No random draws, tuning, cache, external services or external spend. Both arms share rows, five features, targets, solver budgets and calibration procedure.

* ML07 uses centered premium kernel ridge with squared product-state overlap for five independent Ry rotations with angles twice atan(z), versus Gaussian RBF on scaled z. Analytic CPU evaluation avoids statevector storage. Regularization 0.05 and guarded Cholesky bound singularity risk. O(n³) fit and O(n²) storage. Output is a nonnegative price estimate. No bid, ask, liquidity or executable fill inference.
* ML08 models max(0, observed peak minus future premium) for a fixed hold horizon. This proxy excludes intervening peaks and alternative exit actions. Compare analytic X, Z and neighboring ZZ expectations against linear scaled features. Both include intercepts, normalize by training maximum with floor one and retain the best training pinball iterate over 256 full batches per quantile at 0.1, 0.5 and 0.9. Parameter counts differ. Clip negative predictions and sort crossings. Expand endpoints by the nonnegative calibration miss at rank ceil(0.8(n+1)), flooring the lower endpoint at zero. The median stays fixed. Coverage is descriptive given temporal dependence.

## Reproduction

    python3 -B -m unittest discover -s tests -v
    PYTHONPATH=tests python3 -B -c 'from test_ml_premium_exit import fixture,run; import time,resource; t=time.process_time();print(run(*fixture()));print(time.process_time()-t,resource.getrusage(0).ru_maxrss)'

Seven tests passed with zero failures. One paired evaluation used 0.192 CPU seconds and 16,128 KiB process peak RSS on this host. These are observations, not runtime guarantees. Synthetic train/calibration/test counts were 30/12/12.

|Arm|ML07 MAE|ML08 mean raw pinball|Raw coverage|Padding|Calibrated coverage|Mean calibrated width|
|---|---:|---:|---:|---:|---:|---:|
|Classical|3.7142|0.5610|9/12|0.6849|12/12|6.8680|
|Inspired|3.3168|0.6608|6/12|2.9017|12/12|7.1448|

The inspired arm had lower synthetic price error but worse pinball loss and wider calibrated intervals. Twelve covered points cannot establish reliable 80% coverage. The fixture is reusable development data only.

## Blocked

WP09 and release gates remain closed. Real validation requires independently verified exact option histories, IV and availability provenance, action-specific paths with ambiguity handling, stateful matched costs and execution, rolling purged evaluation, session uncertainty, untouched forward evidence and operational reviews. No prior inspected archive was used. No net expectancy, risk, fill, forward paper or deployment result follows.
