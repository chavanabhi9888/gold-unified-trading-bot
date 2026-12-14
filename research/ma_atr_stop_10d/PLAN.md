# MA 1m first stop sized by ATR, last 10 days only (written 7 Dec 2026, before any result)

Owner request (7 Dec 2026): test the ATR-sized first stop on the **last 10 days of data only**. This is a one-time exception to the standing rule "no new scalping variation on 2023-2026 data"; it covers only this test. Read-only: no bot, config or live file is touched.

- Data: MT5 demo M1 candles, 27 Nov - 7 Dec 2026 (real prices, no scaling, real dollars at 0.01 lot). Every EMA 9/21 cross judged alone (same trades for all models). Costs: spread 0.27, entry slip 0.03, stop/market slip 0.12, commission 0. Delayed execution (as in ma_early_protection). Rules, +5 arm, +1 lock, LINE/TREND exit, 60-candle limit unchanged: only the first stop changes.
- Models: baseline stop 6.00; ATR stop = k x ATR(14, M1, signal candle) with k = 1.5, 2, 2.5, 3 (stop never below 3.00). All k shown, none chosen.
- Two views: (a) same lot: $ per trade; (b) same money risk: result scaled to a 6.00 risk (net x 6 / stop).
- Verdict: PASS = both views above baseline AND 95% day-block bootstrap range of the gain above 0. FAIL = gain <= 0 in either view. Otherwise INCONCLUSIVE. With about 10 days the sample is small: a PASS would still only be a hint, and it cannot choose a setting.
