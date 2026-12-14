> **2026-11-26: the project is GOLD (XAUUSD) ONLY.** Module B (the multi-market daily strategy) and every other market were permanently removed; see `docs/GOLD_ONLY_NOTE.md`. Mentions of them below are historical.

# PROJECT_REVIEW (Phase 0, read-only)

Date: 2026-11-24. Scope: review of the earlier gold projects and re-runs of their key backtests. No old project was modified. All re-runs used scratch copies in `C:\GOLD_UNIFIED\work\`. No `.env` or credentials were copied.

## 1. Reproduction results

| Item | Expected | Reproduced | Status |
|---|---|---|---|
| P6 (combined S/R + volume, H1 trend, daily-trend agreement) | 718 trades, +81.93 R, PF 1.18, DD 26.0 R | **718 trades, +81.93 R, PF 1.18, DD 26.0 R**; all 718 trades match the original file on time, side, entry and R | **Reproduced exactly** |
| P9b | 361 trades, +91.09 R, PF 1.43, DD 10.9 R | **361 trades, +91.09 R, PF 1.43, DD 10.9 R** | **Reproduced exactly** |
| S4 (H4 Donchian N=80, trail 3 ATR) | dev 125 / +0.134 R; val 73 / -0.003 R; OOS 93 / +0.233 R PF 1.61; full 291 / +0.131 R | Stored trade file `S4_all_trades.csv` recomputes to exactly these figures | **Arithmetic confirmed. Signals NOT regenerated** (see below) |
| forward_h4b backtest (+0.045 R dev, +0.058 R lockbox) | | Not re-run. Verified against `PHASE2_RESULTS.md` text only | **Not reproduced** |

How P6/P9b were reproduced: `C:\GOLD_UNIFIED\work\repro_p6\run_repro_offline.py` replaces the MT5 loader with `gold_edge_scanner\data\raw\*.csv.gz` and runs the original `compare_versions.py` unchanged, with `--until "2026-11-20 13:15" --spread 0.55`.

Data-source finding (the lesson of the first attempt): my first offline run gave 992 trades and +44.9 R. Cause: the original run used only the last 200,000 M15 bars from MT5 (2018-06-01 onward), while the CSV holds history from 2014. The 2020-2026 trades were identical, and 2014-17 plus part of 2018 differed. After capping the CSV at the last 200,000 bars, every trade matched. Conclusion: the CSV data and time zone are the same source as the original run. The backtest result depends on how much history is loaded (the 200,000-bar cap), which is a hidden parameter to remove in the new system.

Not reproduced, and why:
- S4 and forward_h4b signal regeneration needs the M1 history from the MT5 terminal. The project's `datastore` is empty and the terminal was busy (IPC error). Only the stored trade lists and written reports were checked. This is a gap, and it is to be closed in Phase 1 by building a local data store from the CSVs.
- Care is needed with the S4 and S8 out-of-sample runner scripts: they log a single-use OOS look, so re-running them would spend that look.

## 1b. Phase 1 update: untouched-sample tests and decisions (2026-11-24)

| Test (same code, $0.55 spread, explicit window 2014-01-01 to 2018-06-01) | Trades | Net R | Avg R | PF | 95% CI |
|---|---|---|---|---|---|
| P6 | 285 | -44.39 | -0.156 | 0.78 | -0.31 to +0.01 |
| P9b (run once) | 166 | +0.53 | +0.003 | 1.00 | -0.21 to +0.22 |
| S4 signal regeneration vs stored list | 291 of 291 identical (entry, exit, R) | | | | |

P6 rerun with the RECORDED per-bar spread (recorded M15 spread + $0.05, zeros replaced by a trailing median; scratch copy where only the spread input changed): 2014-01 to 2018-06 = 288 trades, -30.95 R, PF 0.85, avg -0.107 R, 95% CI -0.26 to +0.06; 2018-06 to 2026-11 (tuned period) = 716 trades, +107.76 R, PF 1.24, avg +0.151 R, CI +0.04 to +0.26. The flat $0.55 spread overstated early costs; the untouched window is still negative but no longer distinguishable from zero.

Decision (owner, 2026-11-24): **P6 and P9b both stay Tier C (shadow only). Neither is Excluded.** Recorded caveats: both were tuned on 2018-06 to 2026-11; on the untouched 2014 to 2018-06 sample P6 is negative and P9b is statistically zero; they are not evidence of an edge and may never place orders. The hidden 200,000-bar cap that caused the first mismatch is fixed by the mandatory data window in `gold_unified/config.py` (with a test).

## 1c. Phase 1 result: module B (2026-11-24)
Frozen plan MB-v1.0 (hash 3f50a15e...95d7) was run once. **Result: FAIL, 1 of 10 checks passed; module B is Tier C (shadow only).** Out-of-sample 2021 to 2026-11-20: 546 trades, average net R -0.171, Sharpe -0.62, max drawdown -41%, 0 of 6 years positive; gross of all costs the average is about -0.05 R. Full numbers: `reports/MODULE_B_RESULT.md`; verdict, capital table and options: `docs/FINAL_REPORT.md`; strategy table: `registry/STRATEGY_REGISTRY.md`.

## 2. Strategy ledger

Net R means after the cost model used by that project. "In-sample" means the parameters were chosen on the same data. Figures are quoted from the project's own results; items marked (stored) were re-checked against stored trade files.

| ID | Rules (short) | Data period | Trades | Net R / expectancy | PF | Max DD | Costs used | Sample type | Status |
|---|---|---|---|---|---|---|---|---|---|
| P6 | S/R levels + volume, H1 EMA trend, 1.5 ATR stop, 3R cap, daily-trend agreement, M15 entry | 2018-06 to 2026-11 | 718 (0.33/weekday) | +81.93 R (+0.114 R avg); 95% CI +0.01 to +0.22 | 1.18 | 26.0 R | spread 0.55 flat | **In-sample** (tuned on this data); 2014-18 out-of-sample about zero | **Tier C (shadow only)** (owner decision 2026-11-24; negative on 2014-2018-06) |
| P9b | P6 variant with tighter filters | 2018-06 to 2026-11 | 361 (0.17/weekday) | +91.09 R (+0.252 R avg); CI +0.10 to +0.41 | 1.43 | 10.9 R | spread 0.55 flat | **In-sample** | **Tier C (shadow only)** |
| S4 | H4 Donchian N=80 breakout, 3 ATR trailing | 2014-2026 (M1 data) | 291 (about 2/month) | dev +0.134 R, val -0.003 R, OOS +0.233 R (93 trades, p 0.098), full +0.131 R (stored) | 1.32 full; 1.61 OOS | -5.4% at 0.5% risk | per-bar spread + 0.10 slippage + 1-min latency | OOS single look; selected on dev; long-biased (OOS long +0.57 R, short -0.26 R) in a bull market; swap-adjusted full sample +0.057 R | **Tier C (shadow only)**, frozen as its own entry |
| S4N | S4 plus news blackout | same | 806 signals, 18 blocked | +0.131 R to +0.110 R; blocked trades were net positive | | | same | OOS | **Tier C**; a safety policy, not a performance gain (inconclusive) |
| forward_h4b | Gold M5 session opening-range breakout, 15% cost filter | 2014-2024 dev; 2025-01 to 2026-11-20 lockbox | 76 dev; 182 lockbox | dev +0.045 R; lockbox +0.058 R | lockbox 1.09 | | per-bar spread + $0.10 slippage x2 | Lockbox "semi-clean", run once; not significant | **Tier C**; demo forward running (0 trades so far) |
| H4c, H4c-MID | session-breakout variants | 2014-2024; lockbox | 140 / 139 dev; 438 / 444 lockbox | lockbox -0.032 R / -0.068 R | | | same | lockbox negative | **Excluded** |
| H4a | session-breakout family | lockbox | 1,545 | -0.020 R | | | same | negative on untouched data | **Excluded** |
| H3b, H3d | Phase 2 families | lockbox | | positive on lockbox, none a development candidate | | | | chance level (3 of 13 positive) | **Excluded** (may not be promoted) |
| H3e, H3f, H5 | Phase 2 families | lockbox | 133 / 109 / 0 | -0.207 R / -0.089 R / no trades | | | | negative | **Excluded** |
| S1 Asian breakout, S2 sweep/reclaim, S3 pullback, S6 FVG | Phase 1 research, dev grid | 2014-19 | 28 cells | every cell net negative (-0.14 to -0.49 R, t -3.1 to -7.1); gross about 0 R | | | real spread + slippage | dev | **Excluded** |
| S7, S8, S9 | London/NY session ideas | 2014-19 | 20 cells | all net negative (t -3.3 to -6.8) | | | | dev | **Excluded** |
| S8-fade | mirrored London-drive fade | dev, val, OOS | 301 / 164 / 201 | -0.013 / -0.206 / -0.094 R | 0.69 val | | | dev -> val -> OOS | **Excluded** |
| S10-S12 | news-impulse and related | see `fresh development` reports | | rejected in project reports | | | | | **Excluded** |
| Rev3 smart-money rules | | | 0 entries | | | | | | **Excluded** |
| research_v2 (23 families), Phase 1-4 (M1-M5 gold, US30), Fibonacci, ORB-G1, EDGE_RETAIL (116 tests) | | | | rejected in their own reports | | | | | **Excluded** |
| P1-P5, P7, P8, P9c (workbook leaderboard) | variants | | | see workbook and consolidated report Appendix | | | | in-sample | Tier C at best; not individually re-verified here |
| XAUUSD Liquidity Bot (Liquidity v5, Operator v0-v3, pattern bot, watchdog_v1, algo engine, mm_results.csv) | | | | | | | | | **Not available on this machine**; ledger entry only |

Decisions already applied (from your answers): module B gold results do not count as new evidence for S4. S4 stays frozen as its own Tier C entry.

### H4b "0 walk-forward trades" (explained, not an error)
`PHASE2_RESULTS.md` shows H4b with 0 OOS trades and a P1 fail. The cause: after the pre-registered 15% cost filter only 76 trades remain in 2014-2024, below the plan's 150-trade walk-forward selection guard, so no configuration was ever selected. The +0.045 R figure is the development result (76 trades) and +0.058 R is the lockbox (182 trades). P1 needs at least 300 OOS trades, which H4b cannot produce. This matches the document (lines 201-212).

## 3. Reusable engineering assets (candidates for Phase 1)

| Asset | Where | Notes |
|---|---|---|
| Demo-only guard and approval file | `scalping project\scalp_system\execution\safety.py` | include |
| Supervisor, restart and hang detection | scalp_system supervisor, `DEPLOY_WINDOWS.md` | include |
| Multi-recipient Telegram | `fresh development\telegram_alerts\bot.py` | include; tokens only in `.env` |
| Verified US news calendar 2014-2026 | `data\calendar\US_NEWS_CALENDAR_2014_2026.csv` | include |
| European-DST server-time mapping and test | `fresh development\data\timezone.py`, `tests\unit\test_timezone.py` | include |
| Cost and capital calculators, universe specs and D1/H1 data | `C:\EDGE_RETAIL\code\edge\{costs,capital,study,data}.py`, `data\universe`, `reports\universe_specs.csv` | include (module B scan) |
| Frozen-plan SHA-256 hashing | PHASE2/3 plans with `.sha256` | include |
| No-lookahead truncation test, stop-first rule, lot rounding down | fresh development and P6 code | include |
| SQLite ledger, charts | fresh development `storage`, `charts` | review before reuse |
| Watchdog missing-SL restore, journal-with-charts | Liquidity Bot | **not available** |

## 4. Mistakes and inconsistencies found

1. **Hidden history parameter.** P6/P9b results depend on an implicit 200,000-bar M15 cap (data from 2018-06). With 2014+ data the same code gives 992 trades and +44.9 R, and the 2014-17 trades were net negative (-40 R). The new system must fix the dataset period explicitly. This also supports the finding that P6 has no edge before 2018.
2. **Different cost models across projects.** P6/P9b: flat 0.55 spread, no slippage. S4/H4b: per-bar spread, slippage 0.10, latency. Results are therefore not comparable. The new system needs one cost model.
3. **Time-zone rules.** The server is Europe/Athens (EU DST). An earlier assumption of US DST was wrong and was fixed in the fresh development project. Other projects may still use other rules. Must be unified.
4. **Duplicate code.** The same strategy and data code exists in `scalping project`, two backups and `fresh development`.
5. **Parallel bots on one demo account** (forward_h4b, forward_h4pb, forward_h4b_news and manual "ABHI" trades). This makes per-strategy attribution unreliable. The new forward test uses its own account.
6. **Selection bias.** About 100 variants tested. P6/P9b were tuned on the same data used for reporting. S4 has 34+ dev cells plus a post-hoc informational validation run (amendment A1), so its OOS result is optimistically biased.
7. **Unadjusted swap.** Simulators exclude swap. Swap-adjusted S4 is about +0.057 R, which is about half the headline.
8. **Test mechanics.** Re-running the S4 OOS runner re-spends a single-use OOS look. The sealed-segment use must be logged in a registry (Holm correction later).

## 5. Phase 0 gaps still open

- S4 and forward_h4b signals not regenerated (need M1 data store).
- P1-P5, P7, P8, P9c not individually re-run.
- Liquidity Bot: not available; dropped from scope.
- `mm_results.csv` (24-market test): not available.

## 6. Outlook for Phase 1

No strategy meets Tier B today: none has positive net results on untouched data with a significant lower bound. Expected outcome: all existing strategies in shadow mode (Tier C), with Tier B only possible for module B after a frozen pre-registration and walk-forward on the multi-market scan. The eligibility scan will use XM's real specs (standard and Micro account types if available) and show the $500 capital table for both.
