# GB4 rule C (after an H1 candle closes above +1R the stop moves to +1R; target 1:4 in a strong market, else 1:3): forward record (no orders are placed)

Rules: `research/h1_momentum/FORWARD_RULES_GB4.md`. History test average: +0.133R per trade.

**Finished trades: 2 of 100.**

Total -2.0R, average -1.000R, won 0 of 2.
With $0.20 slippage per trade: total -2.0R. Without signals seen late: 1 trades, total -1.0R.
Largest fall from the highest total: 2.0R (the test stops at 22R).
Too few trades to draw any conclusion.

| Signal candle closed (IST) | MT5 H1 candle (server) | Close / 24-candle high | Volume / 10 average | Entry | Stop | Target | State | R | Seen late |
|---|---|---|---|---|---|---|---|---|---|
| 10 Dec 02:30 | 09 Dec 22:00 | 3849.88 / 3816.70 | 33722 / 17038 | 3850.32 | 3818.84 | 3944.78 | stop | -1.00 | no |
| 03 Dec 12:30 | 03 Dec 08:00 | 3681.47 / 3679.78 | 20735 / 14794 | 3682.17 | 3656.59 | 3758.91 | stop | -1.00 | yes |

Last candle check: 10 Dec 2026 03:19 IST (this file is rewritten when a record changes).
