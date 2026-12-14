# Reel strategy: final rule sheets (29 Nov 2026)

**Status: NOT FOR REAL OR DEMO ORDERS. No timeframe passed.** These are the best rules found by the method in `PLAN_filters.md` (chosen on 2015-2019, checked once on 2020-2022). Results: `reports/ema_pivot_reel/FINAL_RULES_REPORT.md`. 2023-2026 was not used.

## Rules shared by all timeframes
- XAUUSD, 0.01 lot, one trade at a time.
- Indicators: EMA 22 and EMA 55. London box 07:00-16:00 UTC (12:30-21:30 IST).
- BUY: a candle closes with EMA22 above EMA55 after being at or below it. SELL: the mirror.
- The cross candle must close after 07:00 and by 16:00 UTC.
- Enter at the next price after that candle closes.
- A SELL stop is hit on the Ask: place it one spread above the chart level.
- Skip the trade when the stop is already passed, or the target would not give a profit after costs.
- Close at the opposite crossover.

## Per timeframe
| | M1 | M5 | M15 | H1 |
|---|---|---|---|---|
| Pivots (Traditional) | daily | daily | daily | weekly |
| Stop | crossover level (the far EMA at the cross candle's close) | crossover level | highest high (SELL) / lowest low (BUY) of the last 10 candles | crossover level |
| Target | first pivot level beyond the price | same | same | same |
| Extra condition | none helped | cross candle's tick volume above the average of the 20 before | last finished H4 close on the trade's side of H4 EMA55; no entry from 13:00 to 16:00 UTC | none helped |
| Also close at 16:00 UTC | yes | yes | yes | no |
| 2020-2022 check, net | -$4,491 | -$696 | -$234 | +$279 (2015-2019: -$41) |
| Verdict | not usable | not usable | not usable | not usable (record-only candidate at most) |
