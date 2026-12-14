# MA 1m scalp: owner's fast stop ladder (written BEFORE any result)

Owner message 8 Dec 2026: "if price move to 3 then sl quickly move to 2.5, if 3.5 then 3, if price move 2 then sl 1.5, if price move 1.5 then -0.5".
Read as: best gain 1.5 -> stop -0.5; 2.0 -> +1.5; 3.0 -> +2.5; 3.5 -> +3.0 (so from +2.0 the stop is 0.5 behind the best price; between steps the stop stays at the last step; I use stop = best - 0.5 from +2.0, which gives the same numbers at 2 / 3 / 3.5).
Same data, entries, fills, slippage (0.12 and 0.30), limits as research/ma_s1_hold_10d. Live entry rules in every case. Stop 2.50 and target 4.00 unchanged.
Cases:
 A. NOW = current ladder (0/+1/+2, then 1.00 behind) + trend hold (1.50 behind while the 1m trend backs the trade), no wait.
 B. BUILT (not live) = same ladder + trend hold, wait 8 min unless best reaches +3.00.
 C. OWNER LADDER, no wait, no trend hold.
 D. OWNER LADDER + wait 8 min unless best reaches +3.00 (then the ladder at once), no trend hold.
 E. OWNER LADDER + wait 8 min unless +3.00, with the trend hold kept (the looser of the two stops wins).
 F. OWNER LADDER + trend hold, no wait.
Report as before (trades, win %, avg, total, positive days, worst day, max drawdown, 95% range, exits). Verdict rule: a case is BETTER than A only if its total beats A at BOTH slippages and its worst day and max drawdown are not worse than A by more than $10. Nothing changes after the result.
