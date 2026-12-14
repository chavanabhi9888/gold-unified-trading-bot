# MA 1m scalp: stop 5.00, no timing rules, ADX 25, 7-10 Dec 2026

Plan: research/ma_s1_stop5_4d/PLAN.md. Read-only. 0.01 lot.

### Slippage 0.12

| Case | Trades | Win % | Avg $ | Total $ | Mon 7 | Tue 8 | Wed 9 | Thu 10 | Max drawdown $ |
|---|---|---|---|---|---|---|---|---|---|
| NOW (live today) | 155 | 30 | -0.35 | -54.1 | -1.2 | -8.6 | -14.9 | -29.3 | 64.9 |
| NOW + ADX 25 | 20 | 25 | -0.29 | -5.8 | 3.4 | 0.1 | -3.7 | -5.6 | 16.6 |
| Stop 5, no timing rules | 151 | 52 | -0.68 | -102.3 | -33.1 | -49.8 | -14.2 | -5.1 | 110.0 |
| Stop 5, no timing rules + ADX 25 | 19 | 42 | -1.57 | -29.7 | -26.8 | 2.1 | -1.5 | -3.6 | 35.0 |

### Slippage 0.3

| Case | Trades | Win % | Avg $ | Total $ | Mon 7 | Tue 8 | Wed 9 | Thu 10 | Max drawdown $ |
|---|---|---|---|---|---|---|---|---|---|
| NOW (live today) | 155 | 30 | -0.39 | -60.8 | -2.0 | -10.3 | -16.4 | -32.2 | 71.4 |
| NOW + ADX 25 | 20 | 25 | -0.34 | -6.7 | 3.3 | -0.3 | -3.7 | -6.0 | 17.3 |
| Stop 5, no timing rules | 151 | 52 | -0.85 | -128.0 | -38.3 | -56.6 | -21.5 | -11.6 | 134.2 |
| Stop 5, no timing rules + ADX 25 | 19 | 42 | -1.74 | -33.0 | -28.7 | 1.7 | -2.1 | -3.9 | 37.5 |

How trades ended (slippage 0.12):

| Case | Exit | Trades | Avg $ | Total $ |
|---|---|---|---|---|
| NOW (live today) | locked stop | 13 | 2.61 | 33.9 |
| NOW (live today) | quick exit | 108 | -0.54 | -58.7 |
| NOW (live today) | stop | 25 | -2.62 | -65.4 |
| NOW (live today) | target | 9 | 4.00 | 36.0 |
| NOW + ADX 25 | locked stop | 2 | 2.87 | 5.7 |
| NOW + ADX 25 | quick exit | 13 | -0.86 | -11.2 |
| NOW + ADX 25 | stop | 3 | -2.78 | -8.3 |
| NOW + ADX 25 | target | 2 | 4.00 | 8.0 |
| Stop 5, no timing rules | locked stop | 72 | 1.84 | 132.5 |
| Stop 5, no timing rules | stop | 71 | -3.70 | -262.3 |
| Stop 5, no timing rules | target | 7 | 4.00 | 28.0 |
| Stop 5, no timing rules | time | 1 | -0.41 | -0.4 |
| Stop 5, no timing rules + ADX 25 | locked stop | 7 | 2.06 | 14.4 |
| Stop 5, no timing rules + ADX 25 | stop | 11 | -4.38 | -48.1 |
| Stop 5, no timing rules + ADX 25 | target | 1 | 4.00 | 4.0 |

- Stop 5 + no timing + ADX vs NOW + ADX: **NOT BETTER**

Replay takes more trades than the real bot (no drift / stale skips). 4 days only.