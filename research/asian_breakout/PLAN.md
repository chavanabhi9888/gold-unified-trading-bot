# Asian-range breakout: plan written BEFORE the first run (4 Dec 2026)

Question: does the friend's Asian breakout earn money after costs, and does a different version do better?
Data: GOLD 2015-2022 only (M15 built from M1, server time). 2023-2026 is not loaded. One run. Nothing is changed afterwards.

Common: range = high / low of the M15 candles 00:00-08:00 server (at least 24 candles). Signal = an M15 CLOSE beyond the range; fill at the next candle's open. Stop checked first inside a candle.
Costs: recorded spread + $0.10 slippage on entry and on a stop exit. Also shown: constant $0.26 spread, and no cost. $ = 0.01 lot.

A. Friend's rules (as read from the trade record): breakout candles 08:00-21:00, both directions, first close of the day, after a trade closes only a fresh close (candle before inside). One trade at a time.
   Stop 4 x ATR(14, M15). No target. Closed 07:45 server next day (Friday: end of day).
B. "Asian Trend" (new): only in the daily trend (yesterday's close above / below its 50-day EMA); breakout candles 08:00-18:00; ONE trade a day; skip when the Asian range is above 0.8 x daily ATR(14).
   Stop 2.5 x ATR(14, M15). After a candle closes with the best price at +1R, the stop follows 1.5R behind the best. No target. Closed 22:00 server, never held overnight.

Pass rule for B (fixed now): profit factor at least 1.15 and positive average in BOTH 2015-2019 and 2020-2022 with recorded costs. Otherwise it is not proven.
