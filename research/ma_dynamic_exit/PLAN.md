# Dynamic stop / target for MA 9/21 M1 (written 4 Dec 2026, before any result)

Owner's request. Research only: no order, no bot change. **2015-2022 only** (2023-2026 scalping stop stands). One run, nothing tuned.

Entry: next M1 open after an EMA 9/21 cross, one trade at a time. Stop checked before target inside a candle; stops move only after a candle closes; never loosened.
All distances are in ATR(14) units at entry, converted from today's dollar rules with ATR about $1.8 ($6 = 3.3, $5 = 2.8, $4 = 2.2, $1 = 0.55).

- A Current-like: stop 2.2, target 3.3, at +1.9 stop to +0.55 then 1.4 behind best. 60 candles.
- B Lock only: stop 3.3, at +2.8 stop to +0.55, no target. 60 candles.
- C Owner's trend+volume: B, then on each closed candle after +2.8: close if EMA9/21 or close-vs-EMA21 is against; volume >= 20-average: stop 0.25 behind EMA21; else 1.65 behind best. 60 candles.
- D Dynamic: stop beyond the 15-candle swing + 0.25, held between 2 and 4 (= R). At +1R stop to +0.2R. From +1.5R trail behind best by 3 ATR (current) when efficiency(20) >= 0.3 and volume >= average, else 2 ATR. Close on opposite cross. 240 candles.
- E D + entry filter: only with the EMA200 side, and at most 1 other cross in the previous 30 candles.

Costs: none / today-like (spread = 0.15 ATR) / recorded spread + $0.10 slippage on entry and stop.
Periods: 2015-2019 and 2020-2022. **Pass:** with today-like cost, average above 0 in both periods and at least 6 of 8 years positive.

## Addendum: mixes of B and C (written 4 Dec 2026, before their results)

Same data, entry, costs (today-like and none), one run.
- M1: B until best is +5.6 ATR (about $10), then the C rules.
- M2: B until best is +5.6 ATR, then the stop keeps half of the best, no target.
- L (learned): at the candle where +2.8 is first reached, a linear (ridge) model picks B or C from: efficiency(20), volume / average, ATR / its 240 median, distance from EMA200, EMA9-EMA21 gap, candles held, server hour, best so far. Fitted on 2015-2018 only, judged on 2019-2022.
- Reference only: perfect hindsight (the better of B and C per trade), which cannot be traded.
Pass as before.

## Addendum 2: stop on an EMA line (owner's idea, written 4 Dec 2026 before its results)

Stop 3.3; at +2.8 stop to +0.55; then on each closed candle the stop goes to the line + 1.7 ATR on the losing side ($3 at ATR 1.8): SELL above EMA21, BUY below EMA9. Never loosened, no target, no trend exit.
Also shown: both sides on EMA21. Each with a 60-candle limit and with 480. Today-like cost and none. One run. Pass as before.

## Addendum 3: switching between the two exits (written 4 Dec 2026 before its results)

Both exits start the same: stop 3.3, at +2.8 stop to +0.55. TV = trend and volume (version C). LINE = EMA line (addendum 2). Stop never loosened, 60 candles, today-like cost and none.
- S1 market state, per closed candle: LINE when efficiency(20) in the trade direction >= 0.35 and ATR(14) >= its 240-candle median; otherwise TV.
- S2 recent results, at entry: the exit with the higher total over the last 20 finished crosses (each followed both ways).
Choose between S1 and S2 on 2015-2019; report 2020-2022. Pass as before.

## Addendum 4: stop beyond recent candle lows (owner idea, 4 Dec 2026), written before running
Same entries, $6-equivalent stop, +5 arm and +1 floor as switch.py. 2015-2022 only, today's cost.
- S1: current v1.4 switching (reference).
- K5: S1, but the stop is never tighter than the lowest low of the last 5 closed M1 candles minus 0.17 ATR (SELL: highest high plus).
- P5: stop only follows that 5-candle level (no EMA line, no trend exit).
- M5: S1, never tighter than the low of the last closed M5 candle minus 0.17 ATR.
The +1 floor always applies and a stop is never loosened. Worth adopting only if better than S1 in both 2015-19 and 2020-22.

## Addendum 5: can the $60 target be reached? (owner question, 4 Dec 2026), written before running
Same entries and $6-equivalent stop, target $60-equivalent, today's cost, 2015-2022, held up to 1380 candles (about a day).
- NONE: stop never moves. BE: +5 moves the stop to +1, nothing more.
- L1 / L5 / L15: after +5 the stop is +1, then below the low of the last 5 closed M1 / M5 / M15 candles (SELL above highs).
Also NONE with targets $12, $18, $30 for comparison. Report share reaching the target and $ per trade, both periods.

## Addendum 6: moving target (owner, 4 Dec 2026), written before running
v1.4 entries, stop and switching (S1), 60 candles, today's cost, 2015-2022. First target $7, $9 or $12 (equivalent). At each closed candle, if the best price is within $2
of the target and the move is strong (EMA-line mode, or EMA 9/21 and close still in the trade direction with volume >= its 20-candle average), the target moves to
$3 beyond the best price; otherwise it stays and books the profit. Neither level ever moves back. Compare with S1 (no real target).

## Addendum 7: close early when the trade goes the wrong way (owner, 4 Dec 2026), written before running
v1.4 (S1) entries and exits, today's cost, 60 candles, 2015-2022. Extra rule, only before +5 has been reached, judged at a candle close:
- LOSS2 / LOSS3 / LOSS4: close if the candle closes $2 / $3 / $4 or more against the entry.
- T3 / T5 / T10: close if after 3 / 5 / 10 candles the trade is not in profit.
- EMA21: close if the candle closes beyond EMA21 against the trade. CROSS: close if EMA 9/21 cross back.
Report $ per trade, total, and per period against NONE (current).
