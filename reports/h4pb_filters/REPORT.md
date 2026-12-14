# h4pb filters, 2015-2022, 0.01 lot

h4pb: which filter is unnecessary, and what limits big losses. 2015-2022 gold H4 / D1 (from M1). Research only: no order, nothing in the bot changes.

Frozen rule (legacy/h4pb ema_pullback 20/50, D1 alignment): daily trend filter; H4 EMA20 above EMA50 and close above EMA50; the previous close above its EMA20; the candle touches EMA20 and closes
back above it (SELL mirrored). Stop = 3-candle extreme + 0.25 ATR, kept between 0.8 and 3 ATR; target 3 x stop; 30-candle limit. One filter is removed (or the stop cap changed) at a time.
Each signal counted alone. Costs: 0.26 spread + 0.10 slippage on entry and stop exits. 0.01 lot.

| version | trades | win % | total $ | average R | profit factor | worst loss $ | average loss $ | years positive |
|---|---|---|---|---|---|---|---|---|
| As now | 626 | 29.9 | +267 | +0.038 | 1.07 | -35.2 | -8.71 | 4 of 8 |
| Without daily trend filter | 1180 | 29.1 | +177 | -0.004 | 1.02 | -52.4 | -8.52 | 5 of 8 |
| Without 'H4 close beyond 50 EMA' | 626 | 29.9 | +267 | +0.038 | 1.07 | -35.2 | -8.71 | 4 of 8 |
| Without 'previous close' check | 947 | 32.3 | +888 | +0.087 | 1.15 | -35.2 | -9.15 | 6 of 8 |
| Without the two small checks | 947 | 32.3 | +888 | +0.087 | 1.15 | -35.2 | -9.15 | 6 of 8 |
| Max stop 2 x ATR (now 3) | 626 | 29.7 | +238 | +0.041 | 1.06 | -35.2 | -8.61 | 4 of 8 |
| Max stop 1.5 x ATR | 626 | 28.8 | +99 | +0.039 | 1.03 | -34.0 | -8.35 | 4 of 8 |
| Without two small checks + max stop 2 ATR | 947 | 32.0 | +890 | +0.091 | 1.15 | -35.2 | -8.98 | 6 of 8 |
