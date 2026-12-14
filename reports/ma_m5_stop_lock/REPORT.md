# MA 5m: stop cap and half-profit lock, real ticks

Plan: research/ma_m5_stop_lock/PLAN.md (written before any result). Read-only. 0.01 lot, $.

## Slippage 0.12

| Case | Period | Trades | Win % | Avg $ | Total $ | Worst day $ | Max drawdown $ | Biggest loss $ | Avg stop |
|---|---|---|---|---|---|---|---|---|---|
| A TODAY | P1 5 Sep-31 Oct | 58 | 45 | -1.66 | -96.2 | -28.0 | 109.0 | -19.2 | 10.8 |
| A TODAY | P2 2 Nov-10 Dec | 28 | 64 | 4.96 | 138.8 | -26.5 | 33.0 | -15.8 | 15.6 |
| B stop cap 15 | P1 5 Sep-31 Oct | 58 | 45 | -1.59 | -92.0 | -28.0 | 108.5 | -15.5 | 10.2 |
| B stop cap 15 | P2 2 Nov-10 Dec | 28 | 54 | 0.31 | 8.7 | -26.5 | 61.5 | -15.3 | 12.5 |
| C stop cap 20 | P1 5 Sep-31 Oct | 58 | 45 | -1.66 | -96.2 | -28.0 | 109.0 | -19.2 | 10.6 |
| C stop cap 20 | P2 2 Nov-10 Dec | 28 | 61 | 2.76 | 77.2 | -26.5 | 33.0 | -20.1 | 13.8 |
| D skip stop > 20 | P1 5 Sep-31 Oct | 56 | 46 | -1.22 | -68.2 | -20.8 | 87.8 | -19.2 | 10.3 |
| D skip stop > 20 | P2 2 Nov-10 Dec | 24 | 58 | 2.21 | 52.9 | -26.5 | 46.9 | -15.8 | 12.8 |
| E half lock at +10 | P1 5 Sep-31 Oct | 58 | 45 | -1.27 | -73.4 | -28.0 | 80.6 | -19.2 | 10.8 |
| E half lock at +10 | P2 2 Nov-10 Dec | 28 | 64 | 5.03 | 140.9 | -26.5 | 34.3 | -15.8 | 15.6 |
| F cap 20 + half lock | P1 5 Sep-31 Oct | 58 | 45 | -1.27 | -73.4 | -28.0 | 80.6 | -19.2 | 10.6 |
| F cap 20 + half lock | P2 2 Nov-10 Dec | 28 | 61 | 2.83 | 79.3 | -26.5 | 34.3 | -20.1 | 13.8 |
| G half lock + target 15 | P1 5 Sep-31 Oct | 58 | 45 | -0.75 | -43.7 | -28.0 | 60.7 | -19.2 | 10.8 |
| G half lock + target 15 | P2 2 Nov-10 Dec | 28 | 64 | 2.38 | 66.7 | -26.5 | 34.3 | -15.8 | 15.6 |
| H half lock + target 20 | P1 5 Sep-31 Oct | 58 | 45 | -0.49 | -28.5 | -28.0 | 60.7 | -19.2 | 10.8 |
| H half lock + target 20 | P2 2 Nov-10 Dec | 28 | 64 | 2.70 | 75.6 | -26.5 | 34.3 | -15.8 | 15.6 |

## Slippage 0.3

| Case | Period | Trades | Win % | Avg $ | Total $ | Worst day $ | Max drawdown $ | Biggest loss $ | Avg stop |
|---|---|---|---|---|---|---|---|---|---|
| A TODAY | P1 5 Sep-31 Oct | 58 | 45 | -1.77 | -102.7 | -28.0 | 113.3 | -19.4 | 10.8 |
| A TODAY | P2 2 Nov-10 Dec | 28 | 64 | 4.83 | 135.3 | -26.7 | 33.9 | -16.0 | 15.6 |
| B stop cap 15 | P1 5 Sep-31 Oct | 58 | 45 | -1.70 | -98.5 | -28.0 | 112.9 | -15.7 | 10.2 |
| B stop cap 15 | P2 2 Nov-10 Dec | 28 | 54 | 0.18 | 5.1 | -26.7 | 63.5 | -15.5 | 12.5 |
| C stop cap 20 | P1 5 Sep-31 Oct | 58 | 45 | -1.77 | -102.7 | -28.0 | 113.3 | -19.4 | 10.6 |
| C stop cap 20 | P2 2 Nov-10 Dec | 28 | 61 | 2.63 | 73.7 | -26.7 | 33.9 | -20.3 | 13.8 |
| D skip stop > 20 | P1 5 Sep-31 Oct | 56 | 46 | -1.33 | -74.7 | -20.8 | 91.6 | -19.4 | 10.3 |
| D skip stop > 20 | P2 2 Nov-10 Dec | 24 | 58 | 2.08 | 50.0 | -26.7 | 48.2 | -16.0 | 12.8 |
| E half lock at +10 | P1 5 Sep-31 Oct | 58 | 45 | -1.38 | -80.3 | -28.0 | 85.0 | -19.4 | 10.8 |
| E half lock at +10 | P2 2 Nov-10 Dec | 28 | 64 | 4.90 | 137.3 | -26.7 | 35.2 | -16.0 | 15.6 |
| F cap 20 + half lock | P1 5 Sep-31 Oct | 58 | 45 | -1.38 | -80.3 | -28.0 | 85.0 | -19.4 | 10.6 |
| F cap 20 + half lock | P2 2 Nov-10 Dec | 28 | 61 | 2.70 | 75.7 | -26.7 | 35.2 | -20.3 | 13.8 |
| G half lock + target 15 | P1 5 Sep-31 Oct | 58 | 45 | -0.85 | -49.3 | -28.0 | 63.0 | -19.4 | 10.8 |
| G half lock + target 15 | P2 2 Nov-10 Dec | 28 | 64 | 2.28 | 63.9 | -26.7 | 35.2 | -16.0 | 15.6 |
| H half lock + target 20 | P1 5 Sep-31 Oct | 58 | 45 | -0.59 | -34.4 | -28.0 | 61.1 | -19.4 | 10.8 |
| H half lock + target 20 | P2 2 Nov-10 Dec | 28 | 64 | 2.58 | 72.4 | -26.7 | 35.2 | -16.0 | 15.6 |

## Exits (slippage 0.12, both periods)

| Case | Exit | Trades | Avg $ | Total $ |
|---|---|---|---|---|
| A TODAY | Friday 20:30 UTC close | 1 | -0.28 | -0.3 |
| A TODAY | London open 07:00 UTC close | 7 | 2.93 | 20.5 |
| A TODAY | opposite cross | 18 | -6.96 | -125.3 |
| A TODAY | profit lock: price already through | 1 | 3.41 | 3.4 |
| A TODAY | stop | 21 | -10.49 | -220.3 |
| A TODAY | target | 4 | 24.81 | 99.2 |
| A TODAY | trail / lock stop | 34 | 7.80 | 265.3 |
| B stop cap 15 | Friday 20:30 UTC close | 1 | -0.28 | -0.3 |
| B stop cap 15 | London open 07:00 UTC close | 7 | 2.93 | 20.5 |
| B stop cap 15 | opposite cross | 18 | -6.96 | -125.3 |
| B stop cap 15 | profit lock: price already through | 1 | 3.41 | 3.4 |
| B stop cap 15 | stop | 24 | -10.88 | -261.1 |
| B stop cap 15 | target | 3 | 21.58 | 64.7 |
| B stop cap 15 | trail / lock stop | 32 | 6.71 | 214.7 |
| C stop cap 20 | Friday 20:30 UTC close | 1 | -0.28 | -0.3 |
| C stop cap 20 | London open 07:00 UTC close | 7 | 2.93 | 20.5 |
| C stop cap 20 | opposite cross | 18 | -6.96 | -125.3 |
| C stop cap 20 | profit lock: price already through | 1 | 3.41 | 3.4 |
| C stop cap 20 | stop | 22 | -10.93 | -240.4 |
| C stop cap 20 | target | 4 | 24.81 | 99.2 |
| C stop cap 20 | trail / lock stop | 33 | 6.78 | 223.8 |
| D skip stop > 20 | Friday 20:30 UTC close | 1 | -0.28 | -0.3 |
| D skip stop > 20 | London open 07:00 UTC close | 7 | 2.93 | 20.5 |
| D skip stop > 20 | opposite cross | 16 | -6.08 | -97.3 |
| D skip stop > 20 | profit lock: price already through | 1 | 3.41 | 3.4 |
| D skip stop > 20 | stop | 21 | -10.49 | -220.3 |
| D skip stop > 20 | target | 3 | 21.58 | 64.7 |
| D skip stop > 20 | trail / lock stop | 31 | 6.90 | 213.9 |
| E half lock at +10 | Friday 20:30 UTC close | 1 | -0.28 | -0.3 |
| E half lock at +10 | London open 07:00 UTC close | 6 | 2.68 | 16.1 |
| E half lock at +10 | opposite cross | 18 | -6.96 | -125.3 |
| E half lock at +10 | stop | 21 | -10.49 | -220.3 |
| E half lock at +10 | target | 3 | 25.42 | 76.3 |
| E half lock at +10 | trail / lock stop | 37 | 8.67 | 320.9 |
| F cap 20 + half lock | Friday 20:30 UTC close | 1 | -0.28 | -0.3 |
| F cap 20 + half lock | London open 07:00 UTC close | 6 | 2.68 | 16.1 |
| F cap 20 + half lock | opposite cross | 18 | -6.96 | -125.3 |
| F cap 20 + half lock | stop | 22 | -10.93 | -240.4 |
| F cap 20 + half lock | target | 3 | 25.42 | 76.3 |
| F cap 20 + half lock | trail / lock stop | 36 | 7.76 | 279.4 |
| G half lock + target 15 | Friday 20:30 UTC close | 1 | -0.28 | -0.3 |
| G half lock + target 15 | London open 07:00 UTC close | 6 | 2.68 | 16.1 |
| G half lock + target 15 | opposite cross | 18 | -6.96 | -125.3 |
| G half lock + target 15 | stop | 21 | -10.49 | -220.3 |
| G half lock + target 15 | target | 14 | 15.00 | 210.0 |
| G half lock + target 15 | trail / lock stop | 26 | 5.49 | 142.8 |
| H half lock + target 20 | Friday 20:30 UTC close | 1 | -0.28 | -0.3 |
| H half lock + target 20 | London open 07:00 UTC close | 6 | 2.68 | 16.1 |
| H half lock + target 20 | opposite cross | 18 | -6.96 | -125.3 |
| H half lock + target 20 | stop | 21 | -10.49 | -220.3 |
| H half lock + target 20 | target | 10 | 20.00 | 200.0 |
| H half lock + target 20 | trail / lock stop | 30 | 5.90 | 176.9 |

TODAY winners: 44, best gain on average 16.9, kept 8.9. Trades with stop > 20: 6 (total 57.8).

- B stop cap 15: **NOT BETTER** than A TODAY
- C stop cap 20: **NOT BETTER** than A TODAY
- D skip stop > 20: **NOT BETTER** than A TODAY
- E half lock at +10: **BETTER** than A TODAY
- F cap 20 + half lock: **NOT BETTER** than A TODAY
- G half lock + target 15: **NOT BETTER** than E half lock at +10
- H half lock + target 20: **NOT BETTER** than E half lock at +10

Limits: daily loss stop, broker minimum stop distance and health checks not simulated; one 3-month window; P1 hours use UTC+3.