> **2026-11-26: the project is GOLD (XAUUSD) ONLY.** Module B (the multi-market daily strategy) and every other market were permanently removed; see `docs/GOLD_ONLY_NOTE.md`. Mentions of them below are historical.

# BACKTEST AND REPRODUCTION REPORT (2026-11-24)

All re-runs used scratch copies under `work/`; no earlier project was modified and no credentials were copied.

## 1. Reproduction of earlier results
| item | expected | reproduced | note |
|---|---|---|---|
| P6 (2018-06 to 2026-11-20 13:15, flat $0.55) | 718 trades, +81.93 R, PF 1.18, DD 26.0 R | **identical**, all 718 trades match on time, side, entry and R | offline, from `gold_edge_scanner\data\raw` |
| P9b (same window) | 361 trades, +91.09 R, PF 1.43, DD 10.9 R | **identical** | |
| S4 (H4 Donchian N=80, trail 3) | 291 trades, dev 125 / +0.134 R, validation 73, OOS 93 / +0.233 R, full +0.131 R | **identical**: 291 of 291 trades match (entry, exit, R) after regenerating signals from MT5 M1 history | |
| forward_h4b backtest | dev +0.045 R (76), lockbox +0.058 R (182) | not re-run; verified against `PHASE2_RESULTS.md` text | the "0 walk-forward trades" is the 150-trade selection guard (76 trades after the 15% cost filter), not an error |

First attempt gave 992 trades and +44.9 R: the original run silently used only the last 200,000 M15 bars (data from 2018-06-01). Fix: every backtest takes an explicit data window from config, prints it, and refuses data that does not reach the window edges (`gold_unified/config.py`, `data.py`, test `test_hidden_bar_cap_is_refused`).

## 2. Untouched-sample tests of the legacy strategies (2014-01-01 to 2018-06-01)
| strategy and cost model | trades | net R | avg R | PF | 95% CI of avg R |
|---|---|---|---|---|---|
| P6, flat $0.55 | 285 | -44.39 | -0.156 | 0.78 | -0.31 to +0.01 |
| P6, recorded per-bar spread (+$0.05, zeros imputed) | 288 | -30.95 | -0.107 | 0.85 | -0.26 to +0.06 |
| P9b, flat $0.55 (run once) | 166 | +0.53 | +0.003 | 1.00 | -0.21 to +0.22 |
Tuned window with per-bar spread: P6 716 trades, +107.76 R, PF 1.24 (in-sample). Both stay Tier C by owner decision.

## 3. Module B (new, frozen plan MB-v1.0, hash `3f50a15e...95d7`)
Full result: `reports/MODULE_B_RESULT.md`. Out-of-sample 2021-01-01 to 2026-11-20, $10,000 at 0.5%, walk-forward choice of N in {20, 55}, net of recorded per-bar spread, 0.5 x spread slippage, commission 0 and swap:
- 546 trades (1.78 per week), win rate 30.6%, **average -0.171 R**, Sharpe -0.62, max drawdown -41.0%, final $6,574, positive years 0 of 6.
- Pass rules: 1 of 10 passed (only "at least 300 trades").
- Stress: costs x1.5 gives -0.270 R, swap x1.5 worse gives -0.316 R, both -0.386 R. Group removal: 0 of 11 runs positive. Bootstrap 95% interval for the average R: [-0.287, -0.042]. Random entries with the same exits: median -0.232 R, 95th percentile -0.127 R (strategy -0.171 R is better than the median random run but not better than the 95th percentile). Buy-and-hold: Sharpe 0.26.
- Decomposition (`scripts/diag_module_b.py`, a diagnostic, not part of the plan): gross of all costs the average is -0.05 R (N=20) / -0.07 R (N=55), i.e. **no edge before costs**; spread and slippage add about -0.04 R; swap about -0.11 R. Only energy is clearly positive (+0.44 R, 32 trades); FX_JPY and FX_USD_MAJOR are about zero; crypto, Forex crosses and exotics, and the EU, APAC and US index groups are negative. No implementation error was found (invariant tests plus this decomposition); nothing was tuned after the run.
- Kill-switch: 21 pause events (nearly all of the 8-consecutive-loss type) cost 616 skipped signals; the plan's caps skipped another 1,248. The result is negative with or without them (the gross average is negative).

## 4. Tests
`python -m pytest -q` in `C:\GOLD_UNIFIED`: 65 tests, all passing at the time of writing. Required tests present: look-ahead truncation (signals, ATR, trades), cost application, stop-first, gap fill, trailing stop, lot rounding, minimum-lot refusal, duplicate order, restart recovery, demo-guard (including per-bot account number and a static test that only the gateway may call `order_send`), time-zone/DST, hidden bar-limit ban, plan hashing, swap nights (fast vs reference), 24/7 swap, spread imputation, caps, daily report and news fail-safe.

- **Post-freeze code change (disclosed):** the plan file's recorded hash of `gold_unified/costs.py` no longer matches the current file. After the freeze I added support for XM swap modes there (swap_mode 0 treated as points for Forex, mode 3 = value per lot for index CFDs, and every-night charging for 24/7 crypto markets) so the plan's "current swap rates applied to all history" assumption could be implemented for every market type. No strategy rule, threshold, parameter, universe or pass rule changed. All other files listed in the plan are unchanged (`scripts/check_frozen_files.py`). The plan hash itself verifies.
