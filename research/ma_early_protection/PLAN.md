# Early profit protection for MA 1m and MA 5m (written 6 Dec 2026, before any result)

Read-only study. No bot, configuration, approval or live file is touched; output only in `research/ma_early_protection/` and `reports/ma_early_protection/`.

Question: does protecting a trade earlier than today (MA 1m: +5 -> stop +1; MA 5m: +4 -> stop +1, then 4 behind) raise the **expectancy per trade**?

## Data and periods
- GOLD M1 candles 2014-06 .. 2022-12 (`research/ma_learn_m1/learn.py`). **No tick data exists for these years** (the only ticks are two news-event files from Nov and Dec 2026). Stop execution is therefore modelled from candles with the conservative rules below.
- 2023-2026 is **not used** (standing owner rule: no new scalping variation on that data).
- **In-sample 2015-2019**: the only period used to choose parameters. **Out-of-sample 2020-2022**: looked at once, for the chosen model of each family. The out-of-sample years are not truly untouched: earlier studies of the baseline bot used them (ma_dynamic_exit, ma_entry_filters, ma_v2_replay). The report says so.
- Prices are scaled to today's volatility (M1 ATR(14) of the signal candle / 1.8), exactly as the earlier studies: "$" = gold price units at 0.01 lot today.

## Trades (identical for every model)
- MA 1m: every EMA 9/21 cross, entry at the next candle open, stop 6.00 from the fill, safety target 60, 60-candle limit, existing LINE/TREND exit after +5 (`ma_demo/sr.py`).
- MA 5m: every EMA 20/50 cross of a closed M5 candle that closes before 23:12 server time, entry at the next open, stop and target from the bot's own support/resistance plan (`sr.plan`, rebuilt with the same swing levels), +4 -> +1 then 4 behind the best, target +1R when price enters the last 0.25R, exit at the first opposite cross of a closed M5 candle, no time limit (cap 4000 M1 candles, counted). Simulated on M1 candles.
- **Every cross is judged alone**, so every model has the same trades. Totals can therefore not improve by taking fewer trades. A second table applies the bot's own sequencing (MA 1m: one side at a time, 40 a day; MA 5m: no new entry while a position is open) to the baseline and the chosen models.
- Entry rules, targets, crossover and time exits are never changed. Stops never move backwards.

## Execution model (all models alike)
- Stop fills at the worse of the stop and the candle open (gap), minus slippage. Market exits fill at the next open minus slippage. Targets fill at the target.
- Inside a candle the adverse extreme is assumed to come first (stop-first). BUY exits on the Bid, SELL on the Ask.
- Costs, today's dollars: spread 0.27, entry slippage 0.03, stop and market-exit slippage 0.12, commission 0 (the ledger shows 0 commission; ultra-low account). Cost sensitivity: LOW (spread 0.20, slip 0.05) and HIGH (spread 0.40, slip 0.30, commission 0.20).
- **Delayed** (primary): a new protective stop is active from the next candle; if the price is already through it at the candle close, the trade is closed at market. **Instant** (optimistic bound): active at once; if the candle closes through it, filled at the stop minus slippage. The bot checks every 3 seconds, so the truth lies between them.
- No future candle is used: a stop decided on candle k works from k+1.

## Models
Baseline = the bot today. The others only **add** a stop; the existing rules still run.
- **STAGED(T, L)**: once the best price is +T, stop to +L (never lower). MA 1m: T in 2, 2.5, 3, 3.5, 4, 4.5 and L in 0.5, 1.0. MA 5m: T in 2, 2.5, 3, 3.5 and L in 0.5, 1.0.
- **BE(T, B)**: break-even with a cost buffer: stop to +B at +T; B = 0.15, 0.30, 0.50 (exit slippage 0.12 plus a margin). T in 2, 3, 4 (MA 1m) / 2, 3, 3.5 (MA 5m).
- **ATR(T, k)**: from +T the stop follows the best price at k x ATR (MA 1m: ATR(14) of M1; MA 5m: ATR(14) of the last closed M5), T in 2, 3, 4 and k in 1, 1.5, 2, 3.

## Selection and decision
- Per family choose, on 2015-2019 only, the parameter set with the best mean gain over the baseline per trade (delayed execution, base costs). Then evaluate that one on 2020-2022. All other cells are shown for information only.
- Bootstrap (blocks of one day, 2000 draws) for the paired difference per trade. Because 8 looks are taken (4 families x 2 strategies) the interval is 99%.
- **PASS**: out-of-sample gain per trade > 0 with the interval above 0 under delayed execution and base costs; AND in-sample gain > 0; AND still > 0 under instant execution; AND still > 0 under HIGH costs; AND out-of-sample max drawdown not worse; AND positive in at least 3 of the 4 out-of-sample... (years 2020, 2021, 2022: at least 2 of 3).
- **FAIL**: out-of-sample gain <= 0, or the interval is entirely below 0.
- **INCONCLUSIVE**: everything else (for example better only if execution is instant).
- Whether the model is profitable on its own (net > 0) is reported separately: PASS means better than the baseline, not profitable.

## Checks before any result is trusted
1. Fast simulation = slow single-trade reference, exit candle and result, 200 trades per model type and mode.
2. MA 1m baseline LINE/TREND decisions = `sr.m1_exit_step` of the bot on random windows.
3. Rebuilt MA 5m levels and plan = `sr.levels` + `sr.plan` on random signals.
