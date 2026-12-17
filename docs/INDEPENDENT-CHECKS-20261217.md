# Independent checks, 17 Dec 2026

Research only. No gate or ML status changed. Reproduce with `tools/direction_model_eval.py`, `tools/range_filter_check.py`, `tools/g04_baseline_check.py` and `tools/run-research-tests.sh`.

## G04 net expectancy (full tests 1-4, recomputed from the shipped trade CSVs)
Test 4: 1,111 trades, +Rs 4.41L at 0% slippage (2025 +2.28L, 2026 +2.14L). Break-even slippage about 0.74% (95% CI 0.53-0.96%, day-cluster bootstrap). Net at 0.5%: +1.43L; at 1%: -1.55L. Tests 2 breaks even at about 0.47%.
Holdout update: rebuilt the simulator from the owner's GitHub (reproduces test 4 exactly) and ran the frozen rules once on 2023-01..07: 61 trades, +Rs 320/trade pre-cost (95% CI -69..736), break-even slippage about 0.70% vs 0.74% in the tuned period. See research/holdout_2023/README.md. Directionally consistent, statistically weak.
Caveats: tests 1-4 were tuned on 2025-26, and the only holdout is a partial 2023 slice; real slippage on far-month options is unmeasured (needs authenticated depth, G02/G06).

## Index forecast model (frozen src/forecast/model.json), 2017-04 to 2026-12, 1.07M forecasts
- Up-vs-down skill: none. Hit rate 49.4-49.8% among truly up/down outcomes vs 50.3% for always-up (95% margin about 0.3 points).
- Calm-vs-moving skill: real. Beats the class-frequency prior on log-loss in 50/50 year-horizon cells (+3% to +6%).
- Accuracy is within about 1 point of always predicting "range". The model is a volatility/range-state forecast, not a direction forecast.
- Using P(range) at entry as a filter on test 4 trades: calm minus moving +Rs 215/trade at 0.5% slippage, 95% CI [-111, 532], unstable across years. Not adopted.
- 2025-26 rows may overlap the 56 development sessions.

## Test suite portability (G01 / L1-L3)
`tools/run-research-tests.sh` maps the repo to /srv/gdv2-research in a private mount namespace without editing any hash-pinned file. 77/113 test directories pass; 80/113 with PATCHED=1 (documented 041/046 patches applied on a copy). Remaining failures need VPS-only evidence files, or are integrity pins, or are superseded/rejected candidates (082 original has a 22-column schema with 21 insert values, fixed in 082r1/r2; 104/claude_original fails its own planted-signal test).

## G11 / G13 fixtures
`src/paper_admission/test_g11_g13_evidence.py`: backup/restore, rollback, corrupt-store fail-safe, append-only after restore, and paper-gate parity with the advisory package blocked. Component evidence only; does not close G11 or G13.
