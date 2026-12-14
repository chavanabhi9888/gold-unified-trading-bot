# Owner's final MA 9/21 strategy on M1, with sideways filter and trailing stop (written 29 Nov 2026, before any result)

Owner's rules: M1; enter on the 9/21 moving-average cross (9 above = BUY, else SELL); no trade in a sideways market like the third screenshot; trail the stop after entry; 1:2 profit. The lines should move as in the screenshots (both sloping the same way with a gap; not flat and tangled).

## Data
**2015-2022 only** (the owner's stop on changed scalping rules for 2023-2026 stands). XM Standard GOLD M1 candles with recorded spread. These years were used by earlier studies, including the plain 9/21 M1 cross (which lost).

## The screenshots turned into numbers (my definitions; fixed now, not tuned)
A cross has no gap yet, so the trade waits. After a cross, the FIRST of the next 10 candles (the cross candle included) where ALL hold, with the 9 still on the cross side (BUY shown):
1. **Both lines rise:** the 9 and the 21 are each higher than 5 candles earlier, and the 21 rose by at least 0.25 x ATR(14).
2. **Clear gap:** 9 minus 21 is at least 0.25 x ATR(14).
3. **Not tangled:** at most 1 other cross in the 30 candles before this cross.
4. **Price moves, not chops:** over the last 20 candles, |net change| / sum of |candle-to-candle changes| is at least 0.30.
No such candle: no trade. One entry per cross.

## Trade
- Entry at the next M1 open. BUY at Ask, SELL at Bid.
- First stop: BUY $0.01 below the lowest low of the last 10 candles (SELL: above the highest high, tested on the Ask with that candle's spread). R = distance from fill to stop plus stop slippage. Skipped if the stop is already reached.
- **Target: 2R** from the fill (limit order).
- **Trail (MAIN):** like MT5's trailing stop: after each completed candle the stop may move to (best price reached since entry, on the exit side) minus the first stop distance; it only tightens.
- Comparison versions: **trail along the 21 line** (stop to the 21 average of the completed candle, only tighter); **no trail** (plain 1:2).
- No other exit. One trade at a time. 0.01 lot. All hours (no session was given). No news filter.

## Versions
Average type SMA (MT5 default, MAIN) and EMA; with the sideways filter (MAIN) and without it (enter at the cross), each with the three exits: 12 versions. Only MAIN decides the verdict.

## Costs
Main: recorded spread + $0.10 slippage at entry and stop; none at the target. Cheaper: fixed $0.26, no slippage. No costs: information. Commission and swap: none.

## Pass rule (MAIN, main costs)
At least 300 trades; net above $0; profit factor at least 1.20; at least 6 of 8 years positive; net above $0 without the 10 best trades. Otherwise FAIL.
