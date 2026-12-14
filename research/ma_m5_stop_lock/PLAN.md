# MA 5m: stop cap and half-profit lock on 3 months of real ticks (written 10 Dec 2026, before any result)

Question from the 4-day review (7-10 Dec): one trade had a 55.7 stop (3 x ATR cap); winners gave back more than half of their best gain.
Engine: research/ma_reel_m5_10d/run.py, case "new" = today's live MA_M5 entry and exit rules (pivot side, London hours, swing stop, pivot levels, S/R block, opposite cross, candle trail +10 / 10, TP extension).
Data: real broker ticks (GOLD.i#), 0.01 lot, one trade at a time, 10 a day max, fill 10 s after the candle closes.
P1 = 1 Sep - 31 Oct 2026 (server UTC+3), P2 = 2 Nov - 10 Dec 2026 (server UTC+2). Slippage 0.12 and 0.30 on stop exits.

Cases:
- A TODAY
- B stop capped at 15 (a wider stop is moved in to 15 from the fill)
- C stop capped at 20
- D skip the trade when the stop is wider than 20
- E half-profit lock: once the best price is +10 from the fill, the stop is at least fill + 50% of the best gain (checked every minute on ticks), on top of today's trail
- F = C + E

Pass rule (fixed now): a case is BETTER only if its total $ beats A in BOTH periods at BOTH slippages. Otherwise not better. Also reported: trades, win %, worst day, max drawdown, biggest single loss.
Nothing is changed in the bot by this test.

## Addendum (10 Dec 2026, written before running it): fixed target
Owner asked for a target of 15-20. Cases, all with the half lock (E): G = E + fixed target 15 from the fill, H = E + fixed target 20 (no TP extension in G / H).
G or H is BETTER only if its total beats E in BOTH periods at BOTH slippages.
