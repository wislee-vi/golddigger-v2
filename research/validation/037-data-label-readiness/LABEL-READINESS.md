# GD-001–GD-019 label readiness

**NOT_CERTIFIED. All twelve tasks have zero verified point-in-time labels in the supplied evidence.** The useful development result is a separate NIFTY direction table. Its windows are causal in bar time. Both archives lack authenticated original publication, ingestion and revision histories. A snapshot hash establishes byte identity only.

## Reproduce offline

From this directory with Python 3.8+ standard library and the existing read-only mounts, run

```sh
python3 -B -m label_readiness.models
python3 -B -m unittest discover -s tests -v
```

The first command prints deterministic JSON to stdout. The second passed 10 tests in 8.205 seconds on this run. No installation, network, training, execution or persistent cache is required. The audit reads only the five files under /srv/gdv2-research/inputs/observed-{index,options} and 14 sibling artifacts listed in PINS and STAGED in models.py. Each has a fixed SHA-256 checked before parsing, with a bounded read per file. Missing files or digest changes stop the run. Upstream source hashes in manifests cannot be independently verified from these extracts. The task reasons are a reviewed inventory tied to these pins. Reassess them before changing inputs.

Basis includes the absolute OPUS-BRIEF-extracted.txt in that inputs directory, especially §§3, 10 and 17, and the data scope, directional, memory, QA, pattern, autonomous intelligence, neural and quantum extensions. Available genuine minute history suffices for development. The scope revision preserves identity and release gates.

## Underlying evidence

Each series has 25,945 ordered unique aligned starts on 70 IST dates from 2026-09-01 through 2026-12-11. VIX checks alignment only. Both pass positive finite OHLC checks. Exclude 2026-11-08 with 70 bars from the regular 375-minute grid. Entirely absent sessions cannot be diagnosed without a calendar. Of 69 complete sessions, 56 precede 2026-11-25. The remaining 13 were scored by 018 and already seen by 023. The audit checks their dates and excludes them from direction generation. The 023 development folds reuse historical evidence. No independent holdout remains.

| Minutes | Up | Down | Range | Total |
|---:|---:|---:|---:|---:|
| 5 | 838 | 836 | 2414 | 4088 |
| 15 | 284 | 272 | 788 | 1344 |
| 30 | 129 | 141 | 402 | 672 |
| 60 | 63 | 67 | 206 | 336 |
| 120 | 31 | 32 | 105 | 168 |

Use directions(day, horizon, as_of) with one session of epoch-second starts mapped to NIFTY closes. Following 018/023, begin at 09:21 IST after six closes, advance by the horizon and require every minute through the target. Compare the fractional close change to ±√h times the population standard deviation of the five preceding one-minute returns. Equality belongs to range. The rule is fixed and only the trailing window sets its scale. Horizons share observations. Whole-day completeness is a retrospective QA filter and must never become an intraday signal.

Direction records stay separate from inputs. The target bar must have ended by as_of. End is the earliest physical close, and available_at stays null. Never backdate a download or correction to that close. For independently evidenced versions, known_by screens close, publication and ingestion through decision. For training, eligible requires actual label knowledge at or after outcome end and strictly before the next boundary after adding embargo. Unknown times fail closed. These screens cannot authenticate supplied timestamps. Group by session, purge overlaps and freeze transformations before calibration or scoring.

## Options evidence

From 2026-11-02 through 2026-12-11 there are 146,280 unique provisional key-minutes on 28 dates, 164 keys and 703 key-days. Match expiry, strike, side and lot within date. The exchange-crosschecked daymap lacks provider-confirmed expiry, instrument identifier and historical master linkage. All rows lack bid/ask. OHLC cannot establish executable liquidity, spread or fills. Of 263,625 regular key-minute slots, 117,345 lack a candle, including times outside rolling selection. Three minutes lack every key. No exchange outage can be inferred.

| Future minutes | Continuous | Gap | Past session cutoff |
|---:|---:|---:|---:|
| 1 | 143425 | 2463 | 392 |
| 5 | 136470 | 7850 | 1960 |
| 15 | 125048 | 15352 | 5880 |
| 30 | 112429 | 22091 | 11760 |

Recomputed against 027 using every anchor, with cutoff taking precedence. JSON also covers 60 and 120 minutes. A returning strike cannot repair a missing minute. These overlapping coverage probes supply neither event labels nor independent trade counts. Of 2,463 disappearances, 027 reports 2,152 returns and 311 absent through cutoff. Selection may be informative. Never infer a stop, exit or independent right-censoring from disappearance.

Recounting 022 gives 128 no signal, 12 missing bridge, 9 missing entry, 99 unresolved and 455 complete hypothetical probes. All incomplete records have null net. Even the 455 use assumed prices and cost scenarios on provisional identities. No qualified strategy ledger, reconciled execution or actual outcome release time follows. Preserve exposure as unresolved through gaps. Never substitute another strike.

## Task-specific missing evidence

Notes 029–034 test synthetic interfaces only. Every row below is blocked for qualification. Direction can support exploratory bull, bear and transition studies. It cannot identify a regime, profitable option or correct handover by itself.

| Task | Required target or missing evidence |
|---|---|
| ML01 regime | Independently defined regime taxonomy and dated reference assignments |
| ML02 bull | Qualified and rejected CALL opportunities, target/stop/time and net R through 120 minutes |
| ML03 bear | Corresponding PUT paths and costed outcomes at 15–30 minutes |
| ML04 handover | Exit quality and separately qualified opposite entry after confirmed close at 5–15 minutes |
| ML05 entry | Frozen baseline eligibility and rejection reasons, resolved gross above total fees, break-even negative |
| ML06 strike | Same-time feasible universe, comparable costed alternatives and flat choice |
| ML07 premium | Same verified instrument at +15 minutes before expiry, contemporaneous IV and inputs |
| ML08 giveback | Held state and running peak known at decision, future premium and action-specific exit paths |
| ML09 duration | Defined origin, at-risk follow-up, event flag, last observed time and documented censor cause and maturity |
| ML10 mistakes | Independent dated review and taxonomy including unknown and no mistake. Loss alone supplies no verdict |
| ML11 confidence | Frozen out-of-fold predictions including abstentions joined to mature targets, separate calibration and evaluation |
| ML12 adaptation | Versioned chronological drift and outcome history, isolated tuning, frozen proposals and fresh evaluation |

Before any option study, recover original vintages, dated identifiers and whole-lot history, decision-time eligibility and exact paths. Predeclare barriers, ambiguity handling, costs and observation cutoff. Keep rejected counterfactuals separate from realized results. Do not admit a label until all required evidence including costs or review has arrived. A censored duration contributes observed follow-up only when its provenance is defensible.

WP09 and G01–G15 remain open. Freeze the procedure before collecting fresh untouched sessions. Independent stateful expectancy, uncertainty, matched costs and execution stress, risk, reconciliation and operational checks remain outstanding. The brief additionally requires at least 30 forward paper sessions and 50 reconciled forward paper trades for review, plus explicit approval. No automatic promotion, trading or external calls.
