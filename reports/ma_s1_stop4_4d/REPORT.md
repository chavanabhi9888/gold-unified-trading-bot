# MA 1m scalp: stop 4.00, no trailing stop, 7-10 Dec 2026

Plan: research/ma_s1_stop4_4d/PLAN.md (written before any result). Read-only; nothing changed. 0.01 lot ($ = price units).

### Slippage 0.12

| Case | Trades | Win % | Avg $ | Total $ | Mon 7 | Tue 8 | Wed 9 | Thu 10 | Max drawdown $ |
|---|---|---|---|---|---|---|---|---|---|
| NOW (live: stop 2.50 + locks + quick exit) | 155 | 30 | -0.38 | -58.3 | -0.1 | -10.5 | -16.8 | -30.8 | 70.2 |
| ASKED: stop 4, target 4, no trailing, quick exit kept | 155 | 31 | -0.37 | -57.6 | 7.2 | -20.4 | -20.3 | -24.1 | 69.4 |
| ASKED, no quick exit: stop 4, target 4 only | 152 | 43 | -0.72 | -110.0 | -19.7 | -36.3 | -13.4 | -40.5 | 117.9 |

### Slippage 0.3

| Case | Trades | Win % | Avg $ | Total $ | Mon 7 | Tue 8 | Wed 9 | Thu 10 | Max drawdown $ |
|---|---|---|---|---|---|---|---|---|---|
| NOW (live: stop 2.50 + locks + quick exit) | 155 | 30 | -0.42 | -64.5 | -0.7 | -11.8 | -18.5 | -33.5 | 76.3 |
| ASKED: stop 4, target 4, no trailing, quick exit kept | 155 | 31 | -0.39 | -60.8 | 7.2 | -21.3 | -21.2 | -25.5 | 72.6 |
| ASKED, no quick exit: stop 4, target 4 only | 152 | 43 | -0.83 | -125.5 | -23.0 | -40.5 | -17.2 | -44.8 | 133.2 |

How trades ended (slippage 0.12):

| Case | Exit | Trades | Avg $ | Total $ |
|---|---|---|---|---|
| NOW | locked stop | 9 | 1.53 | 13.8 |
| NOW | quick exit | 108 | -0.54 | -58.7 |
| NOW | stop | 25 | -2.62 | -65.4 |
| NOW | target | 13 | 4.00 | 52.0 |
| ASKED | quick exit | 113 | -0.68 | -77.3 |
| ASKED | stop | 18 | -4.24 | -76.3 |
| ASKED | target | 24 | 4.00 | 96.0 |
| NOQUICK | stop | 86 | -4.24 | -365.0 |
| NOQUICK | target | 63 | 4.00 | 252.0 |
| NOQUICK | time | 3 | 0.99 | 3.0 |

- ASKED: stop 4, target 4, no trailing, quick exit kept: **BETTER** than NOW; change at 0.12: +0.8, at 0.30: +3.7
- ASKED, no quick exit: stop 4, target 4 only: **NOT BETTER** than NOW; change at 0.12: -51.7, at 0.30: -61.1

Check: the real ledger for these days is 83 trades, -47.04. The replay does not copy real skips (price drift check, stale signals, restarts) or real fills.
Limits: 4 days only; one choppy day can swing the result.