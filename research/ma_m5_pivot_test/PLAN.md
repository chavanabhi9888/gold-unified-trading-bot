# MA 5m: daily pivot rule on or off, real ticks (owner, 11 Dec 2026). Written BEFORE any result. Research only, nothing live changes.

Why: today (11 Dec) the only MA_M5 crossover, BUY at 12:15 IST (close 3665.75), was refused by the pivot rule ("BUY needs the close
above the daily pivot 3735.64"); gold then rose to about 3740. One missed trade proves nothing, so this test.

Engine: research/ma_m5_stop_lock/run.py (Run / select on research/ma_reel_m5_10d), real broker ticks GOLD.i#, 0.01 lot, one trade at a time,
10 a day max, fill 10 s after the candle closes. Same two periods: P1 5 Sep - 31 Oct 2026, P2 2 Nov - 10 Dec 2026. Slippage 0.12 and 0.30 on stop exits.

Cases:
- A LIVE: today's MA_M5 rules = case "new" (pivot side, London hours, swing stop, pivot levels, S/R block, opposite cross, candle trail, TP extension) + half lock at +10.
- B NO PIVOT RULE: A with only the pivot-side rule removed (BUY/SELL allowed on either side of P). The pivots still count as target levels.

Pass rule (fixed now): B is BETTER only if its total $ beats A in BOTH periods at BOTH slippages. Otherwise keep the pivot rule.
Also reported: trades, win %, worst day, max drawdown, and the trades only B takes (the ones the pivot rule refuses) on their own.
