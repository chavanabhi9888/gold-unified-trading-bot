# LIQ_M5 entry validation (owner's three checks). Written 14 Dec 2026, before any result.

Owner, after the losing BUY of 14 Dec: wait for a 15-minute break, require the next 5m candles to be bullish, and check resistance.
Research only. No bot, config or approval change. Data, costs, stop, 1.5R target, day-end close: unchanged from research/liquidity_breaks.

- A (15m): the first 15m candle of the day that CLOSES beyond yesterday's high (SELL: low), instead of the first 5m close. Entry next candle.
- B (follow-through): after A, the next 5m candle closes green (SELL: red) and beyond the level. Entry after it. If not, no trade that side that day.
  B2 (sensitivity): the next TWO 5m candles.
- C (resistance): no trade when a level lies between the entry and the target. Levels: yesterday's daily pivots R1-R3 / S1-S3 and the
  highs / lows of the 5 previous days. (The owner's typed levels only exist from 8 Dec 2026, so they cannot be tested on history.)
- Runs: live rule, A, A+B, A+B2, C alone, A+B+C (the owner's full idea = the one judged).
- Periods: 2015-19, 2020-22, 16 Jul-11 Dec 2026.
- Judgment: "better" = higher $ per trade than the live rule in all three periods. "Works" = also net > 0 in all three.
  Total $ alone does not count: any filter that trades less loses less on a losing rule. Nothing is changed after seeing results.
