# Three filters for the H1 breakout BUY (V1) - written on 27 Nov 2026 BEFORE the results of ideas 1 and 2

**Why.** The owner asked to test the three ideas proposed after looking at 5 winning and 5 losing examples. Ideas 1 and 2 came from looking at those 10 trades. Research only; the forward record stays unchanged.

1. **Daily trend:** take a signal only if the last COMPLETED daily candle (a date before the signal candle's server date) closed above its 200 EMA.
2. **Stronger breakout:** take a signal only if the H1 close is at least 0.5 x ATR above the previous 24-candle high (same ATR as the rule). The "first breakout only" condition is unchanged.
3. **Breakeven:** after +1R, stop to entry, from the next M5 candle. This is version "A breakeven" of `PLAN_trailing.md`; its result was ALREADY KNOWN when this plan was written and is repeated here.

Each is tested alone (no combinations). Data, trade rules and costs as in `PLAN.md`.

## What is reported (ideas 1 and 2)
- Of the 988 trades: how many are removed, how many removed are losers and 3R winners, and the R of kept and removed trades.
- The filtered rule run on its own (one trade at a time, so a few new trades can appear).
- By period and under both cost stresses.

## Pass rule for ideas 1 and 2: "SUPPORTED" only if ALL are true
1. At least 200 trades in the filtered run.
2. Average R of KEPT minus average R of REMOVED trades is above zero, with the lower bound above zero in a 98.3% month-bootstrap range (98.3% because three ideas are tried).
3. That difference is above zero in 2014-2017, 2018-2022 and 2023-2026.
4. That difference is above zero under both cost stresses.
5. The filtered run has more total R per R of largest fall than the unfiltered rule.

Idea 3 is judged by the rule in `PLAN_trailing.md`.

Even a supported filter would only start a NEW record-only test beside the current one: this is the fourth round of tests on the same history.
