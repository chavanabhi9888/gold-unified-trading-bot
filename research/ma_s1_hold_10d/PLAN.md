# MA 1m scalp (MA_S1): wait before moving the stop (written BEFORE any result)

Owner request 8 Dec 2026: "SL moved quickly, wait 7-8 min; if price movement is too slow then we can move SL" (trades whose best price was only +1 to +3 and then stopped at about 0).
READ-ONLY replay on the same 10 days of real ticks and the same crosses as research/ma_entry_check_10d, with the live entry rules (NEW = current + trend check + pattern check), same fill / slippage (0.12 and 0.30) / one side at a time / 40 a day.
Cases, only the stop-moving rule changes (stop 2.50 and target 4.00 unchanged):
- NOW: fast lock (best +1/+2/+3 -> stop 0/+1/+2, then 1.00 behind) with the trend hold (1.50 behind best while the 1m trend backs the trade), from the first tick.
- HOLD 4, HOLD 8: no stop move for the first 4 / 8 minutes after the fill (stop stays at -2.50, target stays); afterwards the NOW rule, from the best price so far.
- HOLD 8 unless target: same as HOLD 8, but if the best price reaches +3.00 the lock starts at once (so a trade that moves fast is still protected).
Report: trades, win %, avg $, total $, positive days, worst day, max drawdown, day-block 95% range, how trades ended, the 18 real trades of 8 Dec as a check of the replay.
Verdict rule: a HOLD case is BETTER only if its total beats NOW at BOTH slippages AND its worst day / max drawdown is not worse by more than $10. No number is changed after the result.
