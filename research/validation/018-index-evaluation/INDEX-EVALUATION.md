# NIFTY direction | retrospective diagnostic

**No consistent directional improvement.** The training majority called range throughout. At five minutes the challenger matched accuracy while making 23 directional calls in 949 decisions. At 15 minutes it lost 1.60 percentage points. Its 30-minute gain was one correct decision in 156. Both models always called range at 60 and 120 minutes. The lower 120-minute challenger Brier and log loss reflect probability changes on just 39 observations. They do not establish useful directional forecasts.

Original publication times and revision vintages are unavailable. This is not certified point-in-time evidence, option P&L, evidence of quantum advantage or a basis for deployment. Archive revisions could affect even historically closed bars. No option data, trading simulation, costs or execution assumptions enter these scores.

## Held-out results

Counts are train / calibration / test. Accuracy, balanced accuracy, abstention and coverage are fractions. The final column measures median / p95 microseconds for one probability prediction including temperature scaling, excluding features, training and I/O.

|Minutes|Counts|Model|Accuracy|Balanced|Brier|Log loss|Abstain|Directional coverage|µs|
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|
|5|2993 / 949 / 949|majority|0.6038|0.3333|0.5574|0.9467|1.0000|0.0000|1.57 / 2.82|
|5|2993 / 949 / 949|fidelity|0.6038|0.3416|0.5613|0.9569|0.9758|0.0242|250.95 / 476.04|
|15|984 / 312 / 312|majority|0.5801|0.3333|0.5750|0.9705|1.0000|0.0000|2.35 / 6.00|
|15|984 / 312 / 312|fidelity|0.5641|0.3438|0.5809|0.9851|0.9006|0.0994|244.82 / 356.96|
|30|492 / 156 / 156|majority|0.5577|0.3333|0.5936|0.9967|1.0000|0.0000|1.67 / 3.12|
|30|492 / 156 / 156|fidelity|0.5641|0.3431|0.5856|0.9907|0.9936|0.0064|251.35 / 344.83|
|60|246 / 78 / 78|majority|0.6538|0.3333|0.5384|0.9208|1.0000|0.0000|1.64 / 1.90|
|60|246 / 78 / 78|fidelity|0.6538|0.3333|0.5334|0.9240|1.0000|0.0000|259.47 / 444.22|
|120|123 / 39 / 39|majority|0.7179|0.3333|0.4935|0.8593|1.0000|0.0000|1.62 / 1.95|
|120|123 / 39 / 39|fidelity|0.7179|0.3333|0.4204|0.7524|1.0000|0.0000|245.62 / 345.31|

All scores use all eligible decisions. Range is a scored class and counts as abstention from calling up or down. Directional coverage is the fraction called up or down. Balanced accuracy averages three class recalls. Brier sums squared class errors per decision. Log loss uses natural logs. JSON includes actual-by-predicted confusion matrices, class counts and temperatures in each horizon record. Class order and tie priority are up, down, range.

Paired 95% percentile intervals for challenger minus majority accuracy in percentage points were [−0.53, +0.53], [−4.49, +1.60], [0, +1.92], [0, 0] and [0, 0] in increasing horizon order. We resampled 13 whole test sessions with replacement 2,000 times using seed 18 and identical draws for both models. Each session contributes equal counts within a horizon. Zero-width differences reflect identical decisions. The JSON also gives individual intervals. These estimates condition on the fitted models, assume independent sessions and cannot capture regime changes. Horizons share evidence and should not be pooled.

## Data and time boundaries

The local observed-index manifest and both snapshots passed SHA-256 and count checks. Each series has 25,945 aligned, unique, ordered minute starts across 70 IST dates, with positive consistent OHLC. VIX served only for alignment QA. We excluded 8 November 2026 (70 bars from 14:20 IST) and retained 69 complete 09:15–15:29 sessions. No filling or calendar reconstruction. Entirely absent dates cannot be distinguished from holidays here.

One matched chronological split uses floor boundaries at 60% and 80% of complete dates. Training covers 1 September–30 October 2026 (41 sessions), calibration 3–20 November (13), and untouched test 25 November–11 December (13). We embargoed 2 and 23 November in full. JSON lists every date. Each partition contains only labels matured within the originating session. No updates, model selection or threshold changes used test outcomes.

Following staged 007 and 010 conventions, the first decision at 09:21 IST uses six completed closes starting with the 09:15 bar. Five consecutive fractional returns form the feature vector. The target compares the last closed price with the close exactly h minutes later. Up and down require moves strictly beyond ± one population standard deviation of those returns times √h. Endpoints belong to range. Decisions advance by h minutes so forward intervals share at most an endpoint. Missing minutes anywhere through maturity invalidate a window. No feature or label crosses a date.

This standalone comparison adapts the staged designs to intraday sampling. It does not invoke their vintage-dependent validation or proposal systems. Majority uses training class frequencies with one pseudocount per class. The classical quantum-inspired challenger takes up to 128 evenly indexed training examples in chronological order. Each angle is atan(return in basis points). Each anchor votes for its class with weight equal to the product of squared cosines of angle differences, a bounded product-state fidelity. Normalize votes with one pseudocount per class. For each model and horizon independently, minimize calibration log loss over temperatures 1, 1.5, 2, 4 and 0.75 by normalizing probabilities raised to the reciprocal temperature. No fitted feature scaling, circuits or external services.

## Reproduction

Run from this directory with Python 3 and the mounted immutable inputs. Runtime was about four seconds per study. Timing varies by machine and load. Tests repeat the full run and compare every non-timing field against the saved result.

```sh
python3 -B -m unittest discover -s tests -v
python3 -B -m evaluation.index_study > INDEX-RESULTS.json
```
