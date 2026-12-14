# MA 1m / MA 1m scalp: new entry check vs current rules, last 10 days (written BEFORE any result)

Owner request 8 Dec 2026: "backtest this rule on last 10 days data and compare with current rule". One-off exception to the scalping-research stop of 28 Nov (named test only). READ-ONLY: reads MT5 candles and ticks of the demo terminal and the rule files; writes only reports/ma_entry_check_10d/. Nothing is changed, deployed or approved.

## What is compared (per bot: MA_M1 and MA_S1)
1. CURRENT = rules live today: EMA 9/21 cross on a closed M1 candle; fill at the first tick 10 s after the candle closes (BUY at ask, SELL at bid); one side at a time per strategy; at most 40 trades a day; quiet-market block (a cross is skipped when another trade of the same strategy is open AND volume < 0.5 x average AND 20-candle efficiency < 0.25); MA_M1 also has the 4.00 support / resistance block (sr.near_level, levels = M5 + M15 turning points).
   MA_M1 exit: stop 6.00 from the fill; profit ladder (best +3/+5/+7/+10 -> stop +0.3/+1.5/+3.5/+6.0, beyond +10 keep 60%); once +5.00 the stop is at least +1.00 and every later closed M1 candle picks the EMA line / trend-and-volume exit (sr.m1_exit_step); 60 candles maximum.
   MA_S1 exit: stop 2.50, target 4.00; fast lock best +1/+2/+3 -> stop 0/+1/+2, then 1.00 behind; while the 1m trend favours the trade the stop stays at least 1.50 behind the best price (sr.s1_trend_with); 60 candles maximum.
2. NEW = CURRENT + sr.m1_entry_check (big 1m candle or fast drift against the cross, or hammer / W at the support (SELL), shooting star / M at the resistance (BUY)). Code from the work copy of ma_demo/sr.py, unchanged.
3. Parts of NEW: trend check only (sr.m1_against_trend) and pattern check only (sr.m1_pattern), to see which part matters.
Same exits in all cases; the only difference is which crosses are taken.

## Method
Real broker ticks (BUY exits at bid, SELL at ask); stop-outs add slippage 0.12 (sensitivity 0.30); 0.01 lot = $1 per 1.00 price. Every cross is simulated once (its path does not depend on the case); the cases only choose which crosses are taken (one-side, 40/day rules applied in time order). Daily loss stop, spread / price-drift checks and health checks are not simulated. All thresholds are the live ones: nothing is tuned here.

## Reported per case
Trades, win %, average $, total $, positive days, worst day, max drawdown, day-block bootstrap 95% range of the total. Also the trades that NEW removes: how many, their total $ and win % (if they were taken under CURRENT).

## Verdict rule (fixed now)
NEW is BETTER than CURRENT for a bot only if its total is higher in BOTH slippage cases (0.12 and 0.30) AND the trades it removes have a negative total. WORSE if its total is lower in both cases AND the removed trades have a positive total. Otherwise INCONCLUSIVE. 10 days is a small sample: a BETTER or WORSE here is a hint, not proof.
