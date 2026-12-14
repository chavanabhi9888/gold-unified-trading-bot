# Level bounce: break-and-retest entry and touch distance 4

Plan: research/sr_retest_touch4/PLAN.md (written before any result). Read-only; nothing live changed. 0.01 lot ($ = price units).

## A) Owner's typed levels, 08 Dec to 10 Dec 2026 (server time)

Slippage 0.12:

| Case | Trades | Win % | Avg $ | Total $ | Worst trade $ | Max drawdown $ | Retest trades (total $) |
|---|---|---|---|---|---|---|---|
| LIVE | 8 | 50 | 1.16 | 9.3 | -10.1 | 30.4 | 0 (0.0) |
| TOUCH4 | 9 | 56 | 1.73 | 15.6 | -10.1 | 30.4 | 0 (0.0) |
| RETEST | 9 | 56 | 4.04 | 36.3 | -10.1 | 13.8 | 6 (13.3) |
| BOTH | 10 | 60 | 4.26 | 42.6 | -10.1 | 12.2 | 6 (13.3) |

Slippage 0.3:

| Case | Trades | Win % | Avg $ | Total $ | Worst trade $ | Max drawdown $ | Retest trades (total $) |
|---|---|---|---|---|---|---|---|
| LIVE | 8 | 50 | 1.01 | 8.0 | -10.3 | 30.9 | 0 (0.0) |
| TOUCH4 | 9 | 56 | 1.59 | 14.3 | -10.3 | 30.9 | 0 (0.0) |
| RETEST | 9 | 56 | 3.90 | 35.1 | -10.3 | 14.5 | 6 (12.4) |
| BOTH | 10 | 60 | 4.13 | 41.3 | -10.3 | 12.6 | 6 (12.4) |

Trades by entry kind, BOTH, slippage 0.12:

| Kind | Trades | Win % | Total $ |
|---|---|---|---|
| bounce | 4 | 75 | 29.3 |
| retest | 6 | 50 | 13.3 |

Every trade, owner levels, BOTH, slippage 0.12 (IST):

| Opened | Kind | Side | Entry | Exit | How | $ |
|---|---|---|---|---|---|---|
| 08 Dec 19:30 | bounce | BUY | 3769.45 | 3794.00 | target | 24.55 |
| 08 Dec 23:45 | bounce | BUY | 3772.64 | 3762.52 | stop | -10.12 |
| 09 Dec 02:00 | bounce | SELL | 3764.74 | 3758.46 | locked stop | 6.28 |
| 09 Dec 05:00 | bounce | BUY | 3755.33 | 3763.88 | locked stop | 8.55 |
| 09 Dec 06:30 | retest | SELL | 3765.00 | 3771.12 | stop | -6.12 |
| 09 Dec 06:37 | retest | BUY | 3754.00 | 3747.88 | stop | -6.12 |
| 10 Dec 00:51 | retest | SELL | 3736.00 | 3731.11 | locked stop | 4.89 |
| 10 Dec 01:04 | retest | SELL | 3749.00 | 3738.26 | target | 10.74 |
| 10 Dec 01:09 | retest | SELL | 3784.00 | 3767.93 | locked stop | 16.07 |
| 10 Dec 01:30 | retest | BUY | 3786.00 | 3779.88 | stop | -6.12 |

## B) Proxy: daily pivot levels, 03 Sep to 10 Dec 2026 (server time)

Slippage 0.12:

| Case | Trades | Win % | Avg $ | Total $ | Worst trade $ | Max drawdown $ | Retest trades (total $) |
|---|---|---|---|---|---|---|---|
| LIVE | 222 | 49 | -0.29 | -64.0 | -10.1 | 292.5 | 0 (0.0) |
| TOUCH4 | 227 | 48 | -0.39 | -87.6 | -10.1 | 275.9 | 0 (0.0) |
| RETEST | 259 | 41 | -0.66 | -171.2 | -10.1 | 277.6 | 92 (-170.6) |
| BOTH | 262 | 40 | -0.64 | -167.1 | -10.1 | 255.4 | 88 (-171.3) |

Slippage 0.3:

| Case | Trades | Win % | Avg $ | Total $ | Worst trade $ | Max drawdown $ | Retest trades (total $) |
|---|---|---|---|---|---|---|---|
| LIVE | 222 | 49 | -0.46 | -102.6 | -10.3 | 305.8 | 0 (0.0) |
| TOUCH4 | 227 | 48 | -0.56 | -127.2 | -10.3 | 286.0 | 0 (0.0) |
| RETEST | 259 | 41 | -0.83 | -216.2 | -10.3 | 292.9 | 92 (-186.6) |
| BOTH | 262 | 40 | -0.81 | -212.7 | -10.3 | 291.2 | 88 (-186.6) |

Trades by entry kind, BOTH, slippage 0.12:

| Kind | Trades | Win % | Total $ |
|---|---|---|---|
| bounce | 148 | 46 | -33.8 |
| breakout | 10 | 60 | 8.4 |
| failed | 16 | 62 | 29.5 |
| retest | 88 | 24 | -171.3 |

## Verdict (rule fixed in PLAN.md)

- TOUCH4: **NOT BETTER** than LIVE. Proxy change -23.6 / -24.7; owner levels change +6.3
- RETEST: **NOT BETTER** than LIVE. Proxy change -107.2 / -113.7; owner levels change +27.0
- BOTH: **NOT BETTER** than LIVE. Proxy change -103.1 / -110.1; owner levels change +33.3

Limits: owner levels exist for ~3 days only; the proxy uses pivots, not hand levels; M1 candles (not ticks); the 25% drift check and the real fills are not simulated.
Note: the first run had two bugs in the retest code (entry 1.00 on the wrong side of the level; the broken level itself could be the target). Both were fixed and the test was run again with the plan unchanged; the tables above are from the fixed run. The replay of LIVE on the owner's levels (+9.3) differs from the real bot (-13.4) because the replay uses today's rules for all days, skips the drift check, and counts a trade at 19:30 IST on 8 Dec that the real bot did not take.
