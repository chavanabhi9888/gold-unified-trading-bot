# TCS: micro-compression + tick-speed breakout scalp, XAUUSD 0.01 lot

**Status: APPROVED WITH CHANGES by the owner, 28 Nov 2026, and frozen before any trade result was computed (development or validation).**
Owner's changes: (1) A, B and D kept; the 2015-2022 candle check is skipped. (2) C: the stall exit is 5 minutes instead of 3; breakeven, trail and 15-minute limit unchanged. (3) A baseline without the tick filters is added (section 6b). (4) $10 a day is a reported benchmark, not a pass gate; the verdict rests on net expectancy in both periods, profit factor, consistency, outlier tests and the -$10 daily limit.
Isolated research. No existing strategy, setting, task or approval file is touched. No orders.

## 1. Overlap check

| Earlier work | What it tested | Relation |
|---|---|---|
| `research_v2` `squeeze_breakout` (also in `legacy/h4pb/strategies.py`) | Bollinger-width squeeze then breakout on M15/H1/H4 candles | **Same setup family** (compression, then breakout). Its saved walk-forward row: 233 trades, about +0.04R, p about 0.29; no family survived Holm correction |
| `EDGE_RETAIL` H5 | compression to expansion on D1/H4 | same family; the project's round found no surviving edge. It states tick order flow was untestable then (no tick data) |
| `research_v2` section 11 | M5/M15 volatility-momentum and session opening-range scalps | related; all families negative at base costs |
| H4B, H4a | session opening-range breakout on M5 with candle volume | breakout of a fixed session range; H4B very weak, H4a negative |
| `research/scalp2` | M1/M5 candle breakouts (also inside-bar break, candle-volume filter) with $2 targets | all negative after costs |
| `research/m15_m5_m1`, `research/vwap_mr` | excluded by the owner | no M15 EMA, no retest, no VWAP, no fixed $2.50 target, no fade here |
| P6/P9b, S4/S4N, H4PB, GB4-C | levels, H4 channel, pullback, H1 momentum | different |

**What is new:** the entry trigger (speed and direction of live quotes while a 10-minute box breaks), execution decided tick by tick, and the exit design. **What is not new:** "tight range, then breakout".
No earlier tick-speed or tick-direction trigger was found in the searched projects.
**Limits of the data:** these are broker quotes, not trades. "Direction pressure" is the share of mid-price upticks and downticks. It is not order flow, and resting liquidity cannot be seen.

## 2. Feed check (`reports/tick_compression_scalp/FEED_CHECK.md`)
Sep 2025 to Nov 2026, whole months in both feeds:
- Quotes per day within about 1.4%; 10-second quote counts correlate 0.995 to 0.998.
- 10-second direction imbalance correlates 0.96 to 0.98; in busy windows the sign agrees 89% to 93% of the time.
- Median mid-price difference $0.00 to -$0.005; 99% of 10-second values within $0.12.
- **Spread differs:** median Standard $0.52, Ultra Low $0.22. At or below $0.35: Standard 0.6% of the time, Ultra Low 98%.

Conclusions: (1) setup and trigger are computed on the **mid price**, so they transfer between feeds; (2) a Standard run over the validation dates is **not independent evidence** (almost the same quote stream), only a cost comparison.
Development quote rates grew from about 108,000-170,000 a day (up to March 2024) to about 180,000-270,000 afterwards, so speed is measured **relative to the prior 30 minutes**, never as a fixed quote count.

## 3. Data split
- **Development:** Standard ticks, Nov 2023 to Jul 2025.
- **Validation:** Ultra Low ticks, 18 Aug 2025 to 27 Nov 2026. Comparison: Standard ticks, same dates.
- **Forward:** from 28 Nov 2026. Not opened.
- **Not untouched in the full sense:** both tick sets, including the validation dates, were already used for other strategies (M15/M5/M1 on Ultra Low; VWAP on Standard; spread measurements). No result of THIS rule set exists. The analyst has seen that earlier short-term rules lost in these periods.
- **2015-2022 candle proxy: not proposed.** Candles cannot give tick direction or the order of prices inside a minute; a proxy would be a different strategy.

## 4. Frozen candidate (ONE version; thresholds from development features only, `dev_thresholds.json`)
Times: broker server time in the files; sessions are defined in local time, so daylight saving is handled.
1. **Sessions:** London 08:00-11:00 London time, and New York 08:00-12:00 New York time. In development, quote activity is high in these hours (highest in the New York overlap); spread did not differ between them, so activity, not spread, supports the choice. The London window also follows the owner's suggestion.
2. **News:** no entry from 30 minutes before to **116 minutes after** NFP, CPI and FOMC (the measured time until the typical 1-minute range falls below 1.5 times a quiet day's), and 30 before to 30 after ISM (measured 6; 30 is a floor). The 30 minutes before is taken from S4N's frozen window: volatility does not rise before events, so it cannot be measured this way. **The calendar has only NFP, CPI, FOMC and ISM** (no PCE, GDP, retail sales, claims or Fed speeches).
3. **Spread:** at the entry quote, at most $0.35.
4. **Compression box:** 10 consecutive completed M1 mid candles whose high-low is at most **0.2622 x** the ATR(14) of the last finished H1 candle (development 10th percentile). Its high and low are then fixed. Armed for 5 minutes; checked at a session minute's close.
5. **Break:** the first quote with mid above the box high (BUY) or below the box low (SELL) fixes the side. During the next 10 seconds, the first quote still outside that side where BOTH hold gives the signal:
   - **speed:** quotes in the last 10 seconds / median 10-second count of the prior 30 minutes >= **1.562** (development 90th percentile);
   - **direction:** (mid upticks - downticks) / quotes in those 10 seconds, in the break's direction, >= **0.314** (development 90th percentile of its absolute value), with at least 10 quotes.
   Thresholds were measured on fixed 10-second blocks and are applied to the rolling 10 seconds.
6. **One attempt per box.** If there is no signal, or the entry is rejected, a new box may be armed from the next qualifying minute after the 10-second confirmation window (it may look much like the last). After a trade: no new box until 15 minutes after the exit.
7. **Entry:** first quote at least 250 ms after the signal quote (skip if none within 5 s), still inside the session. BUY at the Ask, SELL at the Bid, plus slippage.
8. **Stop:** BUY, tested on the Bid: box low - half the entry spread - $0.01. SELL, tested on the Ask: box high + half the entry spread + $0.01.
   **R** = planned net loss = distance from fill to stop + stop slippage. Skip if R > **$4.00**.
9. **Target:** net **+3R** (a single fixed value inside the owner's 2.5R-4R; the box already scales it with volatility). Limit order: no slippage, no better fill.
10. **Breakeven:** when the executable exit would give at least +1R net, the stop moves once to the price that nets $0.00 after stop slippage.
11. **Trail (only after breakeven):** at each completed M1 candle, BUY stop = lowest Bid low of the last 2 completed M1 candles - $0.01, only if tighter (SELL: Ask highs). The owner's "tick-momentum decay" alternative is **not used** (it would need further invented thresholds).
12. **Stall:** if the executable net has not reached +0.5R at any quote within 5 minutes of entry, close at the first quote at or after 5 minutes.
13. **Time limit:** 15 minutes. One position at a time.
14. **Daily limits** (day = broker server date): no new trade once realised + open <= -$7.50; **and** a trade is taken only if realised - R >= -$10.00; if realised + open reaches -$10.00, close at market. Gaps can still break -$10; every such day is counted.
15. **Costs:** real Bid/Ask, spread counted once; slippage $0.10 on entry, stop, stall, time and forced exits ($0.00 and $0.15 reported as sensitivity); commission $0; no swap.

## 5. How each data set is run
| Run | Quotes | Spread cap | Counts for the verdict |
|---|---|---|---|
| Development, main | Standard **mid** with a modelled $0.26 spread (Bid = mid - 0.13, Ask = mid + 0.13) | yes (never binds) | yes |
| Development, raw | real Standard Bid/Ask | **no cap** | no (sensitivity) |
| Validation, main | real Ultra Low Bid/Ask | yes | yes |
| Validation, comparison | real Standard Bid/Ask, same dates | **no cap** (with it almost nothing would trade) | no |

## 6. Verdict (fixed before results)
- **INCONCLUSIVE** if the main validation has fewer than 300 trades, or fewer than 100 BUY or 100 SELL.
- Otherwise **PASS** only if all hold:
  1. Gross (mid to mid, before spread and slippage) average above $0 in validation, with the lower bound of its 95% month-resampled range above $0.
  2. Net average above $0 in development main AND validation main, at $0.10 slippage.
  3. Validation profit factor at least 1.25.
  4. Validation net still above $0 without its best 5 days and, separately, without its best 10 trades.
  5. More than half of validation months and more than half of quarters have net above $0 (periods with trades).
  6. No day below -$10.00 (closed results) in development main or validation main.
  Otherwise **FAIL**.
- **Reported separately, not part of the edge verdict:** the +$10 average daily target (all session days, no-trade days as $0) and every day below -$10.00. A PASS with less than $10 a day is reported as "edge, target not met". No lot increase.
- One validation run. No change to any value after it.

## 6b. Baseline: the same tight range WITHOUT the tick filters
Identical in every rule except step 5: the signal is the first break quote itself (no speed, direction or 10-quote requirement). Run on all four data runs and the same slippage levels.
**Does the tick filter add edge?** "Yes" only if (filtered average net per trade - baseline average net per trade) is above $0 in development main AND validation main, and the lower bound of its 95% range in validation main (whole months resampled together) is above $0. Otherwise "not shown". This answer is reported next to the verdict and cannot turn a FAIL into a PASS.

## 7. Checks before the final report
Unit tests (no look-ahead cut test, Bid/Ask sides, spread once, daily limits, one attempt per box); an independent rebuild of every validation trade from raw ticks with 0 differences.

## 8. What is already known from development counts (no price after a signal was read)
`reports/tick_compression_scalp/DEV_MEASURE.md`: 439 session days, 642 signals within the $4 cap (304 BUY, 338 SELL), **1.46 a day**; median R $1.96; round-trip friction about 23% of R. Scaled to about 330 validation days: about 480 signals. Validation could give fewer if boxes are wider there (deliberately not measured).
**The $10 target:** at 1.46 trades a day and R = $1.96, even if EVERY trade reached +3R the average would be about $8.60 a day. This uses the median R and the development signal rate, so it is a guide, not a hard bound; it still shows the target is very unlikely at 0.01 lot.

## 9. Choices the owner approved (with the changes above)
A. Development gate uses the modelled $0.26 spread (section 5). Real Standard spreads would block about 68% of development signals with the $0.35 cap, and almost all validation-period trades.
B. The added daily rule "realised - R >= -$10". With the -$7.50 stop alone, a day at -$7.49 could take a $4.00 risk and plan a loss of -$11.49.
C. The exit definitions I fixed: 3R target, breakeven at +1R, 2-candle trail, 3-minute stall at +0.5R, 15-minute limit.
D. Continuing although the $10 target looks very unlikely and the validation dates have been used by other studies.
