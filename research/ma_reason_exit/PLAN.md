# MA_M1: close a trade early when a losing reason appears (written 10 Dec 2026, after the demo replay, before the history run)

Owner: "close the trade whenever the reason for a loss appears". Demo tick replay of 139 trades (scratch): R5 +15.9 vs today's exit, R3 +4.0, but each was worse in one half.
Research only. 2015-2022, every EMA 9/21 cross, the research exit model (research/ma_dynamic_exit/switch.trade, mode S1, today-like cost), with ONE added check:
while the trade has not yet reached the model's arming level (2.8 ATR), on every closed candle after the entry candle:
- R5 (MAIN): that candle and the one before it both closed against the trade (BUY: two red candles; SELL: two green), both after the entry candle -> close at that candle's close.
- R3 (context): that candle's body against the trade is at least 1 ATR -> close at its close.
Worth adding only if R5 is better than no check in $ per trade in BOTH 2015-19 and 2020-22.
