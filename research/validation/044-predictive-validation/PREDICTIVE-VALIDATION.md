# GD-013 · NIFTY predictive validation

**Exploratory only. No independent holdout, authenticated labels or promotion.** The targets below describe subsequent observed index closes. They cannot establish actionable forecasts, option outcomes or profitability.

## Frozen design

The study source digest in the JSON identifies the methods fixed before this run. Prior results were already visible. Staged 023 (MODEL-VALIDATION) supplied the clock, targets, features, fitting code and development folds. Its previously examined November 25–December 11 sample stays excluded. As in 040 (ML-CANDLE-NOTES), the reader hashes and decodes whole pinned extracts but stops processing each series at November 25 IST. It checks OHLC bounds, increasing minute starts and matching NIFTY/VIX grids. VIX serves only for alignment. Of 57 development dates from September 1 through November 23, 2026, November 8 has only 70 bars. The other 56 each span 09:15–15:29 starts. Whole missing dates remain unknown.

At 09:21 IST and every h minutes thereafter, compare the just-closed NIFTY price with its close h minutes later, for h in 5, 15, 30, 60 and 120. Up and down require simple return strictly beyond ±√h times the population standard deviation of the last five one-minute returns. Otherwise the target is range. Purge any incomplete feature or outcome window, including maturities beyond session end. Same-horizon forward returns share at most an endpoint. Trailing features can overlap. Never pool horizons.

Expanding folds score complete sessions 32–39, 40–47 and 48–55 (one-based). Use the first 18, 26 or 34 sessions for fitting, then five for tuning and five for calibration, with one full observed session embargoed at each of the three boundaries. Session-local windows prevent any cross-boundary overlap. Earlier scores may enter later history. Session 56 stays unused under 023's schedule. JSON records dates and example counts including excluded embargo rows.

For five-return dispersion s and dispersion v over up to 60 trailing returns, features are log((s+ε)/(v+ε)), log(1+10000v), five-return sum/(v+ε) and zero-based minute index/375, with ε=0.00001. Training-only z-scores clip to ±4. Dispersion helps forecast the width of the range target itself.

* Majority uses training frequencies with one extra count per class.
* Multinomial logistic uses 60 full gradient steps from zero at 0.6, minimizing mean cross entropy with L2 on slopes. Choose 0.1 or 0.01 by tuning log loss.
* Two quantum-inspired fidelity votes use fixed widths 0.4 and 0.8 separately. Encode each coordinate as width × atan(z). Weight each of up to 128 evenly indexed training anchors by the product of squared cosines of coordinate angle differences. Add one vote per class and normalize. Both run classically.

For each model choose temperature from 1, 1.5, 2, 4, 0.75 by calibration log loss, normalizing probabilities raised to its reciprocal. Ties take the first option. No evaluation-based selection.

## Pooled development scores

Accuracy and mean three-class recall use all predictions, including range. Confusion rows are actual, columns predicted, in up/down/range tie order. Balanced accuracy is null if any class is absent. Brier sums squared errors across classes per case. ECE averages absolute confidence versus hit-rate gaps weighted by counts in ten equal-width top-confidence bins. Abstain below 0.60 maximum probability. Selective accuracy includes accepted range calls and is undefined with zero accepted. JSON also gives fold metrics, support, call counts, directional coverage and macro F1.

| Min | n | Model | Accuracy [95%] | Balanced | Log loss | Brier | ECE | Abstain | Selective |
|---:|---:|---|---|---:|---:|---:|---:|---:|---:|
| 5 | 1752 | majority | 0.606 [0.583, 0.628] | 0.333 | 0.948 | 0.557 | 0.028 | 1.000 | — |
| 5 | 1752 | logistic | 0.596 [0.573, 0.617] | 0.329 | 0.924 | 0.541 | 0.052 | 0.518 | 0.716 |
| 5 | 1752 | fidelity_0.4 | 0.606 [0.583, 0.628] | 0.333 | 0.937 | 0.549 | 0.031 | 0.518 | 0.670 |
| 5 | 1752 | fidelity_0.8 | 0.600 [0.578, 0.621] | 0.339 | 0.929 | 0.543 | 0.049 | 0.628 | 0.750 |
| 15 | 576 | majority | 0.576 [0.531, 0.623] | 0.333 | 0.990 | 0.587 | 0.049 | 1.000 | — |
| 15 | 576 | logistic | 0.602 [0.557, 0.648] | 0.388 | 0.929 | 0.544 | 0.026 | 0.410 | 0.682 |
| 15 | 576 | fidelity_0.4 | 0.576 [0.531, 0.623] | 0.333 | 0.981 | 0.578 | 0.059 | 0.682 | 0.590 |
| 15 | 576 | fidelity_0.8 | 0.585 [0.542, 0.630] | 0.357 | 0.957 | 0.560 | 0.073 | 0.703 | 0.725 |
| 30 | 288 | majority | 0.573 [0.507, 0.642] | 0.333 | 1.017 | 0.608 | 0.118 | 0.333 | 0.552 |
| 30 | 288 | logistic | 0.590 [0.528, 0.653] | 0.365 | 0.931 | 0.547 | 0.052 | 0.608 | 0.690 |
| 30 | 288 | fidelity_0.4 | 0.573 [0.507, 0.642] | 0.333 | 1.008 | 0.599 | 0.129 | 0.476 | 0.623 |
| 30 | 288 | fidelity_0.8 | 0.576 [0.510, 0.642] | 0.343 | 0.989 | 0.583 | 0.067 | 0.583 | 0.675 |
| 60 | 144 | majority | 0.625 [0.562, 0.688] | 0.333 | 0.957 | 0.556 | 0.064 | 0.667 | 0.688 |
| 60 | 144 | logistic | 0.618 [0.549, 0.681] | 0.342 | 0.872 | 0.497 | 0.135 | 0.451 | 0.810 |
| 60 | 144 | fidelity_0.4 | 0.625 [0.562, 0.688] | 0.333 | 0.922 | 0.532 | 0.064 | 0.576 | 0.754 |
| 60 | 144 | fidelity_0.8 | 0.632 [0.562, 0.694] | 0.349 | 0.892 | 0.511 | 0.099 | 0.611 | 0.804 |
| 120 | 72 | majority | 0.583 [0.500, 0.667] | 0.333 | 1.011 | 0.599 | 0.109 | 0.333 | 0.583 |
| 120 | 72 | logistic | 0.597 [0.514, 0.681] | 0.381 | 0.882 | 0.512 | 0.082 | 0.375 | 0.711 |
| 120 | 72 | fidelity_0.4 | 0.583 [0.500, 0.667] | 0.333 | 0.954 | 0.558 | 0.126 | 0.417 | 0.667 |
| 120 | 72 | fidelity_0.8 | 0.583 [0.500, 0.667] | 0.353 | 0.926 | 0.538 | 0.184 | 0.583 | 0.700 |

Logistic had the lowest log loss and Brier score at every horizon. Fidelity 0.4 always predicted range. At 60 minutes fidelity 0.8 got one more case right than majority and two more than logistic out of 144. Its paired accuracy interval against logistic includes zero at every horizon. High accuracy on accepted cases can reflect frequent range outcomes and substantial rejection. No consistent quantum-inspired advantage is established.

Intervals use 2,000 seeded draws (13) resampling 24 whole evaluation sessions with replacement, taking the 50th and 1,950th sorted means. JSON also pairs daily accuracy and log loss differences against logistic on identical dates. Equal daily counts make daily and pooled means equivalent. These descriptive intervals preserve within-day dependence but ignore cross-day dependence, refitting, prior inspection and multiple comparisons. Long horizons have as few as three targets per day.

## Evidence gates

* Staged 037 LABEL-READINESS found zero verified point-in-time labels across twelve tasks. Staged 040 reported missing labels or inputs. These retrospective index outcomes do not fill those gaps. Require authenticated publication, ingestion and revision histories, calendar completeness, frozen acceptance criteria and new untouched sessions before confirmation.
* Premium MAE, RMSE and bias remain unavailable. Require a frozen forecast and matched same-contract targets with verified expiry, strike, side, lot, continuous observations and contemporaneous IV inputs. A disappearing strike does not establish an exit.
* Staged 043 INTEGRATED-REPLAY found option observations at 5,550 of 20,720 decisions but zero qualified legs, proposals or fills. Entry precision, missed opportunities, exit timing, giveback, net returns and drawdown remain unavailable. Require frozen eligibility and rejection records, confirmed position paths through gaps, executable quotes, reconciled fills, costs and settlement. The hypothetical probes discussed in 037 cannot supply those outcomes. Null means unavailable.
* No shadow or production clearance, order activity, strategy change or model promotion follows.

## Offline reproduction

Use Python 3.8+ standard library with the pinned observed-index directory mounted under `/srv/gdv2-research/inputs`. No external services are used.

```sh
python3 -B -m predictive_validation.study > PREDICTIVE-RESULTS.json
python3 -B -m unittest discover -s tests -v
```
