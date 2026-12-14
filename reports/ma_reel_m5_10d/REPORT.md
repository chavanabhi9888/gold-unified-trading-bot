# MA 5m: the four Reel rules vs the current rules

Plan: research/ma_reel_m5_10d/PLAN.md (written before any result). Read-only; nothing was changed, deployed or approved. 0.01 lot, $ per trade.

## Test A: last 10 days, real broker ticks

M5 crosses in the period: 38 (of which pass the 23:12 rule: 37).

### Slippage 0.12

| Case | Trades | Win % | Avg $ | Total $ | Positive days | Worst day $ | Max drawdown $ | Total 95% range (by day) |
|---|---|---|---|---|---|---|---|---|
| CURRENT rules | 20 | 45 | -0.38 | -7.6 | 3/7 | -25.3 | 30.7 | -78 to 58 |
| current + daily pivot side only | 13 | 54 | 0.90 | 11.7 | 3/5 | -15.1 | 20.5 | -40 to 65 |
| current + Asia/New York hours only | 14 | 43 | -1.66 | -23.2 | 2/6 | -20.1 | 27.3 | -68 to 13 |
| current + swing stop only | 20 | 60 | -2.23 | -44.5 | 4/7 | -45.9 | 58.5 | -159 to 52 |
| current + pivot levels only | 20 | 45 | -0.38 | -7.6 | 3/7 | -25.3 | 30.7 | -78 to 58 |
| NEW = all four Reel rules | 8 | 75 | 0.99 | 7.9 | 3/4 | -17.9 | 18.6 | -42 to 50 |

### Slippage 0.3

| Case | Trades | Win % | Avg $ | Total $ | Positive days | Worst day $ | Max drawdown $ | Total 95% range (by day) |
|---|---|---|---|---|---|---|---|---|
| CURRENT rules | 20 | 45 | -0.53 | -10.7 | 3/7 | -26.4 | 32.0 | -83 to 55 |
| current + daily pivot side only | 13 | 54 | 0.76 | 9.9 | 3/5 | -15.8 | 21.4 | -42 to 62 |
| current + Asia/New York hours only | 14 | 43 | -1.80 | -25.2 | 2/6 | -21.0 | 28.5 | -72 to 12 |
| current + swing stop only | 20 | 60 | -2.38 | -47.6 | 4/7 | -46.6 | 60.6 | -163 to 48 |
| current + pivot levels only | 20 | 45 | -0.53 | -10.7 | 3/7 | -26.4 | 32.0 | -83 to 55 |
| NEW = all four Reel rules | 8 | 75 | 0.85 | 6.8 | 3/4 | -18.2 | 18.8 | -43 to 49 |

How the trades ended (slippage 0.12):

| Case | Exit | Trades | Avg $ | Total $ |
|---|---|---|---|---|
| current | profit lock: price already through | 1 | 3.41 | 3.4 |
| current | stop | 11 | -5.23 | -57.5 |
| current | target | 2 | 12.61 | 25.2 |
| current | trail stop | 6 | 3.54 | 21.2 |
| new | opposite cross | 1 | -4.09 | -4.1 |
| new | profit lock: price already through | 1 | 3.41 | 3.4 |
| new | stop | 1 | -14.49 | -14.5 |
| new | trail stop | 5 | 4.61 | 23.1 |

Average stop distance at the fill: current 6.60, new 13.39.

What each entry rule refuses (every cross that passes the 23:12 rule and the S/R block, simulated alone with today's exit, slippage 0.12):

| Rule | Crosses refused | Win % | Total $ |
|---|---|---|---|
| daily pivot side | 7 | 29 | -19.3 |
| London hours / Friday evening | 6 | 50 | 16.7 |
| either | 12 | 33 | -7.7 |

## Test B: 27 Oct to 08 Dec 2026, rough price path from M1 candles

M5 crosses in the period: 143 (of which pass the 23:12 rule: 142).

### Slippage 0.12

| Case | Trades | Win % | Avg $ | Total $ | Positive days | Worst day $ | Max drawdown $ | Total 95% range (by day) |
|---|---|---|---|---|---|---|---|---|
| CURRENT rules | 78 | 54 | -0.88 | -68.3 | 15/30 | -49.1 | 98.9 | -224 to 79 |
| current + daily pivot side only | 55 | 58 | -0.60 | -32.8 | 15/28 | -57.4 | 59.1 | -192 to 104 |
| current + Asia/New York hours only | 43 | 51 | -0.07 | -3.1 | 12/23 | -22.0 | 54.9 | -95 to 88 |
| current + swing stop only | 78 | 60 | -0.31 | -23.9 | 19/30 | -49.1 | 83.3 | -217 to 165 |
| current + pivot levels only | 77 | 55 | -0.74 | -57.3 | 15/30 | -49.1 | 87.9 | -208 to 86 |
| NEW = all four Reel rules | 29 | 59 | 1.51 | 43.7 | 12/19 | -21.1 | 33.9 | -72 to 177 |

### Slippage 0.3

| Case | Trades | Win % | Avg $ | Total $ | Positive days | Worst day $ | Max drawdown $ | Total 95% range (by day) |
|---|---|---|---|---|---|---|---|---|
| CURRENT rules | 78 | 54 | -1.00 | -78.4 | 15/30 | -49.5 | 107.7 | -235 to 70 |
| current + daily pivot side only | 55 | 58 | -0.73 | -40.2 | 15/28 | -57.5 | 64.8 | -199 to 98 |
| current + Asia/New York hours only | 43 | 51 | -0.20 | -8.5 | 11/23 | -22.7 | 59.4 | -102 to 83 |
| current + swing stop only | 78 | 60 | -0.44 | -34.3 | 19/30 | -49.5 | 85.4 | -229 to 156 |
| current + pivot levels only | 77 | 55 | -0.88 | -67.5 | 15/30 | -49.5 | 96.9 | -219 to 77 |
| NEW = all four Reel rules | 29 | 59 | 1.40 | 40.5 | 12/19 | -21.5 | 34.3 | -76 to 174 |

How the trades ended (slippage 0.12):

| Case | Exit | Trades | Avg $ | Total $ |
|---|---|---|---|---|
| current | opposite cross | 4 | -6.29 | -25.1 |
| current | profit lock: price already through | 5 | 1.49 | 7.5 |
| current | stop | 25 | -8.71 | -217.7 |
| current | target | 13 | 7.47 | 97.1 |
| current | trail stop | 31 | 2.26 | 70.0 |
| new | London open 07:00 UTC close | 1 | -3.35 | -3.3 |
| new | opposite cross | 6 | -7.50 | -45.0 |
| new | profit lock: price already through | 4 | 11.62 | 46.5 |
| new | stop | 1 | -15.59 | -15.6 |
| new | trail stop | 17 | 3.60 | 61.2 |

Average stop distance at the fill: current 6.28, new 14.23.

What each entry rule refuses (every cross that passes the 23:12 rule and the S/R block, simulated alone with today's exit, slippage 0.12):

| Rule | Crosses refused | Win % | Total $ |
|---|---|---|---|
| daily pivot side | 23 | 43 | -35.5 |
| London hours / Friday evening | 35 | 57 | -65.2 |
| either | 49 | 53 | -83.8 |

**Verdict: BETTER** (rule fixed in PLAN.md: BETTER only if NEW has the higher total at both slippages in both tests).

## Limits

- Few trades: read the 95% range columns; a handful of events decides the totals.
- Test B uses a made-up path inside each candle (adverse extreme first), so it is harsher and rougher than Test A. Months in it may include different broker clock offsets (summer/winter); all times use UTC+2.
- Daily loss stop, health and drift checks and the broker's minimum stop distance are not simulated.
- The Reel rules were written on 8 Dec; no number in them was tuned on this data.