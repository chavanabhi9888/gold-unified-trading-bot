# MA_M1: pause after losses in a row (written 10 Dec 2026, before any result)

Seen on the 139 demo trades (30 Nov - 10 Dec): losses come in streaks (7, 7, 7 and 11 in a row); the trade after two losses in a row won 16 of 54 (-46.5).
Research only: no order, no bot change. 2015-2022, every EMA 9/21 cross, older exit model, today-like cost (as research/ma_sideways).
Trades may overlap (MA_M1 allows several at once); a loss counts when its trade CLOSES (the bot only knows a result then).

Rule P (MAIN, fixed now): after 2 losses in a row (taken trades, in closing order), no new entry for 60 minutes; then the count starts again from 0. A win resets the count.
Context only: 2 losses / 30 min, 3 losses / 60 min, 3 losses / 120 min.

Worth adding only if P is better than no rule in $ per trade AND in total $, in BOTH 2015-19 and 2020-22.
The demo trades are shown in-sample, description only (P applied to the real results in time order).
