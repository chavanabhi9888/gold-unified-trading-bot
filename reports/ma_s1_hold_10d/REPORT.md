# MA 1m scalp: wait before moving the stop, last 10 days

Plan: research/ma_s1_hold_10d/PLAN.md (written before any result). Read-only; nothing changed or deployed. Live entry rules in every case. 0.01 lot.

### Slippage 0.12

| Case | Trades | Win % | Avg $ | Total $ | Positive days | Worst day $ | Max drawdown $ | Total 95% range |
|---|---|---|---|---|---|---|---|---|
| NOW (move from the first tick) | 245 | 39 | -0.35 | -86.5 | 2/7 | -38.1 | 109.5 | -175 to 6 |
| HOLD 4 min | 244 | 39 | -0.28 | -68.4 | 2/7 | -29.6 | 92.8 | -149 to 19 |
| HOLD 8 min | 244 | 39 | -0.22 | -53.4 | 2/7 | -29.9 | 87.9 | -132 to 44 |
| HOLD 8 min unless best reaches +3.00 | 244 | 41 | -0.36 | -88.6 | 1/7 | -30.4 | 100.7 | -162 to -4 |

### Slippage 0.3

| Case | Trades | Win % | Avg $ | Total $ | Positive days | Worst day $ | Max drawdown $ | Total 95% range |
|---|---|---|---|---|---|---|---|---|
| NOW (move from the first tick) | 245 | 39 | -0.51 | -125.2 | 1/7 | -44.7 | 140.7 | -217 to -29 |
| HOLD 4 min | 244 | 39 | -0.39 | -96.1 | 2/7 | -33.9 | 113.3 | -178 to -6 |
| HOLD 8 min | 244 | 39 | -0.33 | -80.8 | 1/7 | -34.2 | 106.7 | -162 to 21 |
| HOLD 8 min unless best reaches +3.00 | 244 | 41 | -0.50 | -121.7 | 1/7 | -36.0 | 131.6 | -198 to -34 |

How trades ended (slippage 0.12):

| Case | Exit | Trades | Avg $ | Total $ |
|---|---|---|---|---|
| NOW (move from the first tick) | stop | 131 | -2.08 | -272.2 |
| NOW (move from the first tick) | target | 29 | 4.00 | 116.0 |
| NOW (move from the first tick) | time | 1 | 1.24 | 1.2 |
| NOW (move from the first tick) | trail stop | 84 | 0.81 | 68.4 |
| HOLD 4 min | closed at market (stop already passed) | 32 | -0.01 | -0.2 |
| HOLD 4 min | stop | 125 | -2.59 | -324.3 |
| HOLD 4 min | target | 57 | 4.00 | 228.0 |
| HOLD 4 min | time | 1 | 1.24 | 1.2 |
| HOLD 4 min | trail stop | 29 | 0.93 | 26.9 |
| HOLD 8 min | closed at market (stop already passed) | 17 | -0.27 | -4.6 |
| HOLD 8 min | stop | 136 | -2.67 | -363.7 |
| HOLD 8 min | target | 74 | 4.00 | 296.0 |
| HOLD 8 min | time | 1 | 1.24 | 1.2 |
| HOLD 8 min | trail stop | 16 | 1.10 | 17.6 |
| HOLD 8 min unless best reaches +3.00 | closed at market (stop already passed) | 11 | -0.76 | -8.3 |
| HOLD 8 min unless best reaches +3.00 | stop | 132 | -2.67 | -352.8 |
| HOLD 8 min unless best reaches +3.00 | target | 48 | 4.00 | 192.0 |
| HOLD 8 min unless best reaches +3.00 | time | 1 | 1.24 | 1.2 |
| HOLD 8 min unless best reaches +3.00 | trail stop | 52 | 1.53 | 79.4 |

- HOLD 4 min: **BETTER** than NOW (rule fixed in PLAN.md); change at 0.12: +18.1, at 0.30: +29.1
- HOLD 8 min: **BETTER** than NOW (rule fixed in PLAN.md); change at 0.12: +33.1, at 0.30: +44.4
- HOLD 8 min unless best reaches +3.00: **NOT BETTER** than NOW (rule fixed in PLAN.md); change at 0.12: -2.0, at 0.30: +3.5

Limits: 7 trading days, ~250 trades; read the 95% range. The replay is not the real fills; stop-outs add fixed slippage. Daily loss stop and health checks are not simulated.