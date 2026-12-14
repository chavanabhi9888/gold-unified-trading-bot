# MA_M1: enter only after the crossover is confirmed (written 10 Dec 2026, before any result)

Owner: "revoke the entry if the trade is not confirmed" (instead of a daily loss limit).
Research only. 2015-2022, every EMA 9/21 cross, research exit model (switch.trade S1, today-like cost), as research/ma_sideways.
Signal candle i. A rule looks at the next candle(s); if confirmed, the trade is entered at the open of the candle after the confirming one (exit model unchanged); if not, no trade.
- C1 (MAIN): candle i+1 closes in the trade direction (BUY: green, SELL: red).
- C2: candle i+1 closes beyond the signal candle's high (BUY) / low (SELL).
- C3: candles i+1 and i+2 both close in the trade direction (entry after i+2).
Worth adding only if C1 is better than "no confirmation" in $ per trade in BOTH 2015-19 and 2020-22 (above 0 in both = a real edge).

## Addendum (10 Dec 2026, after the history run and the demo tick replay, before this run)
Demo tick replay with today's quick exit: C2 +42.8 vs +7.8 (both halves better), against the history verdict. The history model has no quick exit.
Second history run, same entries, with an approximate quick exit added to the model: after the 2nd candle from entry (about 90-120 s), if the best price never reached 0.55 x ATR (about $1 at ATR 1.8), close at that candle's close.
Same pass rule (C1 MAIN). C2 is reported because of the demo result, but deciding on C2 now would be choosing after seeing data.
