# MA 1m: exit a trade that does not move, at -2 / -3 instead of -6 (written 7 Dec 2026, before any result)

READ-ONLY. Nothing in the bot, configuration, approval files or live folder is touched. Output: `research/ma_early_loss_10d/`, `reports/ma_early_loss_10d/`.
Owner brief: early LOSS reduction (not profit protection). Owner request of 7 Dec 2026 to use the real ledger of 30 Nov - 7 Dec 2026 (a one-time use of 2026 data for this test).

## Data
- All 72 CLOSED MA_M1 trades of the demo ledger (open 30 Nov 05:11 UTC .. 7 Dec). 26 closed by the initial stop, 46 by anything else. The 1 open trade is excluded.
- Real tick history of MT5 (2.16 million bid/ask ticks, 30 Nov - 7 Dec). Verification first: entry price vs tick ask/bid at the open time, exit price vs tick at the close time, initial-stop trades closed near their stop level.
- Baseline = the real ledger result of each trade (every existing exit rule, real fills, real costs). Not re-simulated.

## Model A: time + favourable excursion
Parameters: time T in 3, 5, 7, 10 minutes after the entry tick; MFE limit M in +1, +2, +3; early-exit level X in 2, 3 (a loss of X from the fill).
Rule, evaluated only with ticks BEFORE the evaluation time (no look-ahead):
1. At the first tick at or after entry + T (+ bot delay 10 s): MFE = best executable profit since entry (BUY: max bid - fill; SELL: fill - min ask).
2. If MFE >= M: the trade is never touched (existing rules only).
3. If MFE < M and the floating result is already <= -X at that tick: **close at market at that tick** (BUY at the bid, SELL at the ask) minus slippage.
4. Otherwise a stop at -X is set (never wider than the existing stop: if the existing stop is already <= X away, nothing happens). The first later tick that is through -X closes the trade at that tick's executable price (gap = real tick, not the stop level) minus slippage.
5. If the trade was already closed by the existing rules before that, the baseline result stands.
Costs: spread = the real ask - bid of the ticks; slippage on early exits 0.12 (base), 0.05 and 0.30 (sensitivity); commission 0 (ledger); swap 0 (minutes).
Sensitivity: bot delay 10 s (base) vs 40 s.

## Model B: sideways detection + Model A
Facts known at the entry (last closed M1 candle before the entry only), 4 pre-defined sideways signs:
(a) another EMA 9/21 cross in the previous 20 candles; (b) |EMA21 change over 10 candles| < 0.5 ATR; (c) high-low range of the last 30 candles < 5 ATR; (d) |close change over 20 candles| < 1.5 ATR.
SW2 = at least 2 signs; SW3 = at least 3 signs. Model B = Model A applied only to trades flagged sideways (same T, M, X grid).
No thresholds were tuned; all combinations are listed, none is chosen.

## Report for every model
Trades, early exits, initial-stop losses reduced (and $ saved), winners closed too early (count, $ lost), net P&L, per trade, win rate, profit factor, max drawdown (by close time), recovery after early exits (price back at/above the fill within 60 min of the entry; baseline result better than the early exit), comparison with baseline, separately for the 26 and the 46.

## Verdict (fixed now). The sample is 72 trades: exploratory, no significance, no profit claim.
- FAIL: net gain <= 0 vs baseline, or the winners lost by early exits cost more than half of what the 26 saved.
- PASS (exploratory only): net gain > 0 AND gain > 0 in both chronological halves (first 36 / last 36 trades) AND still > 0 with slippage 0.30 AND with delay 40 s AND max drawdown not worse AND not FAIL.
- Otherwise INCONCLUSIVE.
