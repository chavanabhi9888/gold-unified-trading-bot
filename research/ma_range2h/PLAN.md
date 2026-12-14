# MA 1m / MA 1m scalp: 2-hour range check on top of ADX (owner's request, 11 Dec 2026)

Written BEFORE any result. Research only. Nothing is tuned afterwards.

## Why
On 11 Dec price moved sideways for ~3 hours (3641-3659) while the 15-minute ADX stayed above 25,
because it still remembered the fall of 10 Dec. The ADX rule let crossovers through.

## Rule tested
2-hour range = highest high minus lowest low of the 120 one-minute candles up to and including the signal candle.
The crossover is skipped as sideways when this range is SMALLER than a share of the price:
- R30: 0.30 % of the price (about $11 at 3650)
- R40: 0.40 % of the price (about $15 at 3650)
A share of price is used, not dollars, because gold was $1,100-2,000 in 2015-2022 and $3,600+ now.

## Versions (per trade $, same trades as research/ma_any_of_three)
- ALL: every crossover
- A: ADX15 >= 25 (today's live rule)
- A+R30: ADX15 >= 25 AND range >= 0.30 %
- A+R40: ADX15 >= 25 AND range >= 0.40 %

## Data (the saved per-trade results of research/ma_any_of_three, the same exits)
1. Real ticks 26 Aug - 29 Nov 2026 with today's live exit and quick exit: DEV and OOS (reports/ma_any_of_three/ticks.csv).
2. 2015-2022 candles, research exit model: 2015-19 and 2020-22 (reports/ma_any_of_three/history.csv).
The 2-hour range is computed from the same M1 candles those runs used.
These are MA 1m trades. MA 1m scalp takes the same crossovers with a smaller stop and target.

## Pass rule (fixed now)
A+R30 or A+R40 HELPS only if its $ per trade is higher than A's in ALL FOUR columns (ticks DEV, ticks OOS, 2015-19, 2020-22),
AND its total $ is not lower than A's in at least 3 of the 4 columns (so it is not just fewer trades).
If both pass, the one with the higher average $ per trade over the four columns wins.
Otherwise NOT BETTER.
