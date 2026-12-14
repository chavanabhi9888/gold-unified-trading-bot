# h4b: room check and break-and-retest

Period: 16 Jul 2026 to 11 Dec 2026 (server time), 258 breakouts. M5 GOLD, Standard feed. 0.01 lot, so $1 per $1 move. Rules and pass rule: research/h4b_room_retest/PLAN.md (written before this run).
Halves split at 28 Sep 2026. Levels are STAND-INS (previous day high/low and daily pivots), not the owner's levels.

| Version | Trades | Skipped | Win % | Net $ | 1st half $ | 2nd half $ | Profit factor | Worst drop $ | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| A. Today (live rules) | 258 | 0 | 52 | +148 | +243 | -95 | 1.12 | 283 | base |
| B. Room check | 178 | 80 | 52 | +128 | +222 | -94 | 1.14 | 207 | NOT BETTER |
| C. Retest | 161 | 0 | 50 | +159 | +220 | -61 | 1.20 | 191 | NOT BETTER |
| D. Room check + retest | 121 | 40 | 52 | +198 | +216 | -18 | 1.34 | 158 | NOT BETTER |

Breakouts with no valid retest inside 2 hours (C): 97.
A. Today (live rules): exits stop 250, time 7, target 1.
B. Room check: exits stop 172, time 6.
C. Retest: exits stop 158, time 3.
D. Room check + retest: exits stop 119, time 2.

## Checks after the run (no rule changed)
- The replay of version A matches the live bot on 10 Dec 2026: SELL 10:05 server -10.5 (live -10.39), BUY 13:30 server -10.4 (live -10.49).
- The replay has no news filter. The 10 Dec 16:40 server SELL (+24 in the replay) was refused live by the news blackout. This affects all versions alike.
- On 10 Dec both losing trades also lose in B, C and D: the stand-in levels did not sit where the owner's 3753 and 3800 were, and the retest came and then failed.
