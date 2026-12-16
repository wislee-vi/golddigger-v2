# Standalone valuation research | NOT_CERTIFIED

The isolated tree began empty. I consulted FAIR-VALUE-FORWARD-VISION, WHAT-IF-MATHEMATICS, DATA-ANALYSIS-QA and relevant sections of OPUS-BRIEF-extracted.txt in the local inputs. This slice adds valuation/{__init__,fair_value,scenarios,timeframes}.py and tests/test_valuation.py plus these notes. Standard library only. No external services, orders, market data, credentials, production changes or dependency on concurrent work. No commits. Rollback consists of removing these six additions.

## Point-in-time contract

Use aware datetimes in the exchange timezone and immutable snapshots at each closed minute. The caller must verify the instrument map, calendar, provenance and availability, including any revisions. A timestamp cannot prove these facts. Never construct a historical snapshot with a later fit or a regime selected from subsequent outcomes.

* Pass complete ordered exchange sessions to schedule, including all scheduled sessions through week end, holidays excluded. Calendar boundaries may be known in advance. Pass its windows to features. Intervals are (start, end]. Only the latest completed window per scale is evaluated. A partial flag describes a forming window or short remainder. Missing, duplicate or unavailable required closes invalidate that window. Inspect the returned end for age between sessions. Weekly windows skip overnight gaps. A partial calendar can falsely finalize a week.
* 1m is an observation for early warning, 3/5m transition, 15/30/60m structure and 4h/daily/weekly context. Change runs from first to last minute close within the window (zero for 1m). Spot TWAP averages minute closes. Relative equilibrium is the descriptive min/median/max conditional on that window with a population-standard-deviation residual. It is unavailable with fewer than three closes or zero dispersion. No index intrinsic value, futures VWAP or predictive lead is inferred.
* Snapshot.observed dates the oldest current market input. available is the latest release across all inputs including frozen calibration. Require positive two-sided quotes, minimum displayed depth on both sides for one lot, age at most 60 seconds, verified exact contract, annual decimal continuous rates and dividend yield, and independent annual decimal IV endpoints. verified_ex_quote attests to verified inputs and exclusion of the evaluated quote from the IV fit. Supply a positive per-unit absolute error allowance from earlier out-of-sample folds with at least 20 comparable sessions. No IV inversion, interpolation, fallback or calibration is performed here.
* estimate uses European Black-Scholes on spot, ACT/365, with constant carry. The premium band expands endpoint prices by the error allowance and clips to discounted arbitrage bounds. Theoretical midpoint-IV sensitivities reprice spot ±1%, IV +0.01 and elapsed time min(one day, half remaining life), holding other inputs fixed. residual_z uses band half-width, not a Gaussian significance test. Under requires lower bound above ask plus round-trip friction. Over requires bid above upper bound plus friction. Otherwise abstain. Friction includes fees and slippage per unit beyond observed spreads. Over has no short-sale implication. No pricing accuracy claim.

## Physical scenario baseline

evaluate compares one hypothetical long CE or PE with zero-P&L flat. Run separately per contract. Supply a frozen cohort matched on time, expiry context, volatility, pattern and regime using prior information. Code checks exact contract and regime equality, one sample per prior session, label maturity and availability. Each Path pairs the horizon spot return with ordered minute bid low/high/close ratios to its own initial ask. Use verified closed observations only. These ratios scale to today's ask as an explicit transfer assumption. Historical bid ratios already include spread effects. Contract age and changing liquidity may make this assumption poor.

Probabilities count equally weighted sessions. Missing and ambiguous paths retain denominator mass and block expectancy. A first stop uses the touched minute's low to stress gaps, a first target credits only target, otherwise use final bid. This convention cannot establish fills. Underlying mean return covers the fixed horizon even on early exits. Premium net return uses stopped or capped net cash P&L divided by ask plus costs for one lot. R divides by planned cash loss including friction. Variance uses population cash units squared. Quantiles are nearest rank. VaR and CVaR report signed losses at the worst ceil(5% of n) boundary and tail mean.

Research defaults require 20 complete sessions, 2:1 planned net reward/risk, explicit external risk clearance and positive fifth percentile of 500 whole-session bootstrap means (seed 17). The percentile is a sensitivity screen with limited tail resolution. It cannot capture unseen shocks or serial regime dependence. The valuation label is diagnostic and separate from physical expectancy. Neither output authorizes action. Little Rat retains veto. No sizing or policy enforcement beyond these checks.

## Verification

Ran locally with Python 3.12.3 from the workspace root.

```text
python3 -B -m unittest discover -s tests -v
```

Initial run before additional coverage passed 7 tests in 0.018s. Final result follows.

```text
test_band (test_valuation.Pricing.test_band) ... ok
test_invalid (test_valuation.Pricing.test_invalid) ... ok
test_availability (test_valuation.Scenarios.test_availability) ... ok
test_calendar (test_valuation.Scenarios.test_calendar) ... ok
test_first_touch (test_valuation.Scenarios.test_first_touch) ... ok
test_joint (test_valuation.Scenarios.test_joint) ... ok
test_uncertain_mean (test_valuation.Scenarios.test_uncertain_mean) ... ok
test_closed_only (test_valuation.Timing.test_closed_only) ... ok
test_future_inputs (test_valuation.Timing.test_future_inputs) ... ok

Ran 9 tests in 0.076s

OK
```

Synthetic arithmetic check in test_joint gives 18 targets, one stop and one neither in 20 paths. Both non-target paths lose after costs. Mean cash P&L is 8 and worst 5% loss is 10.5. In test_uncertain_mean nine gap losses among 20 leave positive mean but fail the bootstrap screen. Accept these as implementation checks only. Fixtures use invented calendar dates and outcomes and provide zero historical performance evidence.

## Remaining work

G01–G15 all UNTESTED for release. No replay, benchmark, promotion or holdout evaluation. The 60-second, 20-session and bootstrap settings are research choices pending validation. Independent smile/term fitting, historical cohort construction, lifecycle alternatives (hold, exit, tighten and handover), exchange eligibility, portfolio caps and replay storage remain outside this standalone baseline. Before empirical use, freeze versioned input manifests and purged chronological folds with embargo. Audit missingness and coverage separately for spot and exact options. Compare short-frame warnings against persistence on identical sessions using lead time and false alarms. Measure band coverage, convergence, Brier/log loss, reliability, net tails and cost stress by regime and expiry, including abstentions and no-trade days. Retain daily machine-readable results and interpretation before considering any challenger. Leave final holdout untouched.
