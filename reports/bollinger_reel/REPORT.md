# Bollinger Bands reel

Rules and pass rule: research/bollinger_reel/PLAN.md (written before this run). 0.01 lot, costs included.

## Part 1: does a squeeze come before a bigger move? (M15, next 4 hours)

Next-16-candle range divided by the normal (median) ATR. Higher = bigger move.

| Period | All candles: avg range | Squeeze candles: avg range | Ratio | Squeezes | After a squeeze: 2-ATR move UP | 2-ATR move DOWN |
|---|---|---|---|---|---|---|
| 2015-19 | 4.77 | 4.00 | 0.84 | 2880 | 35% | 40% |
| 2020-22 | 4.61 | 3.46 | 0.75 | 1779 | 33% | 33% |

## Part 2: trades on M15

Recent = 04 Sep to 11 Dec 2026.

| Version | 2015-22 trades | Win % | Net $ | PF | Years + | Typical stop $ | 2015-19 net | 2020-22 net | Recent trades | Recent net $ | Recent PF | WORKS? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| S. Squeeze breakout (close outside + volume) | 1382 | 26 | -706 | 0.66 | 0 of 8 | 1.89 | -358 | -348 | 45 | +78 | 1.24 | no |
| T. Trend: pullback to the middle line | 2236 | 43 | -1048 | 0.79 | 0 of 8 | 3.68 | -603 | -445 | 74 | -216 | 0.75 | no |
| R. Sideways: sell upper / buy lower band | 5691 | 46 | -2541 | 0.64 | 0 of 8 | 1.85 | -1386 | -1155 | 169 | +114 | 1.16 | no |

## Part 2: trades on M5

Recent = 04 Sep to 11 Dec 2026.

| Version | 2015-22 trades | Win % | Net $ | PF | Years + | Typical stop $ | 2015-19 net | 2020-22 net | Recent trades | Recent net $ | Recent PF | WORKS? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| S. Squeeze breakout (close outside + volume) | 3534 | 22 | -1636 | 0.52 | 0 of 8 | 1.03 | -883 | -753 | 97 | +37 | 1.09 | (check only) |
| T. Trend: pullback to the middle line | 5484 | 40 | -2792 | 0.68 | 0 of 8 | 2.01 | -1462 | -1330 | 175 | -342 | 0.73 | (check only) |
| R. Sideways: sell upper / buy lower band | 15149 | 41 | -6463 | 0.51 | 0 of 8 | 1.02 | -3757 | -2705 | 502 | -298 | 0.81 | (check only) |

## Net $ by year (M15)

| Version | 2015 | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 |
|---|---|---|---|---|---|---|---|---|
| S | -69 | -61 | -71 | -45 | -111 | -133 | -126 | -90 |
| T | -118 | -80 | -145 | -70 | -190 | -248 | -68 | -129 |
| R | -354 | -283 | -308 | -238 | -203 | -299 | -364 | -493 |

## Exits (M15, 2015-22)

- S: close beyond middle 701, stop 659, day end 22
- T: stop 1071, target 748, day end 417
- R: stop 2945, target 2548, day end 198
