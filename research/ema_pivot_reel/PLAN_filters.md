# Choosing "final rules" per timeframe for the reel strategy (written 29 Nov 2026, before any filtered result)

Owner's request: final rules, avoiding factors that raise the chance of loss, separately for M1, M5, M15 and H1.

## Data
**Only 2015-2022 is loaded.** Tuning on 2023-2026 is covered by the owner's stop of 28 Nov; the 29 Nov permission was for testing the reel strategy as it was.
Choose on **2015-2019**; check **once** on **2020-2022**. (The unfiltered M5 strategy's results for these years are already known; no filtered result is.) Main costs (recorded spread + $0.10 slippage).

## Common rules (from PLAN.md)
EMA 22/55 cross; the cross candle closes after 07:00 and by 16:00 UTC; entry at the next M1 open; one trade at a time.
- M1, M5, M15: **daily** Traditional pivots; exit also at the opposite cross or 16:00 UTC.
- H1: **weekly** Traditional pivots (TradingView's "Auto" uses weekly pivots above 15 minutes); no 16:00 exit (only stop, target or opposite cross).

## Starting point per timeframe
The best of 4 by average net per trade on 2015-2019: stop at the crossover level or at the 10-candle high/low, with the first or second pivot target. The $0.50 stop is not offered (it cannot be traded sensibly).

## Conditions that may be added (all known at entry)
1. Trend: close on the trade's side of the EMA200 of the same chart.
2. Higher chart agrees: last finished higher candle closes on the trade's side of its EMA55 (M1 uses M15, M5 uses H1, M15 uses H4, H1 uses D1).
3. Pivot side: BUY only above the daily pivot P, SELL only below.
4. Skip 07:00-10:00 / skip 10:00-13:00 / skip 13:00-16:00 UTC.
5. No other cross in the 20 candles before.
6. Signal candle body in the trade's direction at least 0.5 x ATR(14).
7. Signal candle tick volume above its 20-candle average.
8. ATR(14) at or above its 100-candle median / below it.
9. Planned reward at least 1 x / 2 x the planned risk.
10. Costs (spread + $0.20) at most 15% / 25% of the planned risk.
BUY-only or SELL-only is not offered: it would mostly copy gold's past direction.

## How conditions are chosen (no hand picking)
Add, one at a time, the condition that raises the 2015-2019 average net per trade the most. It is added only if it raises it by at least $0.05, leaves at least 150 trades in 2015-2019, and improves the yearly average in at least 4 of the 5 years. At most 3 conditions.

## What makes a timeframe's rules "usable"
On 2020-2022: net above $0, profit factor at least 1.20, at least 2 of 3 years positive and at least 100 trades; AND the 2015-2019 result of the chosen rules has net above $0.
Otherwise that timeframe is reported as **no usable rule**, and the rules are shown only as "best found, not for trading".
Dozens of combinations are tried per timeframe, so a good 2015-2019 figure is expected by chance; only the 2020-2022 check counts.
