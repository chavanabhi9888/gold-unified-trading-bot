# MA_M1 entry filters: trend, support/resistance, volume (written 4 Dec 2026, before any result)

Owner's request: how to avoid losing MA 1m trades and how to get higher "best" values. Research only: no order, no bot change.
History test on **2015-2022 only**. Today's demo trades are only described, never used to choose a filter.

Every EMA 9/21 cross is judged alone (the bot allows trades side by side). v1.4 exit (research/ma_dynamic_exit/switch.py, S1), today-like cost.
Facts use only candles closed at the signal.

Filters (fixed now, one run):
- TREND15: M15 EMA9/21 points the trade's way.
- TRENDH1: last closed H1 close is on the trade's side of the H1 EMA50.
- ROOM: no confirmed M5/M15 swing level ahead within 3.3 ATR (about $6).
- ATLEVEL: a confirmed swing level behind the entry within 1.1 ATR (about $2).
- VOL: signal candle volume at least its 20-candle average. BIGVOL: at least 1.5 times.
- CALM: at most 1 other cross in the previous 10 candles.
- ACTIVE: ATR(14) at least its 240-candle median.
- DAY: server hour 10-22 (London and New York).
- ALL3: TREND15 and ROOM and VOL.

Report: share of crosses kept, share that never reach +$5, share that reach +$10 within 60 candles (first stop), $ per trade (ATR 1.8), 2015-19 and 2020-22.
A filter is worth adding only if its $ per trade is above 0 in both periods.
