# Strategy "GB4" (gold breakout, 1:4) and its test on unused markets - written on 27 Nov 2026 BEFORE any result on those markets

**Why.** The owner asked for one strategy built from all the research. Everything about it was chosen on GOLD 2014-2026, so that history cannot test it again.

## The strategy (frozen with this document)
BUY only, closed H1 candle:
1. close above the highest high of the previous 24 H1 candles, first time only;
2. green body at least 1.0 x ATR(14) of the candle before;
3. tick volume above the average of the previous 10 candles.
Entry: next H1 open. Stop 1.5 x ATR. Target 4R. No breakeven, no trailing, no extra filter. After 48 H1 candles exit at the close. One trade at a time.

Why each choice (all from gold research, so all in-sample): 1-3 passed on gold (`PLAN_volume10.md`; volume adds little but is kept because it is the rule already being recorded). BUY only: the SELL side lost. No early stop move: tested, earned less. No filters: none supported, and winners look like losers. 4R: earned more than 3R; 5R earned more again but is not chosen (do not take the highest past number).

## Test on unused markets
Markets (fixed): SILVER, US500Cash, US100Cash, OILCash, BTCUSD, EURUSD, GBPUSD, USDJPY. XM Standard terminal, H1 and M5, 2014 onwards. A market-year is used only if it has at least 8 M5 candles per H1 candle (real M5 data); decided before any result.
No parameter is changed per market. Exits on M5, stop first, cost = recorded spread. No swap, commission or slippage.
Comparison in each market: random BUY entries, same number per year, same stop / target / limit (5,000 draws).

## Pass rule: "CONFIRMED OUTSIDE GOLD" only if ALL are true
1. All markets together: average R above zero, lower bound of the 95% month-bootstrap range above zero (months resampled across all markets together).
2. All markets together: the signal's average is above the 95th percentile of the matching random average.
3. At least 6 of the 8 markets: signal average above that market's random average.
4. SILVER (closest to gold): average R above zero.
Otherwise: if only 2 and 3 pass, "SIGNAL BEATS RANDOM BUT DOES NOT PAY AFTER COSTS OUTSIDE GOLD"; in every other case "NOT CONFIRMED OUTSIDE GOLD".
The same signals with a 3R target are shown for information (does the 4R choice also hold elsewhere?).

## Limits
Other markets behave differently from gold: a failure here does not prove the gold result false, and a pass does not prove future profit. Silver follows gold and the two US indexes follow each other, so the 8 markets are not 8 separate proofs.
