# Frozen full-test-4 rules on the 2023 holdout (17 Dec 2026)

Reproduction (all inputs are on the owner's GitHub):
1. `wislee-vi/market-data` branch `results/golddigger-full-test-1` -> `results/golddigger-full-test-4/code/` (sim4.py, prep.py, paper3.py, paper4.py), plus `dhan/`, `maps/`, `scripts/resample.py`.
2. `wislee-vi/wislee-trades`: `desk/nifty_desk.py`, `desk/paper.py`, `golddigger/agent/trend.py`, `golddigger/market-data/indicators.py` -> copy beside paper3/paper4 in `wmr-desk/`.
3. Check: `python3 prep.py <market-data> prep.pkl && python3 sim4.py prep.pkl out scaled` reproduces published test 4 exactly (1,111 buys, same ids and entry prices, total +Rs 441,493).
4. Holdout: `python3 prep_ho.py <market-data> prep_ho.pkl && python3 sim4.py prep_ho.pkl out_ho scaled 2023-01-02 2023-08-31`.

Slippage s: pnl_s = leg_pnl_raw - s/100 * (entry notional + exit notional), verified against the published pnl_2pct column.

## Result (rules unchanged; holdout precedes the 2025-26 tuning period)
| | trades | avg Rs/trade at 0% | at 0.5% | break-even slippage |
|---|---|---|---|---|
| 2023-01..07 holdout | 61 | +320 (95% CI -69..736) | +90 (-302..494) | about 0.70% |
| 2025-26 tuned | 1,111 | +397 (284..518) | +129 (17..246) | about 0.74% |

Caveats: only Jan-Jul 2023 (63 code-2 days, 225 decision points had no chain), n=61 so the interval includes zero; option offsets -8..+8 only; lot assumed 75 (true 2023 lot was smaller) so rupee totals are scaled, return on notional is not (0.43% vs 0.57% per trade pre-cost). Encouraging, not conclusive. Real slippage is still unmeasured, so G04 stays BLOCKED.
