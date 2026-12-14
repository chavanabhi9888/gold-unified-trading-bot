# H1 momentum breakout, BUY and SELL (plan written on 27 Nov 2026, BEFORE any result of this test)

**Why now.** The owner showed the gold rises of 25 and 27 Nov, which no strategy bought. That chart prompted the idea. The test data ends on 20 Nov 2026, so those days are not part of it and do not enter the decision.

Research only: no order, no change to any bot, configuration or frozen file.

## Rule (one primary rule; nothing is tuned after seeing results)
On a closed H1 candle. ATR = Wilder ATR(14) of the candle BEFORE the signal candle.
- **BUY**, all of:
  1. close above the highest high of the previous 24 H1 candles;
  2. body (close - open) at least 1.0 x ATR;
  3. tick volume more than 1.5 x the average of the previous 20 candles (signal candle not included);
  4. first one only: the previous candle did not close above the high of ITS previous 24 candles.
- **SELL**: the mirror (lowest low, open - close).
- No daily trend filter (the point is to catch turns).
- Entry at the open of the next H1 candle. Stop 1.5 x ATR from the fill. Target 3 x the stop. Time limit 48 H1 candles, then exit at the close.
- One open trade at a time (either direction).

## Method
- Data: research H1 and M5 files, 2014 to 20 Nov 2026. Exits are followed on M5 candles; if stop and target are in the same M5 candle, the stop counts first; a gap through the stop is filled at the candle open.
- Costs: primary = recorded spread of the entry M5 candle (frozen cost model). Stress A = fixed $0.55 spread. Stress B = recorded spread plus $0.20 slippage. No commission or swap.
- R = result divided by the stop distance.
- Uncertainty: bootstrap that resamples whole calendar months, 10,000 times.
- **Random comparison:** the same number of trades per side and per year at random H1 candles, same stop, target, time limit and costs, 5,000 times. This shows whether the signal does better than just buying or selling in that year. (The random trades have no one-at-a-time limit.)

## Pass rule (BUY and SELL together). ALL must be true:
1. At least 200 trades.
2. Average R above zero, and the lower 95% bound above zero.
3. Average R above zero in each period: 2014-2017, 2018-2022, 2023-2026.
4. Average R above zero under stress A and under stress B.
5. Average R above the 95th percentile of the random comparison.

- All pass: "PASSES - candidate for record-only forward testing". Not for demo orders yet.
- Otherwise: "NOT SUPPORTED".
- BUY and SELL are also reported separately, for information. One good side alone is NOT a pass (picking it afterwards would be choosing by result).

## Sensitivity (information only; none of these can replace the primary rule)
One change at a time: lookback 12 / 48; body 0.75 / 1.5 x ATR; volume 1.2 / 2.0 x; target 2R.

## Limits known in advance
- Parameters are common round values, not optimised. Still, the 2014-2026 data has been used for other research on this project.
- Swap, commission and moves inside an M5 candle are not modelled. News blackout and daily loss limits are not simulated.
- A pass would not show that the rule will make money in future.
