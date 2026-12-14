# MA_M1: enter only when at least one of three conditions holds (written 10 Dec 2026, before any result)

Owner (10 Dec): MA_M1 keeps running; skip crossovers in a flat market. Enter when ANY ONE of these passes, judged on the closed signal candle:
- A: ADX(14) of the last closed 15-minute candle >= 25
- B: the signal candle closes beyond the high (BUY) / low (SELL) of the 20 candles before it
- V: the signal candle's tick volume >= 1.5 x the average of the 20 candles before it
Each is shown alone and as A or B or V (MAIN).
Data: (1) the 139 demo trades, in-sample, description only; (2) real ticks 26 Aug - 29 Nov 2026 with today's live exit and quick exit (research/ma_tick_test method), DEV / OOS split as there;
(3) 2015-2022 candles, research exit model (research/ma_sideways method).
Read as helping only if MAIN beats "every crossover" in $ per trade in BOTH tick periods AND both history periods. Above 0 = an edge; below 0 = still a loss.
