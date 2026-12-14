# MA 1m scalp (MA_S1) backtest, last 10 days

Read-only. Real broker ticks (bid/ask) from the demo terminal; EMA 9/21 crosses on closed M1 candles. Nothing was changed or traded.

Period: 2026-11-27 08:13:00.138000011 to 2026-12-07 09:13:53.388999939 (server clock). Crosses found: 350.

Rules: stop 2.00, target 4.00, at +3.00 the stop trails 2.00 behind the best price, 60 candles, one side at a time, max 40 trades a day. Fill 10 s after candle close at ask (BUY) / bid (SELL). Profit is in dollars for 0.01 lot (1.00 price = $1.00).

| Case | Trades | Win % | Avg $ | Total $ | Positive days | Worst day $ | Max drawdown $ | Total 95% range (by day) |
|---|---|---|---|---|---|---|---|---|
| base (slip 0.12, trail applied at once) | 260 | 36 | -0.25 | -63.9 | 1/7 | -25.1 | 86.1 | -138 to 33 |
| no slippage | 260 | 36 | -0.15 | -40.0 | 1/7 | -21.2 | 75.6 | -113 to 55 |
| slip 0.30 | 260 | 36 | -0.38 | -99.7 | 1/7 | -31.1 | 105.4 | -175 to -1 |
| trail lag 5 s | 260 | 36 | -0.25 | -64.0 | 1/7 | -25.1 | 86.1 | -138 to 33 |
| trail lag 5 s + slip 0.30 | 260 | 36 | -0.38 | -99.8 | 1/7 | -31.1 | 105.5 | -175 to -1 |
| entry delay 20 s | 260 | 35 | -0.34 | -88.0 | 1/7 | -31.6 | 99.7 | -157 to -6 |
| stacking allowed both sides | 262 | 35 | -0.29 | -77.1 | 1/7 | -30.8 | 87.4 | -155 to 25 |

## Base case: how trades ended

| Exit | Trades | Avg $ | Total $ |
|---|---|---|---|
| stop | 166 | -2.13 | -353.5 |
| target | 61 | 4.00 | 244.0 |
| trail stop | 33 | 1.38 | 45.6 |

Average win 3.08, average loss -2.13. Win rate needed to break even with these averages: 41%.

## By day (base)

| Day | Trades | Total $ |
|---|---|---|
| 2026-11-27 | 39 | -3.7 |
| 2026-11-30 | 40 | -15.7 |
| 2026-12-01 | 40 | 28.0 |
| 2026-12-02 | 40 | -24.7 |
| 2026-12-03 | 40 | -25.1 |
| 2026-12-04 | 40 | -12.5 |
| 2026-12-07 | 21 | -10.2 |

## For comparison: the real MA 1m demo (stop 6) in the same period

76 closed trades, total $-28.8, average $-0.38.

## Limits

- 10 days is a small sample; the range column shows how wide the uncertainty is.
- Ticks from the terminal can miss a few trigger ticks; the real broker may fill stops a little worse or better.
- Daily loss stop ($60), spread filters and the live health checks are not simulated.
- This is a simple replay, not a proof. It does not approve or change any bot.