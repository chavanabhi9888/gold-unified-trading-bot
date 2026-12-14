# h4b: skip near a level UNLESS the breakout candle is strong (owner's request, 11 Dec 2026)

Written BEFORE the first run. Nothing is tuned afterwards. Research only.

## Idea
In a quiet market price respects the levels, so a breakout straight into a level should be skipped.
A strong breakout candle tends to go through the level, so it is still taken.

## Rules (everything else exactly as PLAN.md version A: long hours, 2 x ATR stop, 3R target, 0.35R trail after +1R, costs)
- **Near a level:** a level lies between the fill and 1.5 x the stop distance in the trade's direction.
  (The same distance as the check made with the owner's own levels on 11 Dec.)
- **Strong candle:** the breakout candle's body (close - open, in the trade's direction) is at least 1.5 x ATR(14).
- **E. Skip near level unless strong:** skip only when near a level AND the candle is not strong.
- **F. Reference: skip near level always** (no exception), to show what the exception adds.

## Levels
Stand-ins, as before: the previous server day's high and low and the daily pivots P, R1, S1, R2, S2.
The owner's own levels cover only ~10 days. They are shown separately for the few trades since 8 Dec, for information only.

## Data
1. Recent: the same ~5 months of M5 GOLD from the Standard terminal (work/h4b_rt_m5.parquet), 16 Jul - 11 Dec 2026.
2. Long: 2015-2022 M5 made from the M1 history (research/ma_learn_m1), the same rules and costs (spread fixed 0.26).

## Pass rule (fixed now)
E is BETTER than A only if ALL hold:
1. In the recent 5 months: higher net $ than A, higher in BOTH halves, higher profit factor, at least 30 trades.
2. In 2015-2022: higher net $ than A, and higher net $ than A in at least 5 of the 8 years.
Otherwise NOT BETTER.
