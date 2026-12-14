# MA 5m: tighter candle trail, live entry rules

Plan: research/ma_m5_trail_10d/PLAN.md (written before any result). Read-only; nothing changed. 0.01 lot.

## Test A: 10 days, real ticks

### Slippage 0.12

| Case | Trades | Win % | Avg $ | Total $ | Positive days | Worst day $ | Max drawdown $ | Total 95% range |
|---|---|---|---|---|---|---|---|---|
| A TODAY (start 4, gap 6) | 8 | 75 | 0.99 | 7.9 | 3/4 | -17.9 | 18.6 | -42 to 50 |
| B start 3, gap 4 | 8 | 75 | -0.46 | -3.7 | 3/4 | -17.9 | 18.6 | -52 to 33 |
| C start 3, gap 3 | 8 | 75 | -0.55 | -4.4 | 3/4 | -16.9 | 18.6 | -48 to 23 |
| D start 5, gap 5 | 8 | 62 | 0.31 | 2.5 | 3/4 | -26.5 | 18.6 | -66 to 56 |

### Slippage 0.3

| Case | Trades | Win % | Avg $ | Total $ | Positive days | Worst day $ | Max drawdown $ | Total 95% range |
|---|---|---|---|---|---|---|---|---|
| A TODAY (start 4, gap 6) | 8 | 75 | 0.85 | 6.8 | 3/4 | -18.2 | 18.8 | -43 to 49 |
| B start 3, gap 4 | 8 | 75 | -0.57 | -4.6 | 3/4 | -18.2 | 18.8 | -53 to 32 |
| C start 3, gap 3 | 8 | 75 | -0.68 | -5.5 | 3/4 | -17.3 | 18.8 | -49 to 22 |
| D start 5, gap 5 | 8 | 62 | 0.20 | 1.6 | 3/4 | -26.7 | 18.8 | -67 to 55 |

Exits (slippage 0.12):

| Case | Exit | Trades | Avg $ | Total $ |
|---|---|---|---|---|
| A TODAY (start 4, gap 6) | opposite cross | 1 | -4.09 | -4.1 |
| A TODAY (start 4, gap 6) | profit lock: price already through | 1 | 3.41 | 3.4 |
| A TODAY (start 4, gap 6) | stop | 1 | -14.49 | -14.5 |
| A TODAY (start 4, gap 6) | trail stop | 5 | 4.61 | 23.1 |
| B start 3, gap 4 | opposite cross | 1 | -4.09 | -4.1 |
| B start 3, gap 4 | profit lock: price already through | 2 | 4.75 | 9.5 |
| B start 3, gap 4 | stop | 1 | -14.49 | -14.5 |
| B start 3, gap 4 | trail stop | 4 | 1.35 | 5.4 |
| C start 3, gap 3 | opposite cross | 1 | -4.09 | -4.1 |
| C start 3, gap 3 | profit lock: price already through | 1 | 3.41 | 3.4 |
| C start 3, gap 3 | stop | 1 | -14.49 | -14.5 |
| C start 3, gap 3 | trail stop | 5 | 2.16 | 10.8 |
| D start 5, gap 5 | opposite cross | 2 | -6.03 | -12.1 |
| D start 5, gap 5 | profit lock: price already through | 1 | 3.41 | 3.4 |
| D start 5, gap 5 | stop | 1 | -14.49 | -14.5 |
| D start 5, gap 5 | trail stop | 4 | 6.41 | 25.6 |

## Test B: 27 Oct-8 Dec, rough candle path

### Slippage 0.12

| Case | Trades | Win % | Avg $ | Total $ | Positive days | Worst day $ | Max drawdown $ | Total 95% range |
|---|---|---|---|---|---|---|---|---|
| A TODAY (start 4, gap 6) | 29 | 59 | 1.51 | 43.7 | 12/19 | -21.1 | 33.9 | -72 to 177 |
| B start 3, gap 4 | 29 | 59 | 0.03 | 0.9 | 13/19 | -21.1 | 31.6 | -86 to 88 |
| C start 3, gap 3 | 29 | 62 | 0.13 | 3.7 | 11/19 | -19.6 | 34.0 | -83 to 93 |
| D start 5, gap 5 | 29 | 62 | 0.62 | 18.0 | 13/19 | -26.9 | 27.4 | -82 to 114 |

### Slippage 0.3

| Case | Trades | Win % | Avg $ | Total $ | Positive days | Worst day $ | Max drawdown $ | Total 95% range |
|---|---|---|---|---|---|---|---|---|
| A TODAY (start 4, gap 6) | 29 | 59 | 1.40 | 40.5 | 12/19 | -21.5 | 34.3 | -76 to 174 |
| B start 3, gap 4 | 29 | 59 | -0.06 | -1.8 | 13/19 | -21.5 | 32.0 | -89 to 86 |
| C start 3, gap 3 | 29 | 62 | 0.03 | 1.0 | 11/19 | -19.6 | 34.3 | -85 to 90 |
| D start 5, gap 5 | 29 | 62 | 0.50 | 14.6 | 13/19 | -27.1 | 27.7 | -86 to 110 |

Exits (slippage 0.12):

| Case | Exit | Trades | Avg $ | Total $ |
|---|---|---|---|---|
| A TODAY (start 4, gap 6) | London open 07:00 UTC close | 1 | -3.35 | -3.3 |
| A TODAY (start 4, gap 6) | opposite cross | 6 | -7.50 | -45.0 |
| A TODAY (start 4, gap 6) | profit lock: price already through | 4 | 11.62 | 46.5 |
| A TODAY (start 4, gap 6) | stop | 1 | -15.59 | -15.6 |
| A TODAY (start 4, gap 6) | trail stop | 17 | 3.60 | 61.2 |
| B start 3, gap 4 | London open 07:00 UTC close | 1 | -3.35 | -3.3 |
| B start 3, gap 4 | opposite cross | 6 | -7.50 | -45.0 |
| B start 3, gap 4 | profit lock: price already through | 7 | 3.06 | 21.4 |
| B start 3, gap 4 | stop | 1 | -15.59 | -15.6 |
| B start 3, gap 4 | trail stop | 14 | 3.10 | 43.4 |
| C start 3, gap 3 | London open 07:00 UTC close | 1 | -3.35 | -3.3 |
| C start 3, gap 3 | opposite cross | 6 | -7.50 | -45.0 |
| C start 3, gap 3 | profit lock: price already through | 7 | 3.06 | 21.4 |
| C start 3, gap 3 | stop | 1 | -15.59 | -15.6 |
| C start 3, gap 3 | trail stop | 14 | 3.30 | 46.2 |
| D start 5, gap 5 | London open 07:00 UTC close | 1 | -3.35 | -3.3 |
| D start 5, gap 5 | opposite cross | 7 | -7.56 | -52.9 |
| D start 5, gap 5 | profit lock: price already through | 2 | 2.88 | 5.8 |
| D start 5, gap 5 | stop | 1 | -15.59 | -15.6 |
| D start 5, gap 5 | trail stop | 18 | 4.67 | 84.1 |

- B start 3, gap 4: **NOT BETTER** than today (rule fixed in PLAN.md)
- C start 3, gap 3: **NOT BETTER** than today (rule fixed in PLAN.md)
- D start 5, gap 5: **NOT BETTER** than today (rule fixed in PLAN.md)

Limits: few trades (see the 95% ranges); Test B uses an invented path inside candles; broker minimum stop distance and daily loss stop not simulated.