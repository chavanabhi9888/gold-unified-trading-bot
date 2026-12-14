# Break of yesterday's high / low

Rules and pass rule: research/liquidity_breaks/PLAN.md (written before this run).

Recent: 16 Jul to 11 Dec 2026. k = 0.25 x daily ATR. Window 60 minutes after the break candle.

## Part 1: after a break, does price continue or come back?

| Group | Breaks | Continue | Return | Unclear | Neither | Continue share | p-value vs 50% |
|---|---|---|---|---|---|---|---|
| **2015-22, all breaks** | 1874 | 350 | 212 | 0 | 1312 | 62% | <0.001 |
| **Recent, all breaks** | 93 | 15 | 11 | 0 | 67 | 58% | 0.433 |
| 2015-22: high break (up) | 962 | 166 | 90 | 0 | 706 | 65% | <0.001 |
| 2015-22: low break (down) | 912 | 184 | 122 | 0 | 606 | 60% | <0.001 |
| 2015-22: Asia | 848 | 88 | 45 | 0 | 715 | 66% | <0.001 |
| 2015-22: London | 471 | 73 | 40 | 0 | 358 | 65% | 0.002 |
| 2015-22: New York | 555 | 189 | 127 | 0 | 239 | 60% | <0.001 |
| 2015-22: level near round $50 | 144 | 36 | 10 | 0 | 98 | 78% | <0.001 |
| 2015-22: level not near round | 1730 | 314 | 202 | 0 | 1214 | 61% | <0.001 |
| 2015-22: news day | 406 | 101 | 64 | 0 | 241 | 61% | 0.004 |
| 2015-22: no news | 1468 | 249 | 148 | 0 | 1071 | 63% | <0.001 |
| 2015-22: break candle closed beyond | 1057 | 267 | 86 | 0 | 704 | 76% | <0.001 |
| 2015-22: break candle closed back inside | 817 | 83 | 126 | 0 | 608 | 40% | 0.003 |
| Recent: high break (up) | 41 | 7 | 5 | 0 | 29 | 58% | 0.564 |
| Recent: low break (down) | 52 | 8 | 6 | 0 | 38 | 57% | 0.593 |
| Recent: Asia | 55 | 11 | 2 | 0 | 42 | 85% | 0.013 |
| Recent: London | 12 | 1 | 1 | 0 | 10 | 50% | 1.000 |
| Recent: New York | 26 | 3 | 8 | 0 | 15 | 27% | 0.132 |
| Recent: level near round $50 | 35 | 7 | 2 | 0 | 26 | 78% | 0.096 |
| Recent: level not near round | 58 | 8 | 9 | 0 | 41 | 47% | 0.808 |
| Recent: news day | 19 | 3 | 3 | 0 | 13 | 50% | 1.000 |
| Recent: no news | 74 | 12 | 8 | 0 | 54 | 60% | 0.371 |
| Recent: break candle closed beyond | 40 | 11 | 3 | 0 | 26 | 79% | 0.033 |
| Recent: break candle closed back inside | 53 | 4 | 8 | 0 | 41 | 33% | 0.248 |

### Continue share by year (2015-22)

| 2015 | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 |
|---|---|---|---|---|---|---|---|
| 65% | 67% | 64% | 56% | 64% | 73% | 50% | 60% |

## Part 2: trade the break (enter after a 5m close beyond, stop 0.25 daily ATR back inside, target 1.5x)

| Period | Trades | Win % | Net $ | Profit factor | Years positive | Typical stop $ |
|---|---|---|---|---|---|---|
| 2015-22 | 1738 | 39 | -1053 | 0.82 | 0 of 8 | 5.62 |
| Recent | 88 | 42 | -144 | 0.89 | - | 26.52 |

Net $ by year: 2015 -88, 2016 -69, 2017 -94, 2018 -189, 2019 -74, 2020 -208, 2021 -268, 2022 -64

Exits 2015-22: stop 895, all targets 468, day end 375; recent: stop 44, all targets 23, day end 21

**PASSES the plan's rule: NO**
