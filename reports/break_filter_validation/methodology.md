# Methodology: yesterday high/low breakout filter, independent validation

Written 11 Dec 2026 BEFORE any result of this study. Read-only research. No MT5 connection, no new data,
no bot / config / approval change. Code: research/break_filter_validation/run.py.

## 1. Data (all local files)

| Set | File | Feed | Span | Role |
|---|---|---|---|---|
| H | research/ma_learn_m1 learn.load() | XM M1 | 2015-01-01 to 2022-12-31 | DEV = 2015-2019, OOS = 2020-2022 |
| R | work/sr_retest_m1.parquet (cached, not refreshed) | XM Global GOLD.i# M1 | 31 Aug to 11 Dec 2026 | "discovery" period: the earlier break_filter test was judged here, so it is NOT independent |
| R5 | work/h4b_rt_m5.parquet | Standard GOLD M5 | 16 Jul to 11 Dec 2026 | extra event-study check only |
| O | data/manual_levels/history.jsonl | owner's typed levels | 8 to 11 Dec 2026 | reported, too small to judge |

Times are broker server time (UTC+2/+3). Broker day = server day = 03:30 to 03:30 IST.

## 2. The breakout event (same definition as the filter, ma_demo bounce.fresh_break)

- Yesterday = the last earlier server day with at least 600 one-minute candles. PDH / PDL = its high / low.
- Day open = first price of today's server day.
- Up event: the first 5-minute candle of today (opening 01:00 to 21:55 server) that CLOSES above PDH, only if the day opened below PDH.
  Down event: mirror with PDL (day opened above PDL). At most one up and one down event per day.
- Note: the live rule only requires the open to be on the inside of THAT level (an up break is allowed on a day that opened below PDL).
  Events on days that opened outside the full range are flagged (gap_open) and reported separately.
- Confirmation time t0 = the close of that 5-minute candle; price P0 = its close. Everything measured uses data after t0 only.
- Daily ATR = 14-day Wilder ATR of daily candles up to YESTERDAY (known at t0). M5 ATR = 14-candle Wilder ATR of 5-minute candles up to t0.

## 3. Q1 continuation (measured on 1-minute candles after t0)

Primary definition (fixed now): within 60 minutes after t0, CONTINUATION = price moves k = 0.25 x daily ATR beyond P0 in the break direction
BEFORE it moves k against it. REVERSAL = the opposite. UNCLEAR = both in the same minute (excluded). NO-RESOLUTION = neither in 60 minutes.
Continuation rate = CONT / (CONT + REV). Because both barriers are the same distance from P0, a random walk gives about 50%.
Sensitivity (reported, not used for the verdict): k = 0.10 and 0.50 x daily ATR; horizon 30 and 120 minutes.
Also reported: the earlier study's definition (barriers measured from the level, not from P0) to check the old "76%" figure,
FAILED BREAKOUT = a 5-minute close back on the inside of the level within 60 minutes, and the signed move after 60 minutes (in daily-ATR units).
Confidence intervals: Wilson 95% for rates; for anything summed, a bootstrap that resamples whole days (keeps an up and a down event of the same day together), 2000 draws.

## 4. Q3 strength and Q4 conditions (reported, not used to change the filter)

- Strength = (P0 - level) / M5 ATR (sign so that beyond = positive). Small / moderate / strong = terciles computed on DEV only, applied unchanged to OOS and recent.
- Volatility = yesterday's daily ATR / median daily ATR of the previous 100 days; low / mid / high = DEV terciles.
- Trend = daily ADX(14) up to yesterday: sideways < 20, mixed 20-25, trending >= 25.
- Session of t0: Asia 01:00-08:59, London 09:00-14:59, New York 15:00-21:59 server.

## 5. Q2 / Q5 Level Bounce replay

- Engine: research/sr_retest_touch4/run.py replay, which calls the live ma_demo/bounce.py rules (bounce, failed breakout, confirmed breakout,
  sideways rule, stop limits, half lock, weak stop, breakout trail). One trade at a time, 4 a day. No retest entry. The temporary trailing freeze is NOT applied (full rules).
  The cached M1 file is read directly; the MT5 refresh branch is disabled.
- Levels: no history of the owner's levels exists before 8 Dec 2026, so the proxy levels are the daily pivots (P, R1-R3, S1-S3) of yesterday.
- 2015-2022 prices are multiplied by one constant (3650 / median close of 2015-2022) so the bot's fixed-dollar rules (stop 10.00, touch 2.00, ...)
  meet price swings of today's size; costs are today's (spread 0.26 every trade + stop slippage 0.12 or 0.30). This is a proxy assumption.
  XM standard account: no commission.
- Durations: 0 (no filter), 15, 30, 45, 60, 90, 120 minutes. Each is a full replay (a skipped signal frees the bot for later signals).
- Reported per duration and period: signals blocked, removed losers (losses avoided $), removed winners (profit missed $), trades added later,
  net $, change vs no filter with a day-bootstrap 95% CI, max drawdown and its change, BUY / SELL split.
- 60 minutes is the pre-chosen duration (it came from the 60-minute measurement window, not from optimisation). The other durations are sensitivity only.

## 6. Verdict rules (fixed now)

Event part (E) holds if, with the primary definition, the continuation-rate 95% CI lower bound is above 50% in DEV and in OOS, for up and for down events separately.
Filter part (F), 60 minutes, slippage 0.12 and 0.30:
- PASS: E holds AND the net change is > 0 in DEV and in OOS at both slippages AND the 2015-2022 day-bootstrap 95% CI of the change is above 0
  AND removed BUY trades and removed SELL trades both lost money in total over 2015-2022.
- FAIL: E fails in the opposite direction (CI upper bound <= 50% in DEV or OOS), OR the net change is <= 0 in both DEV and OOS at both slippages.
- INCONCLUSIVE: anything else.
The recent period (discovery) and the owner-level period are reported but do not decide the verdict.
No threshold, duration or definition is changed after results are seen.
