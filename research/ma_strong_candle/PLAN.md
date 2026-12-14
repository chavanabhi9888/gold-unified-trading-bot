# MA_M1: trade only crossovers on a strong signal candle (written 10 Dec 2026, before any result)

Owner asked after the 139 demo trades (30 Nov - 10 Dec) showed winners had bigger signal candles (median body 0.68 x ATR vs 0.42 for losers).
Research only: no order, no bot change. History test on 2015-2022 only, same method and exit replay as research/ma_sideways (every EMA 9/21 cross judged alone, today-like cost).

Rule (fixed now): a cross is TAKEN when the signal candle's body IN THE TRADE DIRECTION is at least K x ATR(14) of M1: side * (close - open) >= K * ATR.
Main K = 0.5. K = 0.3 and 0.7 are shown for context only and do not decide.

Worth adding only if, for K = 0.5, $ per trade is above 0 in both 2015-19 and 2020-22.
Weaker note (not a pass): better than no filter in both periods.
Caveat fixed now: the replayed exit is the research model of the older MA_M1 exit (ATR stop), not today's ladder and quick exit.
