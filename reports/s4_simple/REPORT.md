# S4 and S4 BTC: simpler rules

S4 (gold) and S4 BTC: which rule blocks signals, and what simpler rules would have done. Rules fixed before the run. Research only: no order, nothing in a bot changes.

Current rules: H4 close beyond the previous 80 candles' high / low, 50 EMA sloping the same way (over 6 candles), first close beyond only. Stop 2.5 ATR, stop trails 1.2R behind the best price from
the start, 40-day limit. Each signal is counted alone. Entry at the next candle's open. Stop checked first inside a candle; the trail moves after a candle closes.
Costs: gold 0.26 spread + 0.10 slippage each side; BTC 0.04% of price in total. 0.01 lot (gold: 1 price unit = 1 USD; BTC: 0.01 coin).

## GOLD
Last 10 trading days: from 19 Nov. History: Jan 2015 to Dec 2022.

| rules | signals, last 10 days | history trades | win % | total $ | average R | profit factor | years positive |
|---|---|---|---|---|---|---|---|
| A: now (80 candles, slope, first only) - current trailing | 2 | 458 | 34.7 | -286 | +0.045 | 0.93 | 4 of 8 |
| B: without EMA slope - current trailing | 2 | 458 | 34.7 | -286 | +0.045 | 0.93 | 4 of 8 |
| C: without first-close-only - current trailing | 5 | 668 | 37.3 | +280 | +0.129 | 1.05 | 4 of 8 |
| D: 40 candles, no slope - current trailing | 3 | 655 | 34.0 | -646 | +0.030 | 0.89 | 5 of 8 |
| E: 20 candles, no slope - current trailing | 3 | 919 | 33.5 | -930 | +0.024 | 0.89 | 4 of 8 |
| A: now (80 candles, slope, first only) - new trailing: after +1R, 1R behind | 2 | 458 | 47.6 | -245 | +0.050 | 0.95 | 4 of 8 |
| B: without EMA slope - new trailing: after +1R, 1R behind | 2 | 458 | 47.6 | -245 | +0.050 | 0.95 | 4 of 8 |
| C: without first-close-only - new trailing: after +1R, 1R behind | 5 | 668 | 49.7 | +87 | +0.107 | 1.01 | 4 of 8 |
| D: 40 candles, no slope - new trailing: after +1R, 1R behind | 3 | 655 | 45.8 | -446 | +0.048 | 0.93 | 5 of 8 |
| E: 20 candles, no slope - new trailing: after +1R, 1R behind | 3 | 919 | 47.0 | -470 | +0.062 | 0.95 | 4 of 8 |

## BTC
Last 10 trading days: from 23 Nov. History: Apr 2017 to Dec 2022.

| rules | signals, last 10 days | history trades | win % | total $ | average R | profit factor | years positive |
|---|---|---|---|---|---|---|---|
| A: now (80 candles, slope, first only) - current trailing | 1 | 327 | 44.0 | +109 | +0.317 | 1.06 | 3 of 6 |
| B: without EMA slope - current trailing | 1 | 329 | 44.4 | +161 | +0.327 | 1.09 | 3 of 6 |
| C: without first-close-only - current trailing | 1 | 473 | 45.0 | +349 | +0.345 | 1.16 | 3 of 6 |
| D: 40 candles, no slope - current trailing | 1 | 466 | 43.8 | +373 | +0.268 | 1.16 | 4 of 6 |
| E: 20 candles, no slope - current trailing | 4 | 663 | 42.8 | +241 | +0.237 | 1.07 | 4 of 6 |
| A: now (80 candles, slope, first only) - new trailing: after +1R, 1R behind | 1 | 327 | 55.7 | +339 | +0.372 | 1.17 | 3 of 6 |
| B: without EMA slope - new trailing: after +1R, 1R behind | 1 | 329 | 55.9 | +396 | +0.385 | 1.20 | 4 of 6 |
| C: without first-close-only - new trailing: after +1R, 1R behind | 1 | 473 | 57.3 | +676 | +0.409 | 1.26 | 3 of 6 |
| D: 40 candles, no slope - new trailing: after +1R, 1R behind | 1 | 466 | 54.1 | +525 | +0.315 | 1.19 | 5 of 6 |
| E: 20 candles, no slope - new trailing: after +1R, 1R behind | 4 | 663 | 53.2 | +527 | +0.275 | 1.14 | 4 of 6 |

