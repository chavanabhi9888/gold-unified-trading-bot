# Volume above the last 10 candles (second test; written on 27 Nov 2026 BEFORE its results)

**Why.** After the first test (`PLAN.md`, NOT SUPPORTED) the owner asked: use buying volume greater than the average of the last 10 candles.

**Volume.** XM gives tick volume only (number of price changes). There is no buyer / seller split. "Buying volume" = the tick volume of a GREEN candle (close above open). "Above average" = more than 1.0 x the average of the previous 10 candles, signal candle not included.

## Two BUY rules (H1; SELL mirrors are shown for information)
- **V1 breakout:** the first test's rule with its volume condition replaced: close above the previous 24-candle high (first one only), body at least 1.0 x ATR, volume above the 10-candle average.
- **V2 simple (the idea as said):** green candle with volume above the 10-candle average. Nothing else.

Entry, stop (1.5 ATR), target (3R), 48-candle limit, one trade at a time (per rule and side), data, costs and random comparison as in `PLAN.md`. BUY and SELL are simulated separately.

## Does volume itself add anything? (information)
- V1 without any volume condition.
- V2 reversed: green candle with volume NOT above the 10-candle average.

## Pass rule, for each BUY rule. ALL must be true
BUY only is judged because the owner asks for BUY; this choice was made after BUY looked better in the first test, and two more rules are tried on the same data, so the bar is stricter (97.5% instead of 95%).
1. At least 200 trades.
2. Average R above zero, lower bound of the 97.5% month-bootstrap range above zero.
3. Above zero in 2014-2017, 2018-2022 and 2023-2026.
4. Above zero under both cost stresses.
5. Above the 97.5th percentile of random BUY entries matched by year.

A pass means only "candidate for record-only forward testing". Information only (cannot replace the rules): V1 and V2 with 1.2 x and 1.5 x instead of 1.0 x.
