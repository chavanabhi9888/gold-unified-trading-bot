# BTCUSD backtest of the project's strategies - protocol (written BEFORE any BTC result was seen)

**Purpose.** Audit and backtest every strategy of the project on BTCUSD, exactly as frozen. Research only: no order is ever sent, no existing file is modified (new files only, under `research/btc_backtest/`, `work/btc_bt/`, `reports/btc/`).
**Rule of this study (owner's instruction, 2026-11-26): no code or parameter change.** Frozen strategy code is run as it is (through its byte-identical vendored copies in `legacy/`, hash-checked). Where a frozen module needs a cost or data INPUT for a different instrument, only the input is supplied, never the strategy logic.

## Data
- `data/btc/BTCUSD_{D1,H4,H1,M15,M5,M1}.parquet`: XM Standard BTCUSD, broker server time (same convention as the gold data), closed bars only. Point 0.01, contract size 1.
- Analysis window: signals from **2018-01-01** to the end of data (2026-11-25). Data before 2017-04 is too sparse and is used only as indicator warm-up (D1 EMA200 etc.).
- Periods (same boundaries as the gold work; nothing is tuned, so they are only reporting slices): **dev 2018-2022, val 2023-2024, test 2025-2026**.
- The market is not gold: BTCUSD trades 24/7 (it has weekends since ~2022; earlier it was 24/5 on this broker), the quoted spread is large (recorded median reported in the data audit), and BTC rose ~30x in the window. All three are reported, not corrected.

## Strategies and arms (all frozen, no parameter changes)
| Strategy | Signals | Trade outcome |
|---|---|---|
| S4, S4N | frozen `DonchianTSMOM(N=80)` / `NewsAwareS4` on BTC H4 | frozen `research.backtest.run_backtest` on BTC M1 (trailing stop 3.0 ATR, initial stop 2.5 ATR, 40-day clock) |
| forward_h4pb | frozen `strategies.generate` (EMA20/50 pullback, D1 trend) via `adapters/h4pb_adapter.py history` | the frozen research engine's rules (RR 3, 30-bar horizon), reproduced by `gold_unified.native_shadow.replay` (verified equal to the frozen engine to 1e-9 on gold) |
| forward_h4b | frozen `SessionBreakout` via `adapters/h4b_adapter.py history` | the frozen scalp_system engine's rules (mode B, 15% cost filter), reproduced by `replay` (verified equal on gold) |
| P6, P9b | frozen `strategy.build_levels` + `compare_versions.run_version` | n/a if the frozen rules cannot trade the instrument (see below) |

- **P6 / P9b audit first.** The frozen rules contain dollar constants made for gold: stop between `MIN_SL = $1.5` and `MAX_SL = $15`, zones of $0.3-$3, `SL_BUFFER = $0.5`, and (P6/P9b) a stop of at least 1.5 / 2.5 x ATR(14). A trade is possible only if 1.5 x ATR <= $15, i.e. ATR(14) <= $10 on M15. The study measures BTC's M15 ATR and runs the frozen code on a sample window. If no trade is possible, the result is "cannot trade BTCUSD as frozen", and a rescaled variant is NOT run without the owner's approval (it would be a different strategy).
- One position at a time (the frozen backtest convention) is the primary result. Overlapping positions (the live/demo behaviour) are reported as a second line for h4pb and h4b.

## Costs
- **Base:** the recorded per-bar spread (points x 0.01; a zero is replaced by the last real spread), and the frozen slippage constants ($0.10 on market entries and stops). For S4 the frozen `CostModel(spread_cap=3.0)` would replace any BTC spread above $3 with $0.40, which understates the cost by two orders of magnitude, so its input is set to `spread_cap = 1e9` (spread supplied as recorded). This is an input, not a logic change.
- **Stress:** base plus 2 basis points of price per adverse fill (entry, and any stop or market exit), expressed in R with the signal's own stop distance. BTC slippage in a fast market is far above $0.10; the stress line shows what that does.
- Swap (BTC long -2417 points/day = about -$24 per 1.0 lot per day) is NOT modelled; for a 5-day h4pb hold it is about 0.04R, for S4's longest holds more. Reported as a caveat.

## Reporting and interpretation rules
- For every strategy and arm: trades, win %, average R, total R, profit factor, maximum drawdown in R, by period and by year, long vs short, bootstrap 95% interval of the average R (10,000 resamples of trades), and a buy-and-hold benchmark of BTC itself.
- **Nothing is selected or tuned.** No arm is dropped because it looks bad, none is added because it looks good.
- "Evidence of an edge" requires, for the full 2018-2026 sample: average R > 0 AND the lower 95% bound > 0 AND positive average R in at least two of the three periods. Anything else is reported as "no evidence", not as "no edge".
- 4 strategies x 2 cost lines are compared; with that many looks a single interval just above zero is weak evidence, and the report says so.
- Long-biased results during a 30x bull market are expected to look good; the long/short split and the benchmark are there to show that.


## Amendment 1 (2026-11-26, after the P6 sample run, BEFORE any P6 / P9b trade result was computed)
The protocol's statement that P6 / P9b "cannot trade" if 1.5 x ATR > $15 was wrong. The sample run on BTC produced signals (6 P6 / 2 P9b in a 2019 window, 13 / 8 in 2025-26) because the frozen **pattern** setups (flags, triple bottom, hammer) are not subject to the $15 stop cap (they use `PATTERN_MAX_SL_ATR`), and in quiet periods the S/R setups can pass too. So P6 and P9b ARE backtested in full, as frozen: one M15 window from 2017-10 (history for the levels), signals counted from 2018-01-01, frozen `backtest.simulate` (one trade at a time, stop first in a shared candle) with the recorded spread of the signal bar as its `spread` input. The legacy simulator charges the spread only on SELL fills; the BUY entry (filled at the ask) is charged here as `spread / stop distance` so that buys and sells pay alike. Both the legacy R (`r_legacy`) and the adjusted R are stored; the adjusted R is the Base figure. Stress = Base + 2 bp per adverse fill.

## Amendment 2 (2026-11-26, owner's request, after the main report)
S4 was additionally run long-only and short-only (`s4_long_short.py`, results in `reports/btc/S4_LONG_SHORT.md`). This is a post-hoc decomposition of an already-seen result: it is descriptive, not a new strategy, and not evidence on its own. Frozen S4, no parameter change; each side run separately with the same costs (Base, Stress, Gross).
