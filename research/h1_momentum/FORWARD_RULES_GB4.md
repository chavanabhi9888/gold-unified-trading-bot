# GB4 records, no orders (rules fixed on 27 Nov 2026, 17:42 UTC)

**Sends no orders.** Two more records beside the 1:3 record of `FORWARD_RULES.md`, which does not change. Only signals closing at or after 17:42 UTC on 27 Nov 2026 count.

Both use the same entry rule, first stop (1.5 ATR), 48-candle limit and entry price as `FORWARD_RULES.md`. Each keeps its own one-trade-at-a-time, so they can take different later trades.

| | `gb4` | `gb4_owner` |
|---|---|---|
| Target | 4R | 4R if the market is strong, else 3R |
| Stop | never moved | after +1R it moves to +1R, from the next M5 candle (gap: exit at its open) |
| History average / worst fall | +0.203R / 34.7R | +0.031R / 36.8R |
| Stop the test early at a fall of | 35R | 37R |

**Strong market:** last finished daily close above the daily 200 EMA, and last finished H4 close above the H4 20 EMA, and H4 20 EMA above H4 50 EMA.

## Third record `gb4_c` (added on the owner's request, 27 Nov 2026, 17:52 UTC)
Counts only signals closing at or after that time. Same entry, first stop, limit and **target by market** as `gb4_owner`. **Stop:** after an H1 candle CLOSES above +1R (a wick does not count), the stop moves to +1R, once. History average +0.133R, worst fall 21.0R ($0.55 spread: +82R in total, fall 29.3R). Stop the test early at a fall of 22R; because the higher-spread history fell further, this limit is strict. Same reviews as below.
Limit: a close only slightly above +1R may leave the stop too near the price for the broker; the record does not model this.

**Limit of `gb4_owner`:** a broker does not accept a stop at the current price, and what happens inside the M5 candle that reaches +1R is unknown. Real results could differ from this record. With a $0.55 spread its history result was negative (-31R).

**Review:** progress at 30 and 60 finished trades; 100 is the main review (average zero or below: not supported; above zero is still not proof). Nothing changes automatically. Any rule change starts a new count.
