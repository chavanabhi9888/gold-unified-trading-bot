# Trailing stop for the H1 breakout BUY (V1) - written on 27 Nov 2026 BEFORE its results

**Why.** The owner checked winning and losing examples and asks whether a trailing stop would help. Research only. The forward record (`FORWARD_RULES.md`) stays unchanged.

## Versions (entry, first stop, 3R target and 48-candle limit are the same in all). R = first stop distance.
- **Keep:** the stop never moves.
- **A breakeven:** once price reaches +1R, stop to entry.
- **B steps:** at +1R stop to entry; at +2R stop to +1R.
- **C late step:** nothing until +2R, then stop to +1R.
- **D trail after +1R:** once price reaches +1R, the stop follows 1R below the highest price.
- **E trail 1.2R from the start** (the distance S4 uses): the stop follows 1.2R below the highest price.

A stop only moves up. It is calculated from a finished M5 candle and applies from the NEXT M5 candle (stop first; a gap is filled at the open). "Price" is the chart (bid) price; +1R is counted from the fill.

## Method
- Data, costs and stresses as in `PLAN.md`, 2014 to 20 Nov 2026.
- **Main comparison: the SAME entries as Keep (paired).** Also reported: each version run on its own with one trade at a time (an earlier exit can allow a new trade).
- Check: Keep must reproduce the earlier V1 result exactly.
- Path facts (information): how far losing trades went before the stop; how many target winners first came back to the new stop.

## Pass rule: a version is "BETTER than Keep" only if ALL are true
1. Average difference per trade (same entries) above zero, with the lower bound above zero in a 99% month-bootstrap range (99% because five versions are tried).
2. The difference is above zero in 2014-2017, 2018-2022 and 2023-2026.
3. The difference is above zero under both cost stresses.

If a version is not better but has a smaller largest fall, it is reported as a **trade-off** (less pain, and how much profit it gives up), not as an improvement.

## Limits
Third test on the same history. Moves inside an M5 candle are not seen; trailing results depend on them more than the fixed stop does. Even a passing version needs new record-only trades.
