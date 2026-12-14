# MA 1m scalp: wait before moving the stop, last 10 days

Plan: research/ma_s1_ladder_10d/PLAN.md (written before any result). Read-only; nothing changed or deployed. Live entry rules in every case. 0.01 lot.

### Slippage 0.12

| Case | Trades | Win % | Avg $ | Total $ | Positive days | Worst day $ | Max drawdown $ | Total 95% range |
|---|---|---|---|---|---|---|---|---|
| A NOW | 245 | 39 | -0.35 | -86.5 | 2/7 | -38.1 | 109.5 | -175 to 6 |
| B BUILT (wait 8 / +3, old ladder) | 244 | 41 | -0.36 | -88.6 | 1/7 | -30.4 | 100.7 | -162 to -4 |
| C owner ladder, no wait, no trend hold | 244 | 46 | -0.33 | -79.7 | 1/7 | -29.0 | 92.1 | -147 to -3 |
| D owner ladder + wait 8 / +3, no trend hold | 244 | 43 | -0.28 | -68.5 | 1/7 | -28.2 | 81.0 | -142 to 19 |
| E owner ladder + wait 8 / +3 + trend hold | 244 | 43 | -0.34 | -82.4 | 1/7 | -30.2 | 92.7 | -154 to -3 |
| F owner ladder + trend hold, no wait | 244 | 46 | -0.36 | -87.8 | 1/7 | -30.8 | 102.2 | -158 to -5 |

### Slippage 0.3

| Case | Trades | Win % | Avg $ | Total $ | Positive days | Worst day $ | Max drawdown $ | Total 95% range |
|---|---|---|---|---|---|---|---|---|
| A NOW | 245 | 39 | -0.51 | -125.2 | 1/7 | -44.7 | 140.7 | -217 to -29 |
| B BUILT (wait 8 / +3, old ladder) | 244 | 41 | -0.50 | -121.7 | 1/7 | -36.0 | 131.6 | -198 to -34 |
| C owner ladder, no wait, no trend hold | 244 | 46 | -0.50 | -121.5 | 1/7 | -35.8 | 130.8 | -192 to -43 |
| D owner ladder + wait 8 / +3, no trend hold | 244 | 43 | -0.43 | -105.4 | 1/7 | -33.1 | 111.8 | -181 to -16 |
| E owner ladder + wait 8 / +3 + trend hold | 244 | 42 | -0.47 | -115.8 | 1/7 | -35.4 | 123.9 | -190 to -33 |
| F owner ladder + trend hold, no wait | 244 | 45 | -0.51 | -125.1 | 1/7 | -37.1 | 137.1 | -200 to -39 |

How trades ended (slippage 0.12):

| Case | Exit | Trades | Avg $ | Total $ |
|---|---|---|---|---|
| A NOW | stop | 131 | -2.08 | -272.2 |
| A NOW | target | 29 | 4.00 | 116.0 |
| A NOW | time | 1 | 1.24 | 1.2 |
| A NOW | trail stop | 84 | 0.81 | 68.4 |
| B BUILT (wait 8 / +3, old ladder) | closed at market (stop already passed) | 11 | -0.76 | -8.3 |
| B BUILT (wait 8 / +3, old ladder) | stop | 132 | -2.67 | -352.8 |
| B BUILT (wait 8 / +3, old ladder) | target | 48 | 4.00 | 192.0 |
| B BUILT (wait 8 / +3, old ladder) | time | 1 | 1.24 | 1.2 |
| B BUILT (wait 8 / +3, old ladder) | trail stop | 52 | 1.53 | 79.4 |
| C owner ladder, no wait, no trend hold | stop | 132 | -2.42 | -319.6 |
| C owner ladder, no wait, no trend hold | target | 11 | 4.00 | 44.0 |
| C owner ladder, no wait, no trend hold | time | 1 | 1.24 | 1.2 |
| C owner ladder, no wait, no trend hold | trail stop | 100 | 1.95 | 194.6 |
| D owner ladder + wait 8 / +3, no trend hold | closed at market (stop already passed) | 13 | 0.14 | 1.8 |
| D owner ladder + wait 8 / +3, no trend hold | stop | 133 | -2.69 | -357.8 |
| D owner ladder + wait 8 / +3, no trend hold | target | 25 | 4.00 | 100.0 |
| D owner ladder + wait 8 / +3, no trend hold | time | 1 | 1.24 | 1.2 |
| D owner ladder + wait 8 / +3, no trend hold | trail stop | 72 | 2.59 | 186.4 |
| E owner ladder + wait 8 / +3 + trend hold | closed at market (stop already passed) | 8 | -0.82 | -6.6 |
| E owner ladder + wait 8 / +3 + trend hold | stop | 133 | -2.69 | -357.8 |
| E owner ladder + wait 8 / +3 + trend hold | target | 50 | 4.00 | 200.0 |
| E owner ladder + wait 8 / +3 + trend hold | time | 1 | 1.24 | 1.2 |
| E owner ladder + wait 8 / +3 + trend hold | trail stop | 52 | 1.55 | 80.7 |
| F owner ladder + trend hold, no wait | stop | 132 | -2.42 | -319.6 |
| F owner ladder + trend hold, no wait | target | 36 | 4.00 | 144.0 |
| F owner ladder + trend hold, no wait | time | 1 | 1.24 | 1.2 |
| F owner ladder + trend hold, no wait | trail stop | 75 | 1.15 | 86.6 |

- B BUILT (wait 8 / +3, old ladder): **NOT BETTER** than NOW (rule fixed in PLAN.md); change at 0.12: -2.0, at 0.30: +3.5
- C owner ladder, no wait, no trend hold: **BETTER** than NOW (rule fixed in PLAN.md); change at 0.12: +6.8, at 0.30: +3.7
- D owner ladder + wait 8 / +3, no trend hold: **BETTER** than NOW (rule fixed in PLAN.md); change at 0.12: +18.1, at 0.30: +19.9
- E owner ladder + wait 8 / +3 + trend hold: **BETTER** than NOW (rule fixed in PLAN.md); change at 0.12: +4.1, at 0.30: +9.5
- F owner ladder + trend hold, no wait: **NOT BETTER** than NOW (rule fixed in PLAN.md); change at 0.12: -1.3, at 0.30: +0.2

Limits: 7 trading days, ~250 trades; read the 95% range. The replay is not the real fills; stop-outs add fixed slippage. Daily loss stop and health checks are not simulated.