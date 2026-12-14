# Reel strategy: M5 EMA 22/55, London box, pivot targets (XAUUSD 0.01 lot)

## VERDICT (main version, main costs): FAIL

- At least 300 trades: 6263: **met**
- Net above $0 in 2015-2022 (-2206) and 2023-2026 (-923): **not met**
- Profit factor at least 1.20: 0.75: **not met**
- At least 9 of 12 years positive: 0 of 12: **not met**
- Net without the 10 best trades above $0: -3879: **not met**

Rules written first: `research/ema_pivot_reel/PLAN.md`. XM Standard M1 candles, 1 Jan 2015 to 24 Nov 2026.

## main costs: 2015-2022

| | MAIN: stop at the crossover level, next pivot | stop $0.50 (pencil gap), next pivot | stop at 10-candle high/low, next pivot | stop at the crossover level, second pivot |
|---|---|---|---|---|
| Trades | 4124 | 4127 | 4127 | 4228 |
| BUY / SELL | 2000 / 2124 | 2002 / 2125 | 2002 / 2125 | 2091 / 2137 |
| Win rate % | 30.1 | 14.2 | 39.5 | 20.3 |
| Win rate needed to break even % | 40.7 | 30.2 | 48.4 | 27.5 |
| Average win / loss $ | +3.01 / -2.06 | +2.42 / -1.05 | +3.06 / -2.87 | +5.56 / -2.10 |
| Gross before costs $ | -33 | -57 | -35 | -14 |
| Spread $ | -1452 | -1459 | -1445 | -1491 |
| Slippage $ | -721 | -775 | -694 | -822 |
| NET $ | -2206 | -2290 | -2174 | -2327 |
| Average per trade $ | -0.535 | -0.555 | -0.527 | -0.550 |
| 95% range of average $ | -0.623 to -0.446 | -0.605 to -0.505 | -0.640 to -0.412 | -0.672 to -0.423 |
| Profit factor | 0.63 | 0.38 | 0.70 | 0.67 |
| Largest fall, closed trades $ | 2206 | 2294 | 2175 | 2382 |
| Losses in a row | 19 | 58 | 12 | 36 |
| Best / worst trade $ | +46.90 / -16.43 | +28.92 / -4.61 | +46.90 / -23.55 | +49.01 / -16.68 |
| Net without 10 best trades $ | -2432 | -2433 | -2429 | -2663 |
| Profitable years | 0 of 8 | 0 of 8 | 0 of 8 | 0 of 8 |
| Profitable months | 13 of 96 | 4 of 96 | 14 of 96 | 19 of 96 |
| Planned risk / reward, middle $ | 2.02 / 4.05 | 1.04 / 4.05 | 3.63 / 4.05 | 2.03 / 11.81 |
| Holding time, middle minutes | 26 | 5 | 55 | 41 |
| Exits: target / stop / opposite cross / London end | 1039 / 2593 / 46 / 446 | 507 / 3482 / 30 / 108 | 1319 / 1188 / 889 / 731 | 237 / 2992 / 116 / 883 |
| Trades per trading day | 2.00 | 2.00 | 2.00 | 2.05 |
| Average / middle day $ | -1.069 / -0.59 | -1.109 / -1.10 | -1.053 / +0.00 | -1.127 / -1.49 |
| Profitable days % | 32.5 | 15.9 | 38.9 | 27.8 |
| Best / worst day $ | +39.12 / -49.59 | +28.92 / -21.29 | +39.12 / -60.85 | +49.01 / -49.59 |
| BUY net / SELL net $ | -1240 / -965 | -1104 / -1186 | -1174 / -1000 | -1345 / -982 |

## main costs: 2023-2026

| | MAIN: stop at the crossover level, next pivot | stop $0.50 (pencil gap), next pivot | stop at 10-candle high/low, next pivot | stop at the crossover level, second pivot |
|---|---|---|---|---|
| Trades | 2139 | 2139 | 2139 | 2133 |
| BUY / SELL | 1042 / 1097 | 1042 / 1097 | 1042 / 1097 | 1038 / 1095 |
| Win rate % | 32.9 | 10.2 | 41.9 | 20.9 |
| Win rate needed to break even % | 36.3 | 16.2 | 45.8 | 23.2 |
| Average win / loss $ | +7.89 / -4.50 | +5.41 / -1.04 | +8.05 / -6.79 | +14.93 / -4.50 |
| Gross before costs $ | +174 | +316 | -148 | +209 |
| Spread $ | -725 | -728 | -723 | -724 |
| Slippage $ | -372 | -409 | -359 | -417 |
| NET $ | -923 | -820 | -1229 | -932 |
| Average per trade $ | -0.432 | -0.383 | -0.575 | -0.437 |
| 95% range of average $ | -0.807 to -0.032 | -0.511 to -0.250 | -1.013 to -0.148 | -0.906 to +0.026 |
| Profit factor | 0.86 | 0.59 | 0.85 | 0.88 |
| Largest fall, closed trades $ | 930 | 843 | 1322 | 939 |
| Losses in a row | 14 | 95 | 11 | 28 |
| Best / worst trade $ | +173.58 / -46.31 | +47.78 / -1.26 | +173.58 / -62.93 | +261.28 / -46.31 |
| Net without 10 best trades $ | -1672 | -1115 | -1990 | -1999 |
| Profitable years | 0 of 4 | 0 of 4 | 0 of 4 | 0 of 4 |
| Profitable months | 14 of 47 | 8 of 47 | 15 of 47 | 18 of 47 |
| Planned risk / reward, middle $ | 3.79 / 9.17 | 1.01 / 9.17 | 7.84 / 9.17 | 3.78 / 27.06 |
| Holding time, middle minutes | 25 | 1 | 53 | 41 |
| Exits: target / stop / opposite cross / London end | 557 / 1337 / 24 / 221 | 192 / 1917 / 1 / 29 | 688 / 587 / 522 / 342 | 99 / 1542 / 54 / 438 |
| Trades per trading day | 2.13 | 2.13 | 2.13 | 2.12 |
| Average / middle day $ | -0.918 / +0.00 | -0.815 / -1.10 | -1.222 / +0.00 | -0.926 / -1.61 |
| Profitable days % | 37.0 | 14.4 | 42.9 | 30.9 |
| Best / worst day $ | +160.16 / -69.15 | +46.58 / -10.89 | +134.22 / -113.57 | +211.93 / -76.49 |
| BUY net / SELL net $ | -358 / -565 | -459 / -361 | -641 / -588 | -466 / -466 |

## main costs: All 2015-2026

| | MAIN: stop at the crossover level, next pivot | stop $0.50 (pencil gap), next pivot | stop at 10-candle high/low, next pivot | stop at the crossover level, second pivot |
|---|---|---|---|---|
| Trades | 6263 | 6266 | 6266 | 6361 |
| BUY / SELL | 3042 / 3221 | 3044 / 3222 | 3044 / 3222 | 3129 / 3232 |
| Win rate % | 31.1 | 12.8 | 40.3 | 20.5 |
| Win rate needed to break even % | 37.6 | 24.4 | 46.4 | 24.9 |
| Average win / loss $ | +4.77 / -2.87 | +3.23 / -1.05 | +4.83 / -4.17 | +8.76 / -2.90 |
| Gross before costs $ | +140 | +259 | -183 | +195 |
| Spread $ | -2176 | -2186 | -2168 | -2215 |
| Slippage $ | -1093 | -1183 | -1052 | -1239 |
| NET $ | -3129 | -3110 | -3403 | -3258 |
| Average per trade $ | -0.500 | -0.496 | -0.543 | -0.512 |
| 95% range of average $ | -0.642 to -0.354 | -0.553 to -0.438 | -0.711 to -0.378 | -0.685 to -0.334 |
| Profit factor | 0.75 | 0.46 | 0.78 | 0.78 |
| Largest fall, closed trades $ | 3136 | 3126 | 3492 | 3271 |
| Losses in a row | 19 | 95 | 12 | 36 |
| Best / worst trade $ | +173.58 / -46.31 | +47.78 / -4.61 | +173.58 / -62.93 | +261.28 / -46.31 |
| Net without 10 best trades $ | -3879 | -3415 | -4164 | -4326 |
| Profitable years | 0 of 12 | 0 of 12 | 0 of 12 | 0 of 12 |
| Profitable months | 27 of 143 | 12 of 143 | 29 of 143 | 37 of 143 |
| Planned risk / reward, middle $ | 2.37 / 5.12 | 1.03 / 5.12 | 4.48 / 5.12 | 2.36 / 14.76 |
| Holding time, middle minutes | 25 | 3 | 54 | 41 |
| Exits: target / stop / opposite cross / London end | 1596 / 3930 / 70 / 667 | 699 / 5399 / 31 / 137 | 2007 / 1775 / 1411 / 1073 | 336 / 4534 / 170 / 1321 |
| Trades per trading day | 2.04 | 2.04 | 2.04 | 2.07 |
| Average / middle day $ | -1.019 / -0.27 | -1.013 / -1.10 | -1.109 / +0.00 | -1.061 / -1.52 |
| Profitable days % | 34.0 | 15.4 | 40.2 | 28.8 |
| Best / worst day $ | +160.16 / -69.15 | +46.58 / -21.29 | +134.22 / -113.57 | +211.93 / -76.49 |
| BUY net / SELL net $ | -1598 / -1531 | -1563 / -1547 | -1816 / -1588 | -1811 / -1448 |

## cheaper costs: 2015-2022

| | MAIN: stop at the crossover level, next pivot | stop $0.50 (pencil gap), next pivot | stop at 10-candle high/low, next pivot | stop at the crossover level, second pivot |
|---|---|---|---|---|
| Trades | 4200 | 4203 | 4203 | 4228 |
| BUY / SELL | 2048 / 2152 | 2050 / 2153 | 2050 / 2153 | 2091 / 2137 |
| Win rate % | 32.0 | 15.4 | 41.9 | 21.7 |
| Win rate needed to break even % | 37.8 | 24.2 | 46.6 | 25.2 |
| Average win / loss $ | +2.94 / -1.79 | +2.36 / -0.76 | +3.01 / -2.63 | +5.47 / -1.84 |
| Gross before costs $ | -53 | -67 | -41 | +16 |
| Spread $ | -1092 | -1093 | -1093 | -1099 |
| Slippage $ | -0 | -0 | -0 | -0 |
| NET $ | -1145 | -1159 | -1133 | -1083 |
| Average per trade $ | -0.273 | -0.276 | -0.270 | -0.256 |
| 95% range of average $ | -0.355 to -0.189 | -0.319 to -0.231 | -0.376 to -0.162 | -0.376 to -0.129 |
| Profit factor | 0.78 | 0.57 | 0.82 | 0.82 |
| Largest fall, closed trades $ | 1186 | 1172 | 1225 | 1251 |
| Losses in a row | 19 | 54 | 11 | 29 |
| Best / worst trade $ | +47.00 / -14.86 | +29.18 / -0.89 | +47.00 / -23.27 | +49.11 / -16.41 |
| Net without 10 best trades $ | -1374 | -1305 | -1390 | -1422 |
| Profitable years | 0 of 8 | 0 of 8 | 1 of 8 | 1 of 8 |
| Profitable months | 21 of 96 | 11 of 96 | 29 of 96 | 26 of 96 |
| Planned risk / reward, middle $ | 1.73 / 4.12 | 0.76 / 4.12 | 3.35 / 4.12 | 1.73 / 11.95 |
| Holding time, middle minutes | 25 | 5 | 52 | 42 |
| Exits: target / stop / opposite cross / London end | 1104 / 2602 / 47 / 447 | 552 / 3514 / 28 / 109 | 1388 / 1200 / 882 / 733 | 244 / 2990 / 116 / 878 |
| Trades per trading day | 2.03 | 2.04 | 2.04 | 2.05 |
| Average / middle day $ | -0.555 / -0.02 | -0.562 / -0.76 | -0.549 / +0.00 | -0.525 / -1.00 |
| Profitable days % | 36.4 | 18.4 | 42.9 | 30.2 |
| Best / worst day $ | +39.62 / -34.66 | +29.18 / -6.84 | +39.62 / -37.15 | +49.11 / -36.58 |
| BUY net / SELL net $ | -719 / -426 | -555 / -604 | -671 / -462 | -739 / -345 |

## cheaper costs: 2023-2026

| | MAIN: stop at the crossover level, next pivot | stop $0.50 (pencil gap), next pivot | stop at 10-candle high/low, next pivot | stop at the crossover level, second pivot |
|---|---|---|---|---|
| Trades | 2152 | 2152 | 2152 | 2133 |
| BUY / SELL | 1049 / 1103 | 1049 / 1103 | 1049 / 1103 | 1038 / 1095 |
| Win rate % | 33.5 | 10.5 | 42.6 | 21.5 |
| Win rate needed to break even % | 35.0 | 12.3 | 44.9 | 22.4 |
| Average win / loss $ | +7.87 / -4.23 | +5.41 / -0.76 | +8.05 / -6.56 | +14.76 / -4.25 |
| Gross before costs $ | +173 | +312 | -155 | +197 |
| Spread $ | -560 | -560 | -560 | -555 |
| Slippage $ | -0 | -0 | -0 | -0 |
| NET $ | -387 | -247 | -715 | -358 |
| Average per trade $ | -0.180 | -0.115 | -0.332 | -0.168 |
| 95% range of average $ | -0.556 to +0.233 | -0.232 to +0.012 | -0.769 to +0.104 | -0.632 to +0.297 |
| Profit factor | 0.94 | 0.83 | 0.91 | 0.95 |
| Largest fall, closed trades $ | 451 | 287 | 820 | 605 |
| Losses in a row | 14 | 95 | 11 | 27 |
| Best / worst trade $ | +173.68 / -45.84 | +48.22 / -0.94 | +173.68 / -62.48 | +261.38 / -45.84 |
| Net without 10 best trades $ | -1138 | -544 | -1478 | -1428 |
| Profitable years | 1 of 4 | 1 of 4 | 0 of 4 | 1 of 4 |
| Profitable months | 17 of 47 | 15 of 47 | 18 of 47 | 20 of 47 |
| Planned risk / reward, middle $ | 3.54 / 9.28 | 0.76 / 9.28 | 7.56 / 9.28 | 3.52 / 27.19 |
| Holding time, middle minutes | 25 | 1 | 52 | 41 |
| Exits: target / stop / opposite cross / London end | 569 / 1338 / 24 / 221 | 198 / 1925 / 1 / 28 | 701 / 590 / 519 / 342 | 99 / 1543 / 54 / 437 |
| Trades per trading day | 2.14 | 2.14 | 2.14 | 2.12 |
| Average / middle day $ | -0.384 / +0.00 | -0.246 / -0.76 | -0.711 / +0.00 | -0.356 / -1.25 |
| Profitable days % | 38.9 | 15.3 | 44.9 | 31.7 |
| Best / worst day $ | +161.50 / -67.08 | +47.46 / -7.60 | +134.63 / -111.52 | +213.54 / -74.24 |
| BUY net / SELL net $ | -107 / -280 | -178 / -69 | -405 / -310 | -178 / -180 |

## cheaper costs: All 2015-2026

| | MAIN: stop at the crossover level, next pivot | stop $0.50 (pencil gap), next pivot | stop at 10-candle high/low, next pivot | stop at the crossover level, second pivot |
|---|---|---|---|---|
| Trades | 6352 | 6355 | 6355 | 6361 |
| BUY / SELL | 3097 / 3255 | 3099 / 3256 | 3099 / 3256 | 3129 / 3232 |
| Win rate % | 32.5 | 13.7 | 42.1 | 21.6 |
| Win rate needed to break even % | 35.9 | 19.4 | 45.5 | 23.6 |
| Average win / loss $ | +4.66 / -2.61 | +3.15 / -0.76 | +4.74 / -3.95 | +8.57 / -2.65 |
| Gross before costs $ | +120 | +246 | -196 | +213 |
| Spread $ | -1652 | -1652 | -1652 | -1654 |
| Slippage $ | -0 | -0 | -0 | -0 |
| NET $ | -1532 | -1406 | -1848 | -1441 |
| Average per trade $ | -0.241 | -0.221 | -0.291 | -0.227 |
| 95% range of average $ | -0.381 to -0.095 | -0.272 to -0.167 | -0.456 to -0.128 | -0.399 to -0.049 |
| Profit factor | 0.86 | 0.66 | 0.87 | 0.89 |
| Largest fall, closed trades $ | 1561 | 1437 | 1966 | 1514 |
| Losses in a row | 19 | 95 | 11 | 29 |
| Best / worst trade $ | +173.68 / -45.84 | +48.22 / -0.94 | +173.68 / -62.48 | +261.38 / -45.84 |
| Net without 10 best trades $ | -2285 | -1713 | -2611 | -2511 |
| Profitable years | 1 of 12 | 1 of 12 | 1 of 12 | 2 of 12 |
| Profitable months | 38 of 143 | 26 of 143 | 47 of 143 | 46 of 143 |
| Planned risk / reward, middle $ | 2.10 / 5.15 | 0.76 / 5.15 | 4.20 / 5.15 | 2.09 / 14.90 |
| Holding time, middle minutes | 25 | 3 | 52 | 41 |
| Exits: target / stop / opposite cross / London end | 1673 / 3940 / 71 / 668 | 750 / 5439 / 29 / 137 | 2089 / 1790 / 1401 / 1075 | 343 / 4533 / 170 / 1315 |
| Trades per trading day | 2.07 | 2.07 | 2.07 | 2.07 |
| Average / middle day $ | -0.499 / +0.00 | -0.458 / -0.76 | -0.602 / +0.00 | -0.469 / -1.04 |
| Profitable days % | 37.2 | 17.4 | 43.6 | 30.7 |
| Best / worst day $ | +161.50 / -67.08 | +47.46 / -7.60 | +134.63 / -111.52 | +213.54 / -74.24 |
| BUY net / SELL net $ | -826 / -706 | -734 / -673 | -1076 / -772 | -917 / -524 |

## no costs: 2015-2022

| | MAIN: stop at the crossover level, next pivot | stop $0.50 (pencil gap), next pivot | stop at 10-candle high/low, next pivot | stop at the crossover level, second pivot |
|---|---|---|---|---|
| Trades | 4273 | 4277 | 4277 | 4228 |
| BUY / SELL | 2121 / 2152 | 2124 / 2153 | 2124 / 2153 | 2091 / 2137 |
| Win rate % | 34.9 | 17.9 | 45.0 | 23.0 |
| Win rate needed to break even % | 35.2 | 18.5 | 45.2 | 23.0 |
| Average win / loss $ | +2.86 / -1.55 | +2.20 / -0.50 | +2.95 / -2.43 | +5.39 / -1.61 |
| Gross before costs $ | -59 | -68 | -55 | +5 |
| Spread $ | -0 | -0 | -0 | -0 |
| Slippage $ | -0 | -0 | -0 | -0 |
| NET $ | -59 | -68 | -55 | +5 |
| Average per trade $ | -0.014 | -0.016 | -0.013 | +0.001 |
| 95% range of average $ | -0.096 to +0.070 | -0.057 to +0.028 | -0.119 to +0.095 | -0.118 to +0.128 |
| Profit factor | 0.99 | 0.96 | 0.99 | 1.00 |
| Largest fall, closed trades $ | 252 | 179 | 315 | 342 |
| Losses in a row | 16 | 47 | 11 | 22 |
| Best / worst trade $ | +47.00 / -14.60 | +29.44 / -0.63 | +47.00 / -23.01 | +49.11 / -16.15 |
| Net without 10 best trades $ | -289 | -215 | -314 | -337 |
| Profitable years | 4 of 8 | 3 of 8 | 3 of 8 | 4 of 8 |
| Profitable months | 50 of 96 | 40 of 96 | 51 of 96 | 40 of 96 |
| Planned risk / reward, middle $ | 1.48 / 4.16 | 0.50 / 4.16 | 3.10 / 4.16 | 1.47 / 12.08 |
| Holding time, middle minutes | 23 | 4 | 50 | 41 |
| Exits: target / stop / opposite cross / London end | 1217 / 2575 / 46 / 435 | 656 / 3489 / 27 / 105 | 1512 / 1181 / 867 / 717 | 252 / 2989 / 116 / 871 |
| Trades per trading day | 2.07 | 2.07 | 2.07 | 2.05 |
| Average / middle day $ | -0.029 / +0.00 | -0.033 / -0.50 | -0.027 / +0.00 | +0.003 / -0.53 |
| Profitable days % | 41.0 | 23.1 | 47.1 | 32.7 |
| Best / worst day $ | +39.88 / -32.58 | +29.44 / -4.50 | +39.88 / -35.59 | +49.11 / -35.54 |
| BUY net / SELL net $ | -184 / +125 | -23 / -44 | -135 / +80 | -195 / +200 |

## no costs: 2023-2026

| | MAIN: stop at the crossover level, next pivot | stop $0.50 (pencil gap), next pivot | stop at 10-candle high/low, next pivot | stop at the crossover level, second pivot |
|---|---|---|---|---|
| Trades | 2165 | 2165 | 2165 | 2133 |
| BUY / SELL | 1062 / 1103 | 1062 / 1103 | 1062 / 1103 | 1038 / 1095 |
| Win rate % | 35.0 | 11.2 | 44.3 | 22.3 |
| Win rate needed to break even % | 34.3 | 8.8 | 44.8 | 21.8 |
| Average win / loss $ | +7.69 / -4.02 | +5.19 / -0.50 | +7.90 / -6.42 | +14.47 / -4.03 |
| Gross before costs $ | +172 | +299 | -159 | +187 |
| Spread $ | -0 | -0 | -0 | -0 |
| Slippage $ | -0 | -0 | -0 | -0 |
| NET $ | +172 | +299 | -159 | +187 |
| Average per trade $ | +0.080 | +0.138 | -0.073 | +0.087 |
| 95% range of average $ | -0.292 to +0.486 | +0.023 to +0.263 | -0.510 to +0.357 | -0.377 to +0.552 |
| Profit factor | 1.03 | 1.31 | 0.98 | 1.03 |
| Largest fall, closed trades $ | 359 | 116 | 628 | 514 |
| Losses in a row | 14 | 95 | 11 | 27 |
| Best / worst trade $ | +173.68 / -45.58 | +48.48 / -0.68 | +173.68 / -62.22 | +261.38 / -45.58 |
| Net without 10 best trades $ | -580 | +1 | -924 | -885 |
| Profitable years | 2 of 4 | 3 of 4 | 3 of 4 | 3 of 4 |
| Profitable months | 23 of 47 | 27 of 47 | 21 of 47 | 23 of 47 |
| Planned risk / reward, middle $ | 3.27 / 9.29 | 0.50 / 9.29 | 7.26 / 9.29 | 3.26 / 27.43 |
| Holding time, middle minutes | 24 | 1 | 50 | 41 |
| Exits: target / stop / opposite cross / London end | 594 / 1327 / 23 / 221 | 215 / 1921 / 1 / 28 | 729 / 584 / 513 / 339 | 100 / 1543 / 54 / 436 |
| Trades per trading day | 2.15 | 2.15 | 2.15 | 2.12 |
| Average / middle day $ | +0.171 / +0.00 | +0.297 / -0.50 | -0.158 / +0.00 | +0.185 / -0.72 |
| Profitable days % | 42.1 | 18.9 | 47.3 | 33.1 |
| Best / worst day $ | +162.28 / -65.52 | +47.98 / -5.00 | +134.89 / -109.96 | +214.58 / -72.68 |
| BUY net / SELL net $ | +168 / +5 | +94 / +206 | -131 / -28 | +92 / +95 |

## no costs: All 2015-2026

| | MAIN: stop at the crossover level, next pivot | stop $0.50 (pencil gap), next pivot | stop at 10-candle high/low, next pivot | stop at the crossover level, second pivot |
|---|---|---|---|---|
| Trades | 6438 | 6442 | 6442 | 6361 |
| BUY / SELL | 3183 / 3255 | 3186 / 3256 | 3186 / 3256 | 3129 / 3232 |
| Win rate % | 34.9 | 15.6 | 44.8 | 22.8 |
| Win rate needed to break even % | 34.7 | 14.6 | 45.2 | 22.5 |
| Average win / loss $ | +4.49 / -2.38 | +2.92 / -0.50 | +4.59 / -3.78 | +8.37 / -2.43 |
| Gross before costs $ | +113 | +232 | -214 | +192 |
| Spread $ | -0 | -0 | -0 | -0 |
| Slippage $ | -0 | -0 | -0 | -0 |
| NET $ | +113 | +232 | -214 | +192 |
| Average per trade $ | +0.018 | +0.036 | -0.033 | +0.030 |
| 95% range of average $ | -0.121 to +0.161 | -0.014 to +0.089 | -0.196 to +0.127 | -0.142 to +0.207 |
| Profit factor | 1.01 | 1.09 | 0.98 | 1.02 |
| Largest fall, closed trades $ | 359 | 179 | 628 | 514 |
| Losses in a row | 16 | 95 | 11 | 27 |
| Best / worst trade $ | +173.68 / -45.58 | +48.48 / -0.68 | +173.68 / -62.22 | +261.38 / -45.58 |
| Net without 10 best trades $ | -641 | -77 | -979 | -880 |
| Profitable years | 6 of 12 | 6 of 12 | 6 of 12 | 7 of 12 |
| Profitable months | 73 of 143 | 67 of 143 | 72 of 143 | 63 of 143 |
| Planned risk / reward, middle $ | 1.84 / 5.16 | 0.50 / 5.16 | 3.94 / 5.16 | 1.83 / 14.99 |
| Holding time, middle minutes | 24 | 3 | 50 | 41 |
| Exits: target / stop / opposite cross / London end | 1811 / 3902 / 69 / 656 | 871 / 5410 / 28 / 133 | 2241 / 1765 / 1380 / 1056 | 352 / 4532 / 170 / 1307 |
| Trades per trading day | 2.10 | 2.10 | 2.10 | 2.07 |
| Average / middle day $ | +0.037 / +0.00 | +0.075 / -0.50 | -0.070 / +0.00 | +0.063 / -0.58 |
| Profitable days % | 41.4 | 21.7 | 47.2 | 32.8 |
| Best / worst day $ | +162.28 / -65.52 | +47.98 / -5.00 | +134.89 / -109.96 | +214.58 / -72.68 |
| BUY net / SELL net $ | -17 / +130 | +70 / +161 | -266 / +52 | -103 / +295 |

## Net by year, main costs ($)

| year | MAIN: stop at the crossover level, next pivot | stop $0.50 (pencil gap), next pivot | stop at 10-candle high/low, next pivot | stop at the crossover level, second pivot | main version trades |
|---|---|---|---|---|---|
| 2015 | -285 | -244 | -280 | -274 | 514 |
| 2016 | -351 | -280 | -344 | -439 | 510 |
| 2017 | -271 | -320 | -325 | -337 | 495 |
| 2018 | -184 | -197 | -190 | -214 | 447 |
| 2019 | -213 | -281 | -178 | -231 | 519 |
| 2020 | -469 | -389 | -423 | -508 | 574 |
| 2021 | -315 | -331 | -363 | -293 | 542 |
| 2022 | -119 | -249 | -72 | -32 | 523 |
| 2023 | -154 | -212 | -212 | -268 | 560 |
| 2024 | -334 | -130 | -231 | -257 | 537 |
| 2025 | -80 | -101 | -234 | -69 | 543 |
| 2026 | -355 | -377 | -553 | -338 | 499 |

## Setups not traded (main costs)

| | MAIN: stop at the crossover level, next pivot | stop $0.50 (pencil gap), next pivot | stop at 10-candle high/low, next pivot | stop at the crossover level, second pivot |
|---|---|---|---|---|
| crosses in the London window | 6458 | 6458 | 6458 | 6458 |
| target would not give a profit after costs | 175 | 176 | 176 | - |
| no pivot level beyond the price | 16 | 16 | 16 | 93 |
| stop already reached at entry | 4 | - | - | 4 |
| trades | 6263 | 6266 | 6266 | 6361 |

## Limits

- M1 candles with one recorded spread; inside a minute the order is unknown, so the stop is counted first. With very tight stops this matters a lot.
- XM Standard prices; the reel used OANDA on TradingView. The 2023-2026 spread on this account was mostly $0.30 to $0.55.
- Both periods were studied before by other tests. Four versions are shown; only the main one decides the verdict. No news filter; no demo orders.

## Checks (added after the run)
- Independent rebuild of the whole main-version trade list with separate code (main costs): 6,263 saved, 6,263 rebuilt, 0 missing, 0 extra, 0 differences in times, stop, target or net. One trade differs only in the exit label ("opposite cross" or "London end" at the 16:00 boundary), with the same exit and result. The other versions were not separately rebuilt.
- The data-cut check inside backtest.py found no look-ahead in crosses or pivots.
- The first run stopped while printing a heading (script text fault) after saving its files; after fixing only the heading, the rerun gave the same 25,156 trade rows.
- The owner's example (14 Feb 2025) appears in the main version: SELL 2930.81, stop 2934.75, target pivot P 2919.38, reached, +$11.43.
