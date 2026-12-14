# MA_M1: skip crossovers in a sideways market (written 5 Dec 2026, before any result)

Owner: several entries in a short time, both directions, mean the market is sideways; avoid them.
Research only: no order, no bot change. History test on **2015-2022 only**. Recent demo trades are only described, never used to choose.

Same method as research/ma_entry_filters: every EMA 9/21 cross judged alone, v1.4 exit, today-like cost. Facts use only candles closed at the signal.

A cross is TAKEN when (fixed now, one run):
- GAP15: the previous cross was at least 15 candles earlier.
- QUIET20: no other cross in the previous 20 candles.
- TRENDY: efficiency of the last 20 candles (net move / summed moves) at least 0.30.
- WIDE: high-low range of the last 30 candles at least 5 x ATR(14).
- SLOPE: EMA21 moved at least 0.5 ATR in the trade's direction over the last 10 candles.
- BREAKOUT: the signal close is beyond the highest high (BUY) / lowest low (SELL) of the 20 candles before it.

Worth adding only if $ per trade is above 0 in both 2015-19 and 2020-22.
