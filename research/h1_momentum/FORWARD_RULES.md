# H1 breakout BUY: record-only forward test (rules fixed on 27 Nov 2026, 13:50 UTC)

**Sends no orders.** It only saves what the rule would have done. No change to any bot, configuration or frozen file.

## Rule (V1 of `PLAN_volume10.md`, BUY only; code: `backtest_volume10.signals`)
- Closed H1 GOLD candle (Standard terminal): close above the highest high of the previous 24 H1 candles (previous candle was not above its own); green body at least 1.0 x ATR(14) of the candle before; tick volume above the average of the previous 10 candles.
- Entry: open of the next H1 candle plus that M5 candle's recorded spread. Stop 1.5 x ATR below. Target 3R. After 48 H1 candles exit at the close.
- One trade at a time. Stop and target are checked on closed M5 candles, stop first.

## What is counted
- Only signals whose candle closes at or after 13:50 UTC on 27 Nov 2026. Earlier signals (including the one of the morning of 27 Nov) are not counted.
- "Seen late" = saved more than 10 minutes after the candle closed (for example the PC was off). Counted, but marked, and the total is also shown without them.
- R = result / stop distance. A second figure takes $0.20 more per trade for slippage (approximation).

## Review (no early conclusions)
- **30 and 60 finished trades:** progress only, no decision.
- **Stop early:** the total falls 35R from its highest point (the worst in the history test). Then: worse than history, end the test.
- **100 finished trades:**
  - average R zero or below: NOT SUPPORTED, end;
  - average R above zero: report it with its 95% range. This is NOT proof. The owner then chooses to keep recording or to discuss a small demo trial. Nothing changes automatically.
- Known in advance: one trade's result varies widely (standard deviation 1.8R), so at 100 trades the average is only known to about +/-0.35R, while the history average is +0.148R. In the history, 29% of 100-trade stretches ended at zero or below. So 100 trades can fail by bad luck, or pass by good luck.
- About 6 signals a month in the history: 100 trades take roughly 16 months.
- The rule is never changed during the test. Any change starts a new test from zero.
