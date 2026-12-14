# The owner's rule on GB4 - written on 27 Nov 2026 BEFORE running it

**Owner's words:** "if target reach 1:1 then sl at this position and next target is 1:3 or 1:4 depends on market condition and market trend and other rules".
Entry rule, first stop (1.5 ATR), 48-candle limit and one trade at a time stay as in GB4. Gold 2014 to 20 Nov 2026 (already used many times: in-sample).

## Market condition (one definition, not tuned)
**Strong** = at the signal candle's close, using finished candles only: the last daily close is above the daily 200 EMA, AND the last H4 close is above the H4 20 EMA, AND the H4 20 EMA is above the H4 50 EMA.
Strong: target 4R. Otherwise: target 3R.

## "SL at this position" - three readings
- **U1 at touch:** after the price reaches +1R, the stop moves to +1R from the next M5 candle. If that candle opens below it, exit at that open. (Literal reading. A broker does not accept a stop at the current price, so live this is close to taking profit at +1R unless the price keeps rising.)
- **U2 entry:** after the price reaches +1R, the stop moves to the entry price.
- **U3 after H1 close:** only after an H1 candle CLOSES above +1R, the stop moves to +1R.

## Compared
Stop modes (never moved, U1, U2, U3) x targets (3R, 4R, by market). Baseline = GB4: never moved, 4R. The three owner versions are U1, U2, U3 with the target by market.
Costs: recorded spread; $0.55 spread; recorded spread + $0.20.

## An owner version is "BETTER than GB4" only if ALL are true
1. Standalone total R higher than GB4.
2. Also higher under both cost stresses.
3. Largest fall not larger.
4. Total R higher in at least 2 of 3 periods (2014-17, 2018-22, 2023-26).
5. Same entries (GB4's trades): average difference above zero, lower bound of the month-bootstrap range above zero (98.3%, for three versions).

## Recording
Whatever the result, the forward record (no orders) gets two new lines beside the existing 1:3 record: plain GB4, and U1 with the target by market (the literal reading). Reviews as in `FORWARD_RULES.md`.
