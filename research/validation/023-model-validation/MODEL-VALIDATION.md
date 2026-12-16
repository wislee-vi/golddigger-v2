# GD-005–011 · NIFTY direction research

**The 018 holdout has been seen.** Its 25 November–11 December 2026 outcomes were available before this design. In 018 the fidelity vote tied majority accuracy at five minutes, lost at 15, gained one correct call at 30 and always called range at 60 and 120. Any reuse, including repeated tuning, cannot supply independent validation. Here those dates enter only the descriptive comparison. Freeze the full procedure and collect new untouched sessions with verified availability before confirmation. No deployment, automatic promotion or orders.

## Design

The standard-library study reuses 018's hash checks, session parsing, label convention, fidelity kernel and temperature grid. The pinned local observed-index manifest and both snapshots passed digest, row, time, OHLC and alignment checks. Each series contains 25,945 minutes over 70 IST dates. VIX checks alignment only. Exclude 8 November (70 bars), leaving 69 complete 09:15–15:29 sessions. Missing whole dates, first publication times and historical revisions remain uncertain. This archive cannot certify point-in-time performance.

For each horizon h, start at 09:21 after six closed bars and advance h minutes. Compare the last close to the close h minutes later. Up/down require a fractional return strictly above/below ±√h times the population standard deviation of the last five minute returns. Otherwise score range. Windows require every minute through maturity within one session. Forward intervals can touch at endpoints. No labels cross partitions.

The first 56 complete dates precede 25 November. Expanding development folds score sessions 32–39, 40–47 and 48–55 (one-based). Train on the first 18, 26 or 34 sessions respectively. Then skip one session, tune on five, skip one, calibrate on five and skip one before scoring. Earlier scores can become later training history. For descriptive scoring use the same rule with 43 training sessions and 23 November as the last gap. JSON lists dates, counts and fold settings.

Features use up to 60 trailing within-session returns. With short and trailing dispersions s and v and ε = 0.00001, use log((s+ε)/(v+ε)), log(1+10000v), five-return sum divided by (v+ε), and zero-based bar index divided by 375. Relative dispersion directly describes how wide the range label is compared with recent variation. Standardize from training alone and clip to ±4.

* Majority uses training frequencies with one pseudocount per class.
* Multinomial logistic regression minimizes mean cross entropy with L2 penalties 0.1 or 0.01 (half squared norm, intercept exempt). Use 60 full gradient steps of size 0.6 from zero.
* Classical fidelity voting uses at most 128 evenly indexed training anchors. Multiply coordinate-wise squared cosines of angle differences, with angles 0.4 or 0.8 times atan(standardized value). Add one vote per class before normalization. Each anchor weight lies in [0,1].

Choose each setting by minimum inner mean natural log loss, breaking ties in listed order. Keep training weights fixed. Separately minimize calibration loss over temperatures 1, 1.5, 2, 4, 0.75 using normalized probability powers 1/T. Argmax ties favor up, down, range in order. Calibration cannot change the winning class. Range counts as directional abstention and remains scored. Balanced accuracy averages three recalls. Macro F1 equally weights class F1 scores. Brier sums three squared errors per decision. JSON includes actual-by-predicted matrices, support and directional coverage.

## Development results

Logistic improved log loss over majority in all 15 fold-by-horizon comparisons and had the lowest pooled Brier and log loss at each horizon. Much of the task is predicting whether moves exceed a volatility-dependent band. These scores alone do not demonstrate reliable direction. Logistic called direction just 20 times in 1,752 five-minute decisions and lost on both accuracy and balanced accuracy there. At 60 minutes it also lost raw accuracy to majority. Fidelity beat logistic on balanced accuracy at 5 and 60 minutes but lost on pooled log loss at every horizon.

Each cell lists majority / logistic / fidelity on the same 24 evaluation sessions.

|Minutes|N|Accuracy|Balanced accuracy|Log loss|Abstention|
|---:|---:|---|---|---|---|
|5|1752|.606 / .596 / .599|.333 / .329 / .335|.948 / .924 / .935|1 / .989 / .981|
|15|576|.576 / .602 / .585|.333 / .388 / .357|.990 / .930 / .963|1 / .938 / .972|
|30|288|.573 / .590 / .576|.333 / .365 / .343|1.017 / .931 / .989|1 / .951 / .990|
|60|144|.625 / .618 / .632|.333 / .342 / .349|.957 / .872 / .892|1 / .958 / .986|
|120|72|.583 / .597 / .583|.333 / .381 / .353|1.011 / .882 / .926|1 / .889 / .944|

Paired 95% percentile intervals resample whole session loss differences 2,000 times with replacement (seed 23). At 15 minutes logistic minus majority was −0.061 [−0.092, −0.028]. Fidelity minus logistic was +0.034 [+0.008, +0.058]. At 60 minutes the latter interval includes zero [−0.003, +0.040]. See JSON for all intervals. These conditional estimates assume independent sessions, omit refitting and selection uncertainty and have no multiple-comparison adjustment. Shared training histories, correlated horizons, few directional calls and regime changes limit inference.

## Previously seen dates · descriptive only

On 13 sessions logistic log loss was .913, .904, .935, .808 and .746 in increasing horizon order. Fidelity scored .941, .940, .975, .807 and .730. Its apparent reversals at 60 and 120 minutes both have paired intervals spanning zero. At 120 minutes both models made only five directional calls in 39 decisions and matched majority accuracy. The training schedule differs from 018. No economic, execution or quantum advantage follows.

## Reproduction and runtime

Run from this directory with Python 3 and the pinned files mounted at `/srv/gdv2-research/inputs/observed-index`.

```sh
python3 -B -m model_validation.study > MODEL-RESULTS.json
python3 -B -m unittest discover -s tests -v
```

The recorded run took 103.4 seconds wall time under shared load, including reading, training and scoring through summary generation. Development fold median prediction times ranged from 4.7–5.4 µs for majority, 9.8–21.2 µs for logistic and 91.5–231.3 µs for fidelity. They include standardization and temperature scaling, excluding feature construction and I/O. JSON includes p95 and combined fitting, selection and calibration times. Timing varies with load.
