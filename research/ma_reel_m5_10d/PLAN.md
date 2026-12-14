# MA 5m: the four Reel rules vs the current rules (written BEFORE any result)

Owner request 8 Dec 2026: "yes run backtest" (the Reel rules added to MA_M5 in work/ma_scalp, not deployed). READ-ONLY: reads MT5 data of the demo terminal, writes only reports/ma_reel_m5_10d/ and caches in work/.

## Cases (all use the live code of work/ma_scalp/ma_demo: rules.DECIDE["MA_M5"], sr.levels, sr.plan, sr.near_level, sr.h1_trend, sr.lock_stop_candle, sr.m5_tp_extension, sr.pivots, sr.swing_level, sr.reel_session, sr.pivot_side, sr.reel_close_due)
1. CURRENT = today's live rules (S/R block + 1h-trend exception, stop beyond level min 5.00, candle trail, TP extension, close at opposite cross, no time limit).
2. NEW = all four Reel rules (pivot side, Asia + New York hours with 07:00 / Friday 20:30 UTC close, swing stop, pivot levels).
3. Each rule alone on top of CURRENT: pivot side only, hours only, swing stop only, pivot levels only.

## Method
- Test A (main): last 10 days of real broker ticks (cache from the 8 Dec entry-check study). Fill at the first tick 10 s after the cross candle closes (BUY ask, SELL bid); the stop / target are re-planned with the live quote at the fill, as the live code does. Stops and targets are checked on every tick (BUY exits bid, SELL exits ask). Trail, TP extension and the opposite-cross exit are judged once a minute on completed candles, like the live bot. Stop-outs add slippage 0.12 (sensitivity 0.30). One MA 5m trade at a time, at most 10 a day. 0.01 lot = $1 per 1.00.
- Test B (longer, rougher): as many weeks of M1 candles as the terminal gives, a price path made from each candle (open, adverse extreme, favourable extreme, close; spread fixed 0.30). Less exact, but more crosses. Same code.
- Not simulated: daily loss stop, health and drift checks, broker minimum stop distance.
- Report per case: trades, win %, average $, total $, positive days, worst day, max drawdown, day-block bootstrap 95% range, the trades each rule removes (count, total $), and how trades ended.

## Verdict rule (fixed now)
NEW is BETTER than CURRENT only if its total is higher at BOTH slippages in Test A AND in Test B. WORSE if lower in both tests. Otherwise INCONCLUSIVE. With so few trades the 95% range will be wide; the report must say so. No rule parameter is changed after seeing the result.
