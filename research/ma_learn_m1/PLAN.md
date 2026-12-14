# Pattern learning on M1 9/21 crosses (written 29 Nov 2026, before any result)

Owner's request: research freely (candle patterns, moving-average movement) to find the best M1 strategy; each trade should profit "without spread"; learn the stop from the crossover moves; learn when to enter and when not.
No method can make every trade profit; the aim here is a positive average.

## Data and split
**2015-2022 only** (the owner's stop on scalping research for 2023-2026 stands). XM Standard GOLD M1.
**Learn:** 2015-2018. **Choose:** 2019. **Final check, once:** 2020-2022. Earlier studies have looked at 2015-2022.

## Events and what is learned
- Every EMA 9/21 cross on M1, all hours. Direction = cross direction. Entry at the next M1 open.
- About 60 facts known at the cross candle's close, mirrored for SELL: candle shapes of the last 3 candles, wicks, engulfing, pin bars, runs; positions and slopes of EMA 9, 21, 50, 200; recent crosses and the swing since the previous one;
  efficiency ratios; volume; ATR; RSI; place in the 60-candle and day range; M5, M15 and H1 trend from finished candles; hour; spread.
- **Stop and target** are in ATR(14) units. 20 pairs: stop 1, 1.5, 2, 3 x ATR with target 1, 1.5, 2, 3, 4 x ATR. Time limit 60 candles. Stop first when one candle holds both.
- First, for information: how far price moved for and against crosses (what stop distances the winning moves needed), learned years only.
- **Model:** gradient-boosted shallow trees written in numpy (depth 3, 150 trees, rate 0.05, at least 500 events per leaf, 70% of events per tree), one per pair, fitted on 2015-2018 to predict the no-spread result in ATR units.

## Choice on 2019 only
Entry rule = predicted value at or above a cut-off. Cut-offs tried: the top 20%, 10%, 5% and 2% of predictions, the cut-off VALUE taken from the learn years. 20 pairs x 4 = 80 candidates.
The chosen one has the highest average **no-spread** dollars per trade on 2019 (one trade at a time) among candidates with at least 300 trades in 2019.

## Final check on 2020-2022 (once)
Reported without spread (the owner's request) and with real costs (BUY at Ask, SELL at Bid, recorded spread, $0.10 slippage at entry and at stop or time exits).
- **Pattern exists without spread:** at least 300 trades, no-spread average above $0 and the lower bound of its 95% month-resampled range above $0.
- **Tradeable:** additionally, with real costs: average above $0, profit factor at least 1.20, at least 2 of 3 years positive.
Also reported: the same pair on ALL crosses; random picks of crosses of the same number; which facts the model used most; a readable 3-level tree (learn years) with its check results; win rate and result for every pair on all crosses.
No change after the check.
