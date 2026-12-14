# "Don't trade against a fresh break" filter on Level bounce and MA 1m (written 11 Dec 2026, before any result)

Owner request: "yes test the filter on level bounce and MA". Research only; nothing live changes.

## Where the filter comes from
research/liquidity_breaks (2015-22): when a 5-minute candle closes beyond yesterday's high/low,
price went on the same way 76% of the time in the next 60 minutes. So a trade AGAINST such a break is suspicious.

## The filter (fixed now)
- Server day. Yesterday's high / low = previous server day with at least 600 one-minute candles.
- Up break: the first 5-minute candle of the day (opening 01:00-21:55 server) that CLOSES above yesterday's high,
  only if the day's first price was below yesterday's high. Down break: mirror with yesterday's low.
- Block window: from that candle's close until 60 minutes later.
- In an up-break window, SELL signals are skipped. In a down-break window, BUY signals are skipped.
  Signals in the same direction as the break are not touched.
- Signal time: MA = the moment of entry (ticks) / close of the cross candle (2015-22); Level bounce = the 15m candle close that gives the signal.

## MA 1m (same trades and exits as research/ma_any_of_three, like research/ma_range2h)
- Base = A: today's live ADX15 >= 25 rule. Filtered = A + break filter.
- Columns: real ticks DEV, real ticks OOS (26 Aug - 29 Nov 2026), 2015-19, 2020-22 (candle model).
- HELPS only if the filtered total $ is higher than A's in all 4 columns (i.e. the skipped trades lost money in every column).
- MA 1m scalp uses the same crossovers with a smaller stop/target; no separate per-trade file exists, so its answer follows MA 1m.

## Level bounce (SR_M15) (same replay as research/sr_retest_touch4, today's ma_demo/bounce.py rules, no retest entry)
- LIVE vs FILTER. A skipped signal leaves the bot free for the next signal (done inside the replay, not after).
- A) owner's typed levels since 8 Dec (few days). B) proxy: daily pivot levels, about 3 months. Slippage 0.12 and 0.30.
- HELPS only if B total is higher than LIVE at both slippages AND A total is not worse than LIVE by more than $10.

No number is changed after the result.
