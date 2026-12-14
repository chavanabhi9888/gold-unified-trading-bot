# MA 1m: trades that came close to the initial stop, did not hit it, and later made money (written 7 Dec 2026, before the result)

READ-ONLY, observational. No bot, config, approval, hash or live file is touched; no approval code; no new stop setting is tested or recommended.
Data: the 72 closed MA_M1 trades of the real ledger (30 Nov - 7 Dec 2026, open trade excluded) and the real MT5 bid/ask ticks of the same days.

## Definitions (fixed now)
- Executable price: BUY trades are closed/stopped on the **bid**, SELL trades on the **ask**. Result f(t) = BUY: bid - fill; SELL: fill - ask (so the spread is inside it).
- Initial SL = the ledger's `sl_initial`. Stop trigger = the first tick whose executable price is at or through it (BUY bid <= SL, SELL ask >= SL).
- Distance from SL at a tick = f(t) + (distance fill-to-SL). Closest approach = the tick with the smallest distance between the entry and the real close of the trade. For trades closed by the initial stop the real close is the trigger tick; the ledger close time is when the bot noticed.
- Groups: **A** actually hit the initial SL (trigger tick exists and the ledger says initial stop); **B** near-stop: not hit, closest distance <= 1.50; **C** never closer than 1.50. Thresholds 0.10 / 0.25 / 0.50 / 1.00 / 1.50 are shown cumulative (a trade appears in every threshold it satisfies) and also as unique distance bands (a trade counted once, in its tightest band).
- Reversal start (no future information): the first tick after the closest approach at which the executable price is **0.50 above that low** (a confirmed bounce; a trader could know it at that tick). Recovery to break-even = first later tick with f >= 0. Levels +1, +2, +3, +5: first later tick with f >= level. Eventually profitable = ledger net P&L > 0.
- Times are measured from the closest approach (and from the entry); median, average, minimum, maximum; only trades that reached the level are counted in a time statistic, with the count shown.
- Chart check: a bid-only chart line is not the SELL trigger (the ask is). The report counts how the grouping would change on a bid-only chart.

## Limits to state in the report
72 trades, one week; ticks, no order-book; the closest approach is known only afterwards (observation, not a rule); no stop-setting is evaluated.
