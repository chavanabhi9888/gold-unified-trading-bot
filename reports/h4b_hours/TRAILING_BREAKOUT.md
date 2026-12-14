# Every session breakout with trailing stop and target, 2015-2022, 0.01 lot

NEW h4b-style idea (owner, 3 Dec 2026): take every session breakout, trail the stop and the target. Rules fixed BEFORE the first run; nothing is tuned afterwards. 2015-2022 only. Research only.

Ranges : London 07:00-08:00 and New York 13:30-14:30 UTC. Breakouts until the New York range starts / until 16:00 New York time (the demo's longer hours).
Entry  : the first M5 CLOSE outside the range, once per session and direction; entry at the next candle's open. No range-size or cost filter. Not in the last 30 minutes before the daily rollover.
Stop   : 2 x ATR(14) of M5 from the entry (R = that distance).
Trail  : once the best price is +1R, the stop follows 1R behind it (so it starts at break-even) and never moves back. The target keeps moving ahead, so the trailing stop is the exit.
Exit   : stop, or flat before the daily rollover, or after 96 M5 candles.
Variants: A = as above.  B = A, but the breakout candle must also have volume above 1.5 x its 20-candle average.

## Recorded historical spread

| rules | trades | trades a day | win % | net $ | avg $ | avg R | profit factor | years positive |
|---|---|---|---|---|---|---|---|---|
| A: every breakout | 4949 | 2.4 | 36.9 | -2567 | -0.519 | -0.267 | 0.65 | 0 of 8 |
| B: breakout with volume | 3528 | 1.7 | 34.6 | -1903 | -0.539 | -0.319 | 0.58 | 0 of 8 |

## Constant 0.26 spread

| rules | trades | trades a day | win % | net $ | avg $ | avg R | profit factor | years positive |
|---|---|---|---|---|---|---|---|---|
| A: every breakout | 4949 | 2.4 | 38.8 | -2221 | -0.449 | -0.223 | 0.68 | 0 of 8 |
| B: breakout with volume | 3528 | 1.7 | 37.1 | -1607 | -0.456 | -0.259 | 0.63 | 0 of 8 |

Variant A with no spread (slippage only): 4949 trades, net -933 $, average -0.189 $, years positive 2 of 8.
