# MA_M1: trade only with recent momentum in a trending market (written 10 Dec 2026, before any result)

Owner: the big winners (+8 or more) mostly had price already moving their way and a trending market.
Research only: no order, no bot change. Same method as research/ma_sideways and research/ma_strong_candle (2015-2022, every cross judged alone, today-like cost, older exit model).

Rule (fixed now): a cross is TAKEN when BOTH
- M: side * (close of the signal candle - close 15 candles earlier) > 0, and
- T: ADX(14) of the last closed 15-minute candle (built from M1, known at the signal) >= 20.
M alone and T alone are shown for context only.

Worth adding only if M+T has $ per trade above 0 in both 2015-19 and 2020-22.
Also shown: the 139 real demo trades (30 Nov - 10 Dec): in-sample, description only.
