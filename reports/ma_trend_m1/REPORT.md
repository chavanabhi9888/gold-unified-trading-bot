# Owner's MA 9/21 M1 strategy (sideways filter, trailing stop, 1:2): 2015-2022

## VERDICT (main version, main costs): FAIL

- At least 300 trades: 22,275: **met**
- Net above $0: -13,605: **not met**
- Profit factor at least 1.20: 0.47: **not met**
- At least 6 of 8 years positive: 0 of 8: **not met**
- Net without the 10 best trades above $0: -13,881: **not met**

Rules written first: `research/ma_trend_m1/PLAN.md`. No 2023-2026 data was loaded. Dollars at 0.01 lot.

## main: SMA

| | sideways filter, trail (MT5 style) | sideways filter, trail along the 21 line | sideways filter, no trail | no filter, trail (MT5 style) | no filter, trail along the 21 line | no filter, no trail |
|---|---|---|---|---|---|---|
| Trades | 22275 | 31938 | 13241 | 46240 | 151054 | 20420 |
| BUY / SELL | 11217 / 11058 | 16038 / 15900 | 6729 / 6512 | 23629 / 22611 | 75590 / 75464 | 10205 / 10215 |
| Trades per day | 10.8 | 15.5 | 6.4 | 22.4 | 73.2 | 9.9 |
| Win rate % | 23.9 | 15.2 | 22.6 | 23.9 | 11.3 | 22.9 |
| Win rate needed % | 40.0 | 40.1 | 30.2 | 39.1 | 38.2 | 29.9 |
| Average win $ | 2.28 | 1.42 | 5.17 | 2.29 | 1.32 | 5.09 |
| Average loss $ | -1.52 | -0.95 | -2.24 | -1.47 | -0.82 | -2.17 |
| Gross before costs $ | -1195 | -713 | -317 | -675 | 21 | 637 |
| Spread $ | -8131 | -11797 | -4814 | -16893 | -56827 | -7378 |
| Slippage $ | -4279 | -6313 | -2349 | -8864 | -29918 | -3616 |
| NET $ | -13605 | -18824 | -7480 | -26432 | -86725 | -10356 |
| Average per trade $ | -0.611 | -0.589 | -0.565 | -0.572 | -0.574 | -0.507 |
| Profit factor | 0.47 | 0.27 | 0.67 | 0.49 | 0.21 | 0.7 |
| Largest fall $ | 13608 | 18827 | 7483 | 26432 | 86725 | 10383 |
| Losses in a row | 37 | 77 | 37 | 36 | 188 | 50 |
| Best trade $ | 40.86 | 18.0 | 46.3 | 40.92 | 26.86 | 40.92 |
| Worst trade $ | -28.44 | -13.94 | -28.44 | -28.44 | -36.67 | -31.9 |
| Net without 10 best $ | -13881 | -18970 | -7830 | -26724 | -86908 | -10681 |
| Profitable years | 0 of 8 | 0 of 8 | 0 of 8 | 0 of 8 | 0 of 8 | 0 of 8 |
| Profitable months | 0 of 96 | 0 of 96 | 4 of 96 | 0 of 96 | 0 of 96 | 6 of 96 |
| Middle planned risk $ | 1.76 | 1.64 | 1.82 | 1.74 | 1.4 | 1.8 |
| Middle holding minutes | 29 | 10 | 46 | 25 | 5 | 39 |
| Reached 2R target % | 7.9 | 2.3 | 22.6 | 8.3 | 1.9 | 22.9 |
| Trailed stop % | 60.5 | 95.8 | 0.0 | 60.3 | 95.1 | 0.0 |
| First stop % | 31.6 | 1.9 | 77.4 | 31.4 | 2.9 | 77.1 |
| Average day $ | -6.59 | -9.12 | -3.62 | -12.81 | -42.02 | -5.02 |
| Profitable days % | 17.5 | 4.6 | 30.2 | 12.3 | 0.3 | 28.7 |
| Worst day $ | -54 | -43 | -74 | -211 | -296 | -116 |
| BUY net $ | -6645 | -9283 | -3779 | -13583 | -43342 | -5277 |
| SELL net $ | -6960 | -9540 | -3701 | -12849 | -43383 | -5080 |

## main: EMA

| | sideways filter, trail (MT5 style) | sideways filter, trail along the 21 line | sideways filter, no trail | no filter, trail (MT5 style) | no filter, trail along the 21 line | no filter, no trail |
|---|---|---|---|---|---|---|
| Trades | 22420 | 33062 | 13089 | 38536 | 127405 | 17765 |
| BUY / SELL | 11132 / 11288 | 16444 / 16618 | 6456 / 6633 | 19988 / 18548 | 63569 / 63836 | 8881 / 8884 |
| Trades per day | 10.9 | 16.0 | 6.3 | 18.7 | 61.7 | 8.6 |
| Win rate % | 24.5 | 13.7 | 23.2 | 24.9 | 10.5 | 23.4 |
| Win rate needed % | 40.0 | 39.2 | 30.4 | 39.8 | 38.1 | 30.7 |
| Average win $ | 2.33 | 1.42 | 5.23 | 2.34 | 1.3 | 5.15 |
| Average loss $ | -1.56 | -0.91 | -2.28 | -1.55 | -0.8 | -2.28 |
| Gross before costs $ | -1049 | -842 | 9 | -799 | -876 | -26 |
| Spread $ | -8235 | -12299 | -4740 | -14111 | -47852 | -6406 |
| Slippage $ | -4299 | -6547 | -2314 | -7376 | -25251 | -3137 |
| NET $ | -13584 | -19688 | -7045 | -22286 | -73979 | -9570 |
| Average per trade $ | -0.606 | -0.595 | -0.538 | -0.578 | -0.581 | -0.539 |
| Profit factor | 0.49 | 0.25 | 0.69 | 0.5 | 0.19 | 0.69 |
| Largest fall $ | 13597 | 19691 | 7051 | 22297 | 73979 | 9593 |
| Losses in a row | 34 | 110 | 30 | 53 | 128 | 35 |
| Best trade $ | 57.68 | 24.58 | 57.68 | 54.12 | 24.35 | 54.12 |
| Worst trade $ | -23.25 | -12.81 | -25.97 | -23.25 | -18.94 | -25.97 |
| Net without 10 best $ | -13903 | -19855 | -7412 | -22628 | -74155 | -9934 |
| Profitable years | 0 of 8 | 0 of 8 | 0 of 8 | 0 of 8 | 0 of 8 | 0 of 8 |
| Profitable months | 0 of 96 | 0 of 96 | 8 of 96 | 0 of 96 | 0 of 96 | 4 of 96 |
| Middle planned risk $ | 1.81 | 1.67 | 1.88 | 1.84 | 1.45 | 1.89 |
| Middle holding minutes | 31 | 8 | 51 | 29 | 5 | 48 |
| Reached 2R target % | 8.2 | 2.0 | 23.2 | 8.6 | 1.8 | 23.4 |
| Trailed stop % | 61.0 | 97.3 | 0.0 | 62.4 | 97.3 | 0.0 |
| First stop % | 30.8 | 0.7 | 76.8 | 29.0 | 0.8 | 76.6 |
| Average day $ | -6.58 | -9.54 | -3.41 | -10.8 | -35.84 | -4.64 |
| Profitable days % | 18.1 | 3.9 | 29.1 | 13.8 | 0.3 | 29.1 |
| Worst day $ | -65 | -54 | -55 | -202 | -278 | -129 |
| BUY net $ | -6578 | -9619 | -3362 | -11708 | -36752 | -4760 |
| SELL net $ | -7005 | -10068 | -3683 | -10578 | -37227 | -4810 |

## cheaper: SMA

| | sideways filter, trail (MT5 style) | sideways filter, trail along the 21 line | sideways filter, no trail | no filter, trail (MT5 style) | no filter, trail along the 21 line | no filter, no trail |
|---|---|---|---|---|---|---|
| Trades | 24053 | 31943 | 14649 | 54867 | 151112 | 23547 |
| BUY / SELL | 12120 / 11933 | 16038 / 15905 | 7418 / 7231 | 28004 / 26863 | 75597 / 75515 | 11813 / 11734 |
| Trades per day | 11.7 | 15.5 | 7.1 | 26.6 | 73.2 | 11.4 |
| Win rate % | 28.4 | 22.0 | 26.4 | 28.8 | 17.1 | 26.4 |
| Win rate needed % | 38.1 | 36.7 | 30.8 | 37.7 | 32.8 | 30.5 |
| Average win $ | 1.95 | 1.21 | 4.27 | 1.88 | 1.11 | 4.18 |
| Average loss $ | -1.2 | -0.71 | -1.91 | -1.14 | -0.54 | -1.83 |
| Gross before costs $ | -1098 | -706 | -221 | -565 | 17 | 400 |
| Spread $ | -6254 | -8305 | -3809 | -14265 | -39289 | -6122 |
| Slippage $ | 0 | 0 | 0 | 0 | 0 | 0 |
| NET $ | -7352 | -9011 | -4030 | -14830 | -39272 | -5722 |
| Average per trade $ | -0.306 | -0.282 | -0.275 | -0.27 | -0.26 | -0.243 |
| Profit factor | 0.64 | 0.49 | 0.8 | 0.67 | 0.42 | 0.82 |
| Largest fall $ | 7364 | 9016 | 4090 | 14832 | 39273 | 5767 |
| Losses in a row | 37 | 38 | 27 | 32 | 67 | 40 |
| Best trade $ | 40.3 | 29.58 | 45.76 | 35.1 | 26.32 | 36.22 |
| Worst trade $ | -28.1 | -13.6 | -28.1 | -28.1 | -35.74 | -30.18 |
| Net without 10 best $ | -7629 | -9166 | -4371 | -15112 | -39452 | -6027 |
| Profitable years | 0 of 8 | 0 of 8 | 0 of 8 | 0 of 8 | 0 of 8 | 0 of 8 |
| Profitable months | 2 of 96 | 0 of 96 | 14 of 96 | 2 of 96 | 0 of 96 | 13 of 96 |
| Middle planned risk $ | 1.42 | 1.33 | 1.5 | 1.38 | 1.08 | 1.47 |
| Middle holding minutes | 24 | 10 | 42 | 21 | 5 | 34 |
| Reached 2R target % | 10.4 | 4.0 | 26.4 | 10.7 | 3.5 | 26.4 |
| Trailed stop % | 66.4 | 94.0 | 0.0 | 65.9 | 93.5 | 0.0 |
| First stop % | 23.3 | 2.0 | 73.6 | 23.3 | 3.0 | 73.6 |
| Average day $ | -3.56 | -4.37 | -1.95 | -7.19 | -19.03 | -2.77 |
| Profitable days % | 26.7 | 13.5 | 35.5 | 22.3 | 2.4 | 34.2 |
| Worst day $ | -37 | -27 | -54 | -141 | -111 | -91 |
| BUY net $ | -3496 | -4356 | -1985 | -7568 | -19655 | -2956 |
| SELL net $ | -3855 | -4655 | -2045 | -7262 | -19617 | -2766 |

## cheaper: EMA

| | sideways filter, trail (MT5 style) | sideways filter, trail along the 21 line | sideways filter, no trail | no filter, trail (MT5 style) | no filter, trail along the 21 line | no filter, no trail |
|---|---|---|---|---|---|---|
| Trades | 24316 | 33061 | 14571 | 45397 | 127479 | 20532 |
| BUY / SELL | 12088 / 12228 | 16444 / 16617 | 7199 / 7372 | 23420 / 21977 | 63617 / 63862 | 10378 / 10154 |
| Trades per day | 11.8 | 16.0 | 7.1 | 22.0 | 61.8 | 9.9 |
| Win rate % | 28.9 | 20.0 | 27.0 | 29.6 | 16.2 | 27.5 |
| Win rate needed % | 38.3 | 35.3 | 31.0 | 38.5 | 32.8 | 31.4 |
| Average win $ | 1.99 | 1.21 | 4.32 | 1.93 | 1.08 | 4.22 |
| Average loss $ | -1.24 | -0.66 | -1.94 | -1.21 | -0.53 | -1.93 |
| Gross before costs $ | -1097 | -839 | 126 | -874 | -803 | 481 |
| Spread $ | -6322 | -8596 | -3788 | -11803 | -33145 | -5338 |
| Slippage $ | 0 | 0 | 0 | 0 | 0 | 0 |
| NET $ | -7419 | -9434 | -3663 | -12677 | -33948 | -4857 |
| Average per trade $ | -0.305 | -0.285 | -0.251 | -0.279 | -0.266 | -0.237 |
| Profit factor | 0.65 | 0.46 | 0.82 | 0.67 | 0.4 | 0.83 |
| Largest fall $ | 7465 | 9438 | 3683 | 12693 | 33951 | 4891 |
| Losses in a row | 28 | 44 | 24 | 30 | 84 | 26 |
| Best trade $ | 56.14 | 29.58 | 56.14 | 41.08 | 30.5 | 52.42 |
| Worst trade $ | -22.67 | -11.36 | -25.63 | -22.67 | -18.77 | -25.63 |
| Net without 10 best $ | -7728 | -9619 | -4022 | -12984 | -34129 | -5212 |
| Profitable years | 0 of 8 | 0 of 8 | 0 of 8 | 0 of 8 | 0 of 8 | 0 of 8 |
| Profitable months | 3 of 96 | 0 of 96 | 17 of 96 | 1 of 96 | 0 of 96 | 16 of 96 |
| Middle planned risk $ | 1.47 | 1.36 | 1.54 | 1.47 | 1.15 | 1.55 |
| Middle holding minutes | 26 | 9 | 45 | 24 | 5 | 42 |
| Reached 2R target % | 10.6 | 3.4 | 27.0 | 10.9 | 3.3 | 27.5 |
| Trailed stop % | 67.0 | 95.8 | 0.0 | 68.0 | 95.9 | 0.0 |
| First stop % | 22.4 | 0.8 | 73.0 | 21.2 | 0.9 | 72.5 |
| Average day $ | -3.59 | -4.57 | -1.77 | -6.14 | -16.45 | -2.35 |
| Profitable days % | 27.4 | 12.4 | 36.8 | 24.0 | 2.1 | 36.8 |
| Worst day $ | -50 | -29 | -44 | -109 | -107 | -75 |
| BUY net $ | -3549 | -4533 | -1662 | -6638 | -16908 | -2538 |
| SELL net $ | -3870 | -4902 | -2000 | -6039 | -17040 | -2319 |

## no costs: SMA

| | sideways filter, trail (MT5 style) | sideways filter, trail along the 21 line | sideways filter, no trail | no filter, trail (MT5 style) | no filter, trail along the 21 line | no filter, no trail |
|---|---|---|---|---|---|---|
| Trades | 26666 | 31943 | 16726 | 74475 | 151241 | 29419 |
| BUY / SELL | 13437 / 13229 | 16038 / 15905 | 8495 / 8231 | 37790 / 36685 | 75665 / 75576 | 14860 / 14559 |
| Trades per day | 12.9 | 15.5 | 8.1 | 36.1 | 73.3 | 14.3 |
| Win rate % | 36.3 | 33.4 | 33.1 | 37.4 | 30.6 | 33.8 |
| Win rate needed % | 37.6 | 34.8 | 33.1 | 37.8 | 30.7 | 33.1 |
| Average win $ | 1.5 | 1.01 | 3.3 | 1.31 | 0.8 | 3.06 |
| Average loss $ | -0.9 | -0.54 | -1.63 | -0.79 | -0.36 | -1.52 |
| Gross before costs $ | -818 | -700 | 14 | -629 | -86 | 858 |
| Spread $ | 0 | 0 | 0 | 0 | 0 | 0 |
| Slippage $ | 0 | 0 | 0 | 0 | 0 | 0 |
| NET $ | -818 | -700 | 14 | -629 | -86 | 858 |
| Average per trade $ | -0.031 | -0.022 | 0.001 | -0.008 | -0.001 | 0.029 |
| Profit factor | 0.95 | 0.94 | 1.0 | 0.98 | 1.0 | 1.03 |
| Largest fall $ | 924 | 803 | 524 | 1570 | 1076 | 427 |
| Losses in a row | 27 | 28 | 27 | 29 | 33 | 24 |
| Best trade $ | 39.78 | 29.06 | 45.24 | 34.58 | 25.8 | 35.7 |
| Worst trade $ | -27.84 | -13.34 | -27.84 | -27.84 | -35.48 | -29.92 |
| Net without 10 best $ | -1093 | -861 | -322 | -905 | -265 | 546 |
| Profitable years | 3 of 8 | 1 of 8 | 4 of 8 | 5 of 8 | 5 of 8 | 6 of 8 |
| Profitable months | 40 of 96 | 36 of 96 | 50 of 96 | 49 of 96 | 53 of 96 | 53 of 96 |
| Middle planned risk $ | 1.11 | 1.07 | 1.19 | 0.99 | 0.82 | 1.11 |
| Middle holding minutes | 17 | 10 | 33 | 14 | 5 | 26 |
| Reached 2R target % | 13.8 | 8.8 | 33.1 | 14.6 | 8.4 | 33.8 |
| Trailed stop % | 81.2 | 89.2 | 0.0 | 79.3 | 88.6 | 0.0 |
| First stop % | 5.0 | 1.9 | 66.9 | 6.0 | 3.0 | 66.2 |
| Average day $ | -0.4 | -0.34 | 0.01 | -0.3 | -0.04 | 0.42 |
| Profitable days % | 43.4 | 43.3 | 45.3 | 47.9 | 49.2 | 47.7 |
| Worst day $ | -36 | -24 | -51 | -124 | -87 | -88 |
| BUY net $ | -263 | -218 | 4 | -403 | -97 | 303 |
| SELL net $ | -555 | -482 | 10 | -226 | 11 | 556 |

## no costs: EMA

| | sideways filter, trail (MT5 style) | sideways filter, trail along the 21 line | sideways filter, no trail | no filter, trail (MT5 style) | no filter, trail along the 21 line | no filter, no trail |
|---|---|---|---|---|---|---|
| Trades | 27219 | 33061 | 16494 | 61346 | 127482 | 25116 |
| BUY / SELL | 13514 / 13705 | 16444 / 16617 | 8142 / 8352 | 31293 / 30053 | 63618 / 63864 | 12731 / 12385 |
| Trades per day | 13.2 | 16.0 | 8.0 | 29.7 | 61.8 | 12.2 |
| Win rate % | 36.2 | 30.5 | 33.5 | 37.0 | 27.5 | 34.0 |
| Win rate needed % | 37.8 | 32.3 | 33.3 | 37.6 | 28.0 | 33.4 |
| Average win $ | 1.54 | 1.0 | 3.35 | 1.41 | 0.83 | 3.2 |
| Average loss $ | -0.93 | -0.48 | -1.68 | -0.85 | -0.32 | -1.61 |
| Gross before costs $ | -1045 | -880 | 181 | -868 | -840 | 700 |
| Spread $ | 0 | 0 | 0 | 0 | 0 | 0 |
| Slippage $ | 0 | 0 | 0 | 0 | 0 | 0 |
| NET $ | -1045 | -880 | 181 | -868 | -840 | 700 |
| Average per trade $ | -0.038 | -0.027 | 0.011 | -0.014 | -0.007 | 0.028 |
| Profit factor | 0.94 | 0.92 | 1.01 | 0.97 | 0.97 | 1.03 |
| Largest fall $ | 1179 | 900 | 382 | 1789 | 1366 | 737 |
| Losses in a row | 17 | 27 | 19 | 26 | 39 | 18 |
| Best trade $ | 55.62 | 29.06 | 55.62 | 40.56 | 29.98 | 51.9 |
| Worst trade $ | -22.15 | -11.1 | -25.37 | -22.15 | -18.51 | -25.37 |
| Net without 10 best $ | -1351 | -1065 | -173 | -1168 | -1019 | 350 |
| Profitable years | 2 of 8 | 2 of 8 | 4 of 8 | 4 of 8 | 4 of 8 | 6 of 8 |
| Profitable months | 36 of 96 | 35 of 96 | 52 of 96 | 47 of 96 | 51 of 96 | 52 of 96 |
| Middle planned risk $ | 1.15 | 1.1 | 1.23 | 1.08 | 0.89 | 1.21 |
| Middle holding minutes | 18 | 8 | 36 | 16 | 5 | 33 |
| Reached 2R target % | 13.8 | 7.4 | 33.5 | 14.1 | 7.3 | 34.0 |
| Trailed stop % | 81.9 | 91.9 | 0.0 | 81.7 | 91.9 | 0.0 |
| First stop % | 4.3 | 0.8 | 66.5 | 4.1 | 0.9 | 66.0 |
| Average day $ | -0.51 | -0.43 | 0.09 | -0.42 | -0.41 | 0.34 |
| Profitable days % | 43.5 | 42.3 | 45.9 | 47.5 | 47.8 | 48.4 |
| Worst day $ | -36 | -26 | -40 | -112 | -83 | -60 |
| BUY net $ | -431 | -300 | 109 | -536 | -465 | 221 |
| SELL net $ | -614 | -581 | 72 | -331 | -375 | 478 |

## Net by year, main costs ($)

| version | 2015 | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 |
|---|---|---|---|---|---|---|---|---|
| SMA, sideways filter, trail (MT5 style) | -1948 | -1581 | -1754 | -1367 | -1241 | -2327 | -1883 | -1504 |
| SMA, sideways filter, trail along the 21 line | -2399 | -2584 | -2624 | -2134 | -2089 | -2719 | -2134 | -2139 |
| SMA, sideways filter, no trail | -960 | -966 | -972 | -745 | -610 | -1128 | -1230 | -869 |
| SMA, no filter, trail (MT5 style) | -3028 | -3036 | -2802 | -2818 | -2505 | -4990 | -4025 | -3226 |
| SMA, no filter, trail along the 21 line | -11322 | -11669 | -11547 | -9788 | -9382 | -13478 | -10193 | -9344 |
| SMA, no filter, no trail | -911 | -1215 | -1184 | -1364 | -1155 | -1691 | -1642 | -1195 |
| EMA, sideways filter, trail (MT5 style) | -1843 | -1582 | -1576 | -1380 | -1249 | -2542 | -1903 | -1509 |
| EMA, sideways filter, trail along the 21 line | -2578 | -2669 | -2756 | -2248 | -2112 | -3016 | -2138 | -2171 |
| EMA, sideways filter, no trail | -973 | -917 | -991 | -740 | -604 | -1336 | -1013 | -472 |
| EMA, no filter, trail (MT5 style) | -2457 | -2345 | -2368 | -2337 | -2154 | -4878 | -3124 | -2622 |
| EMA, no filter, trail along the 21 line | -9581 | -9806 | -9848 | -8236 | -7964 | -11860 | -8712 | -7972 |
| EMA, no filter, no trail | -914 | -1104 | -1158 | -1331 | -1024 | -1710 | -1177 | -1151 |

## How strict the sideways filter is (SMA)

- Crosses from 2015 to 2022: 155,961. Passing the filter: 31,960.
- Middle wait after the cross: 6 candles.

## Limits

- M1 candles: the order of prices inside a minute is unknown (stop first; the trail moves only after a candle closes). A real MT5 trailing stop moves on every tick, so live results would differ.
- One recorded spread per candle. The filter numbers are my translation of the screenshots. No news filter; no demo orders.
## Checks (added after the run)
- 500 random main-version trades rebuilt with separate code (entry conditions, first wait candle that passes, stop, trail, target, exit, net): 0 mismatches. Not every trade, and not the other 11 versions.
- Cutting the data in half left earlier entries unchanged for both average types, with and without the filter (check inside backtest.py): no look-ahead found.
- `filter_examples.png`: 2022 examples picked at random, not by result: four accepted entries and two rejected tangled crosses.
