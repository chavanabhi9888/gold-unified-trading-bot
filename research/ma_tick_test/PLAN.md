# MA_M1 on real ticks, 26 Aug - 29 Nov 2026: quick exit and confirmed entry (written 10 Dec 2026, before any result)

Why: on the 139 demo trades the quick exit and the "next candle closes beyond the signal candle" entry (C2) looked good, but the 2015-2022 candle model disagreed (it cannot see 90 seconds).
Research only. No bot, config, approval or order is touched.

Data: MT5 M1 candles and real bid/ask ticks of GOLD.i# (Standard demo), server clock. Every EMA 9/21 cross on a closed M1 candle, judged alone (the live bot also limits one side at a time and 40 a day: not modelled).
Entry: the first tick 5 s after the deciding candle closes (BUY at the ask, SELL at the bid). Stop 6.00 from the fill.
Exit = the live MA_M1 exit of 10 Dec 2026 on ticks: ladder (+3/+5/+7/+10 -> +0.3/+1.5/+3.5/+6, 60% of the best beyond +10), +5 lock to +1 then the per-candle exit sr.m1_exit_step,
60-minute limit, and (where on) the quick exit: 90 s after the fill, best never +1.00 -> close at that tick.
DEV = 26 Aug - 10 Oct, OOS = 11 Oct - 29 Nov (as research/ma_early_exit_validation).

Questions, decided now:
Q1 keep the quick exit? Yes only if "at once + quick exit" beats "at once, no quick exit" in $ per trade in BOTH DEV and OOS.
Q2 add C2 (candle after the signal candle closes beyond its high (BUY) / low (SELL); entry after that candle)? Yes only if C2 beats "at once" in $ per trade in BOTH DEV and OOS, both with the quick exit.
C1 (that candle just closes the trade's way) shown for context.
Any rule is still a loss if its $ per trade is below 0: that is reported as it is.
