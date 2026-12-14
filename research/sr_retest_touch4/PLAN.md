# Level bounce (SR_M15): break-and-retest entry and touch distance 4 (written BEFORE any result)

Owner request 11 Dec 2026: "test break and retest entry and touch distance 4". READ-ONLY replay; nothing live changes.

## Cases
- LIVE: today's rules (ma_demo/bounce.py: failed breakout, breakout, bounce with TOUCH 2.00, sideways rule, $20 / $10 stop limits; management: bounce / failed lock, bounce2 stop to entry, breakout trail, half lock from +10, lost-momentum stop). One trade at a time.
- TOUCH4: LIVE with TOUCH 4.00 (the bounce candle may stop up to 4.00 before the level).
- RETEST: LIVE plus a retest entry. A break = a closed 15m candle at least 3.00 beyond a level (STRONG) whose previous close was on the other side. For the next 12 closed candles (3 hours), if no trade is open, the first time price comes back to within 1.00 of the level (SELL after a break down: price rises to level - 1.00; BUY mirror) the bot enters there. Stop 5.00 beyond the level (so about 6.00 + spread from the entry). Target: the next level beyond the entry (minus 1.00), only if the reward is at least the risk; no next level = open target with the breakout trail. Cancelled if a 15m close goes back 5.00 past the level the other way (that is a failed breakout) or after 12 candles; one retest per break. A setup signal at a candle close is taken first.
- BOTH: TOUCH4 + RETEST.

## Data and levels
A) Owner's typed levels (data/manual_levels/history.jsonl, each used from the time it was saved), 8 Dec 13:40 UTC to now: real levels, but only ~3 days.
B) Proxy, about 3 months of M1 (work/ma_m5_3m_candles.parquet + fresh MT5): daily pivots P, R1-R3, S1-S3 of the previous server day as the levels (no hand levels exist then). Not the owner's levels: tests whether the rule mechanics help.
Costs: spread 0.26 in every entry/exit, extra slippage 0.12 and 0.30 on stop exits. M1 candles; if stop and target / entry in the same minute, the worse case is assumed. The 25% drift check is not simulated.

## Verdict rule (fixed now)
A case is BETTER than LIVE only if the proxy (B) total is higher at both slippages AND the owner-level period (A) total is not worse by more than $10. Otherwise NOT BETTER. No number is changed after the result.
