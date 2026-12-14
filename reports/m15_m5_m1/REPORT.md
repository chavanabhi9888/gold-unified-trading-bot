# M15 trend + M5 breakout-retest + M1 momentum: backtest

## VERDICT: FAIL

- Sample: 8062 trades (need 300), 4495 BUY and 3567 SELL (need 100 each): **met**
- Net expectancy above $0: -0.521 per trade: **not met**
- Profit factor at least 1.20: 0.21: **not met**
- Net positive in development (-3018.58) and validation (-1184.96): **not met**
- No heavy dependence: without best month -4205.63, without 10 best trades -4228.54: **not met**
- Real Bid/Ask check (data set B) average above $0: -0.496 on 433 trades: **not met**

Rules, definitions and verdict rule (written before any result): `research/m15_m5_m1/PLAN.md`.

- **A (long run):** M1 candles of the Standard terminal, UTC. Development 01 Jan 2015 to 31 Dec 2022; validation 1 Jan 2023 to 24 Nov 2026. Candles with a recorded spread of $0.40 or less: development 76.5%, validation 74.7%.
- **B (real Bid/Ask):** 116,873,202 GOLD.i# ticks, 11 Aug 2025 to 27 Nov 2026 (server time), 337 days, 0 of them with fewer than 600 one-minute candles. Trades from 18 Aug 2025.
- **Forward period** from 28 Nov 2026: reserved, not run.
- Parameters: target +$2.50 net, planned loss at most $3.00, spread at most $0.40, slippage $0.10 (entry, stop, time exit), commission $0.00, stop buffer $0.01, hold 5 minutes, EMA 20/50 on M15, 2/2 M5 pivot.

## Results (0.01 lot)

| | A development | A validation | A overall | B real ticks |
|---|---|---|---|---|
| Total trades | 5679 | 2383 | 8062 | 433 |
| BUY trades | 3088 | 1407 | 4495 | 234 |
| SELL trades | 2591 | 976 | 3567 | 199 |
| Winning trades | 902 | 572 | 1474 | 156 |
| Losing trades | 4777 | 1811 | 6588 | 277 |
| Win rate | 15.9% (95% range 15.0 to 16.9) | 24.0% (95% range 22.3 to 25.8) | 18.3% (95% range 17.5 to 19.1) | 36.0% (95% range 31.6 to 40.7) |
| Win rate needed to break even | 52.7% | 52.0% | 51.8% | 51.7% |
| Gross P/L (Bid to Bid, before costs) $ | -9.06 | +27.28 | +18.22 | -47.38 |
| Spread cost $ | -1881.72 | -742.74 | -2624.46 | -87.04 |
| Commission $ | -0.00 | -0.00 | -0.00 | -0.00 |
| Slippage $ | -1127.80 | -469.50 | -1597.30 | -80.30 |
| Net P/L $ | -3018.58 | -1184.96 | -4203.54 | -214.72 |
| Average net per trade $ | -0.532 | -0.497 | -0.521 | -0.496 |
| 95% range of the average (months resampled) $ | -0.549 to -0.513 | -0.541 to -0.456 | -0.539 to -0.504 | -0.629 to -0.369 |
| Average gross per trade $ | -0.002 | +0.011 | +0.002 | -0.109 |
| Profit factor | 0.17 | 0.29 | 0.21 | 0.53 |
| Largest fall, closed trades $ | 3018.58 | 1187.46 | 4206.04 | 215.23 |
| Longest losing streak | 64 | 23 | 64 | 7 |
| Average holding time | 253 seconds | 259 seconds | 255 seconds | 243 seconds |
| Target hit | 80 (1.4%) | 71 (3.0%) | 151 (1.9%) | 63 (14.5%) |
| Stop hit | 1779 (31.3%) | 670 (28.1%) | 2449 (30.4%) | 173 (40.0%) |
| Time exit | 3820 (67.3%) | 1642 (68.9%) | 5462 (67.7%) | 197 (45.5%) |
| Average winning trade $ | +0.684 | +0.852 | +0.749 | +1.523 |
| Average losing trade $ | -0.761 | -0.923 | -0.806 | -1.633 |
| Worst trade $ | -2.96 | -3.00 | -3.00 | -3.38 |
| Trades that lost more than $3 (gaps) | 0 | 0 | 0 | 8 |

## A: setups and rejections

| Step | count |
|---|---|
| M5 breakouts | 80,613 |
| no retest: replaced by a newer breakout | 9,963 |
| valid M5 retests | 33,726 |
| retest but no M1 trigger: M5 closed back through the level | 7,103 |
| no retest: M5 closed back through the level | 35,824 |
| retest but no M1 trigger: replaced by a newer breakout | 218 |
| no retest: market break | 1,099 |
| retest but no M1 trigger: market break | 145 |
| no retest: open at end of data | 1 |
| M1 triggers | 26,260 |
| M1 triggers inside the test dates | 25,173 |
| rejected: a position was already open | 19 |
| rejected: M15 filter mixed | 4,116 |
| rejected: M15 filter points the other way | 8,637 |
| rejected: no executable price within 2 minutes | 5 |
| rejected: spread above $0.40 | 2,721 |
| rejected: stop already reached at entry | 491 |
| rejected: structural stop would lose more than $3 | 1,122 |
| trade not finished at end of data | 0 |
| completed trades | 8,062 |

**Skipped because the structural stop would lose more than $3: 1,122.**

## A: BUY and SELL

| | BUY | SELL |
|---|---|---|
| Total trades | 4495 | 3567 |
| BUY trades | 4495 | 0 |
| SELL trades | 0 | 3567 |
| Winning trades | 800 | 674 |
| Losing trades | 3695 | 2893 |
| Win rate | 17.8% (95% range 16.7 to 18.9) | 18.9% (95% range 17.6 to 20.2) |
| Win rate needed to break even | 52.4% | 51.2% |
| Gross P/L (Bid to Bid, before costs) $ | +8.27 | +9.95 |
| Spread cost $ | -1462.85 | -1161.61 |
| Commission $ | -0.00 | -0.00 |
| Slippage $ | -892.10 | -705.20 |
| Net P/L $ | -2346.68 | -1856.86 |
| Average net per trade $ | -0.522 | -0.521 |
| 95% range of the average (months resampled) $ | -0.547 to -0.497 | -0.547 to -0.494 |
| Average gross per trade $ | +0.002 | +0.003 |
| Profit factor | 0.20 | 0.22 |
| Largest fall, closed trades $ | 2351.08 | 1857.04 |
| Longest losing streak | 53 | 63 |
| Average holding time | 275 seconds | 230 seconds |
| Target hit | 69 (1.5%) | 82 (2.3%) |
| Stop hit | 927 (20.6%) | 1522 (42.7%) |
| Time exit | 3499 (77.8%) | 1963 (55.0%) |
| Average winning trade $ | +0.718 | +0.786 |
| Average losing trade $ | -0.791 | -0.825 |
| Worst trade $ | -3.00 | -3.00 |
| Trades that lost more than $3 (gaps) | 0 | 0 |

## A: by spread at entry

| spread | trades | win % | net $ | average $ | profit factor |
|---|---|---|---|---|---|
| $0.20 or less | 0 | - | - | - | - |
| $0.21 to $0.30 | 2799 | 21.4 | -1354.13 | -0.484 | 0.25 |
| $0.31 to $0.40 | 5263 | 16.6 | -2849.41 | -0.541 | 0.18 |

## A: dependence on one month or a few trades

| | value |
|---|---|
| net | -4203.54 |
| best month | 2026-06 (+2.09) |
| worst month | 2020-10 (-63.19) |
| months | 141 |
| profitable months | 4 |
| without best month | -4205.63 |
| without worst month | -4140.35 |
| without 5 best trades | -4216.04 |
| without 10 best trades | -4228.54 |

## A: by year

| year | trades | win % | net $ | average $ | profit factor |
|---|---|---|---|---|---|
| 2015 | 580 | 14.5 | -306.51 | -0.528 | 0.17 |
| 2016 | 364 | 17.6 | -183.24 | -0.503 | 0.20 |
| 2017 | 438 | 9.6 | -252.73 | -0.577 | 0.09 |
| 2018 | 837 | 8.5 | -465.25 | -0.556 | 0.06 |
| 2019 | 829 | 12.2 | -416.53 | -0.502 | 0.12 |
| 2020 | 762 | 21.0 | -420.23 | -0.551 | 0.24 |
| 2021 | 952 | 19.1 | -517.10 | -0.543 | 0.18 |
| 2022 | 917 | 21.6 | -456.99 | -0.498 | 0.24 |
| 2023 | 917 | 20.4 | -440.34 | -0.480 | 0.21 |
| 2024 | 870 | 26.0 | -387.65 | -0.446 | 0.33 |
| 2025 | 565 | 25.7 | -353.74 | -0.626 | 0.30 |
| 2026 | 31 | 45.2 | -3.23 | -0.104 | 0.88 |

## A: by month

| month | trades | win % | net $ | average $ | profit factor |
|---|---|---|---|---|---|
| 2015-01 | 13 | 30.8 | -6.05 | -0.465 | 0.41 |
| 2015-02 | 19 | 21.1 | -5.77 | -0.304 | 0.51 |
| 2015-03 | 50 | 24.0 | -20.12 | -0.402 | 0.30 |
| 2015-04 | 39 | 2.6 | -31.03 | -0.796 | 0.00 |
| 2015-05 | 49 | 10.2 | -30.64 | -0.625 | 0.10 |
| 2015-06 | 50 | 22.0 | -22.33 | -0.447 | 0.21 |
| 2015-07 | 47 | 12.8 | -26.41 | -0.562 | 0.08 |
| 2015-08 | 54 | 11.1 | -31.47 | -0.583 | 0.17 |
| 2015-09 | 61 | 11.5 | -28.44 | -0.466 | 0.23 |
| 2015-10 | 67 | 11.9 | -34.40 | -0.513 | 0.16 |
| 2015-11 | 67 | 17.9 | -34.22 | -0.511 | 0.16 |
| 2015-12 | 64 | 12.5 | -35.63 | -0.557 | 0.13 |
| 2016-01 | 58 | 20.7 | -27.97 | -0.482 | 0.13 |
| 2016-02 | 40 | 25.0 | -14.68 | -0.367 | 0.38 |
| 2016-03 | 31 | 12.9 | -21.89 | -0.706 | 0.11 |
| 2016-04 | 23 | 21.7 | -8.60 | -0.374 | 0.31 |
| 2016-05 | 25 | 20.0 | -8.52 | -0.341 | 0.34 |
| 2016-06 | 21 | 19.0 | -9.81 | -0.467 | 0.28 |
| 2016-07 | 27 | 18.5 | -14.03 | -0.520 | 0.25 |
| 2016-08 | 19 | 10.5 | -12.21 | -0.643 | 0.03 |
| 2016-09 | 31 | 9.7 | -17.36 | -0.560 | 0.05 |
| 2016-10 | 22 | 9.1 | -14.36 | -0.653 | 0.13 |
| 2016-11 | 44 | 15.9 | -22.50 | -0.511 | 0.22 |
| 2016-12 | 23 | 21.7 | -11.31 | -0.492 | 0.22 |
| 2017-01 | 37 | 21.6 | -14.29 | -0.386 | 0.23 |
| 2017-02 | 37 | 16.2 | -19.51 | -0.527 | 0.10 |
| 2017-03 | 35 | 8.6 | -26.36 | -0.753 | 0.03 |
| 2017-04 | 26 | 3.8 | -19.03 | -0.732 | 0.01 |
| 2017-05 | 34 | 2.9 | -24.47 | -0.720 | 0.00 |
| 2017-06 | 46 | 4.3 | -29.79 | -0.648 | 0.03 |
| 2017-07 | 50 | 6.0 | -28.69 | -0.574 | 0.06 |
| 2017-08 | 42 | 7.1 | -22.65 | -0.539 | 0.12 |
| 2017-09 | 34 | 14.7 | -19.01 | -0.559 | 0.18 |
| 2017-10 | 28 | 10.7 | -14.45 | -0.516 | 0.12 |
| 2017-11 | 36 | 8.3 | -17.01 | -0.472 | 0.17 |
| 2017-12 | 33 | 12.1 | -17.47 | -0.529 | 0.06 |
| 2018-01 | 44 | 6.8 | -30.12 | -0.685 | 0.03 |
| 2018-02 | 76 | 9.2 | -42.78 | -0.563 | 0.09 |
| 2018-03 | 67 | 10.4 | -35.90 | -0.536 | 0.12 |
| 2018-04 | 72 | 6.9 | -43.73 | -0.607 | 0.03 |
| 2018-05 | 71 | 7.0 | -41.88 | -0.590 | 0.03 |
| 2018-06 | 64 | 4.7 | -40.08 | -0.626 | 0.02 |
| 2018-07 | 82 | 7.3 | -43.74 | -0.533 | 0.04 |
| 2018-08 | 87 | 10.3 | -43.53 | -0.500 | 0.08 |
| 2018-09 | 71 | 7.0 | -37.34 | -0.526 | 0.04 |
| 2018-10 | 62 | 14.5 | -31.97 | -0.516 | 0.05 |
| 2018-11 | 80 | 6.2 | -43.68 | -0.546 | 0.10 |
| 2018-12 | 61 | 11.5 | -30.50 | -0.500 | 0.07 |
| 2019-01 | 76 | 3.9 | -39.54 | -0.520 | 0.02 |
| 2019-02 | 52 | 9.6 | -25.03 | -0.481 | 0.05 |
| 2019-03 | 89 | 11.2 | -44.64 | -0.502 | 0.08 |
| 2019-04 | 61 | 8.2 | -33.56 | -0.550 | 0.05 |
| 2019-05 | 73 | 2.7 | -41.37 | -0.567 | 0.03 |
| 2019-06 | 73 | 16.4 | -28.32 | -0.388 | 0.20 |
| 2019-07 | 75 | 18.7 | -32.55 | -0.434 | 0.20 |
| 2019-08 | 77 | 13.0 | -49.59 | -0.644 | 0.16 |
| 2019-09 | 62 | 17.7 | -28.03 | -0.452 | 0.21 |
| 2019-10 | 63 | 15.9 | -31.71 | -0.503 | 0.17 |
| 2019-11 | 65 | 15.4 | -30.21 | -0.465 | 0.18 |
| 2019-12 | 63 | 14.3 | -31.98 | -0.508 | 0.10 |
| 2020-01 | 75 | 17.3 | -39.32 | -0.524 | 0.14 |
| 2020-02 | 68 | 23.5 | -28.61 | -0.421 | 0.19 |
| 2020-03 | 33 | 27.3 | -17.27 | -0.523 | 0.43 |
| 2020-04 | 6 | 0.0 | -9.51 | -1.585 | 0.00 |
| 2020-05 | 54 | 22.2 | -27.94 | -0.517 | 0.28 |
| 2020-06 | 87 | 17.2 | -52.57 | -0.604 | 0.15 |
| 2020-07 | 65 | 16.9 | -35.53 | -0.547 | 0.29 |
| 2020-08 | 62 | 27.4 | -27.09 | -0.437 | 0.47 |
| 2020-09 | 77 | 27.3 | -39.51 | -0.513 | 0.27 |
| 2020-10 | 93 | 16.1 | -63.19 | -0.679 | 0.18 |
| 2020-11 | 63 | 23.8 | -33.47 | -0.531 | 0.24 |
| 2020-12 | 79 | 20.3 | -46.22 | -0.585 | 0.20 |
| 2021-01 | 64 | 28.1 | -29.59 | -0.462 | 0.33 |
| 2021-02 | 62 | 21.0 | -39.87 | -0.643 | 0.14 |
| 2021-03 | 75 | 16.0 | -48.34 | -0.645 | 0.16 |
| 2021-04 | 76 | 28.9 | -28.27 | -0.372 | 0.32 |
| 2021-05 | 80 | 13.8 | -43.73 | -0.547 | 0.16 |
| 2021-06 | 77 | 13.0 | -46.51 | -0.604 | 0.10 |
| 2021-07 | 86 | 32.6 | -36.67 | -0.426 | 0.23 |
| 2021-08 | 98 | 13.3 | -61.68 | -0.629 | 0.11 |
| 2021-09 | 70 | 10.0 | -40.82 | -0.583 | 0.08 |
| 2021-10 | 84 | 17.9 | -35.37 | -0.421 | 0.22 |
| 2021-11 | 99 | 20.2 | -58.46 | -0.591 | 0.20 |
| 2021-12 | 81 | 16.0 | -47.79 | -0.590 | 0.15 |
| 2022-01 | 73 | 13.7 | -43.11 | -0.591 | 0.14 |
| 2022-02 | 53 | 20.8 | -28.29 | -0.534 | 0.26 |
| 2022-03 | 78 | 25.6 | -39.59 | -0.508 | 0.38 |
| 2022-04 | 78 | 19.2 | -38.62 | -0.495 | 0.28 |
| 2022-05 | 92 | 22.8 | -42.23 | -0.459 | 0.27 |
| 2022-06 | 76 | 23.7 | -40.19 | -0.529 | 0.17 |
| 2022-07 | 73 | 17.8 | -47.60 | -0.652 | 0.14 |
| 2022-08 | 73 | 24.7 | -24.27 | -0.332 | 0.35 |
| 2022-09 | 82 | 20.7 | -41.67 | -0.508 | 0.17 |
| 2022-10 | 87 | 34.5 | -32.40 | -0.372 | 0.37 |
| 2022-11 | 81 | 12.3 | -50.26 | -0.620 | 0.13 |
| 2022-12 | 71 | 21.1 | -28.76 | -0.405 | 0.29 |
| 2023-01 | 69 | 23.2 | -30.42 | -0.441 | 0.25 |
| 2023-02 | 70 | 28.6 | -27.07 | -0.387 | 0.25 |
| 2023-03 | 85 | 20.0 | -47.66 | -0.561 | 0.18 |
| 2023-04 | 70 | 12.9 | -46.63 | -0.666 | 0.14 |
| 2023-05 | 79 | 25.3 | -32.14 | -0.407 | 0.28 |
| 2023-06 | 87 | 17.2 | -39.40 | -0.453 | 0.18 |
| 2023-07 | 69 | 24.6 | -24.70 | -0.358 | 0.38 |
| 2023-08 | 86 | 16.3 | -49.38 | -0.574 | 0.07 |
| 2023-09 | 79 | 16.5 | -37.50 | -0.475 | 0.14 |
| 2023-10 | 78 | 23.1 | -37.30 | -0.478 | 0.28 |
| 2023-11 | 83 | 16.9 | -40.36 | -0.486 | 0.22 |
| 2023-12 | 62 | 22.6 | -27.78 | -0.448 | 0.28 |
| 2024-01 | 64 | 12.5 | -40.95 | -0.640 | 0.13 |
| 2024-02 | 84 | 21.4 | -39.22 | -0.467 | 0.18 |
| 2024-03 | 69 | 24.6 | -30.58 | -0.443 | 0.32 |
| 2024-04 | 58 | 39.7 | -17.27 | -0.298 | 0.53 |
| 2024-05 | 85 | 24.7 | -42.18 | -0.496 | 0.32 |
| 2024-06 | 72 | 29.2 | -33.69 | -0.468 | 0.35 |
| 2024-07 | 92 | 23.9 | -50.85 | -0.553 | 0.22 |
| 2024-08 | 70 | 37.1 | -13.51 | -0.193 | 0.65 |
| 2024-09 | 70 | 17.1 | -37.26 | -0.532 | 0.23 |
| 2024-10 | 80 | 30.0 | -33.34 | -0.417 | 0.35 |
| 2024-11 | 70 | 27.1 | -25.88 | -0.370 | 0.47 |
| 2024-12 | 56 | 26.8 | -22.92 | -0.409 | 0.38 |
| 2025-01 | 83 | 21.7 | -54.87 | -0.661 | 0.23 |
| 2025-02 | 67 | 29.9 | -34.33 | -0.512 | 0.35 |
| 2025-03 | 68 | 27.9 | -33.09 | -0.487 | 0.27 |
| 2025-04 | 38 | 7.9 | -45.56 | -1.199 | 0.10 |
| 2025-05 | 36 | 27.8 | -30.37 | -0.844 | 0.27 |
| 2025-06 | 43 | 30.2 | -21.60 | -0.502 | 0.45 |
| 2025-07 | 70 | 34.3 | -34.01 | -0.486 | 0.39 |
| 2025-08 | 64 | 18.8 | -36.91 | -0.577 | 0.24 |
| 2025-09 | 62 | 29.0 | -30.94 | -0.499 | 0.42 |
| 2025-10 | 16 | 18.8 | -20.44 | -1.278 | 0.16 |
| 2025-11 | 11 | 36.4 | -4.25 | -0.386 | 0.61 |
| 2025-12 | 7 | 14.3 | -7.37 | -1.053 | 0.25 |
| 2026-01 | 5 | 40.0 | -1.23 | -0.246 | 0.71 |
| 2026-02 | 2 | 50.0 | -0.45 | -0.225 | 0.85 |
| 2026-04 | 4 | 50.0 | -0.72 | -0.180 | 0.81 |
| 2026-05 | 2 | 50.0 | +1.92 | +0.960 | 4.31 |
| 2026-06 | 5 | 60.0 | +2.09 | +0.418 | 1.46 |
| 2026-07 | 2 | 0.0 | -2.84 | -1.420 | 0.00 |
| 2026-08 | 3 | 33.3 | +0.38 | +0.127 | 1.18 |
| 2026-09 | 2 | 50.0 | +0.85 | +0.425 | 2.98 |
| 2026-10 | 6 | 50.0 | -3.23 | -0.538 | 0.45 |

## B: setups and rejections

| Step | count |
|---|---|
| M5 breakouts | 8,690 |
| no retest: M5 closed back through the level | 3,805 |
| valid M5 retests | 3,684 |
| no retest: replaced by a newer breakout | 1,068 |
| retest but no M1 trigger: M5 closed back through the level | 735 |
| no retest: market break | 132 |
| retest but no M1 trigger: market break | 16 |
| retest but no M1 trigger: replaced by a newer breakout | 23 |
| no retest: open at end of data | 1 |
| M1 triggers | 2,910 |
| M1 triggers inside the test dates | 2,874 |
| rejected: a position was already open | 0 |
| rejected: M15 filter mixed | 466 |
| rejected: M15 filter points the other way | 962 |
| rejected: no executable price within 2 minutes | 0 |
| rejected: spread above $0.40 | 9 |
| rejected: stop already reached at entry | 0 |
| rejected: structural stop would lose more than $3 | 1,004 |
| trade not finished at end of data | 0 |
| completed trades | 433 |

**Skipped because the structural stop would lose more than $3: 1,004.**

## B: BUY and SELL

| | BUY | SELL |
|---|---|---|
| Total trades | 234 | 199 |
| BUY trades | 234 | 0 |
| SELL trades | 0 | 199 |
| Winning trades | 85 | 71 |
| Losing trades | 149 | 128 |
| Win rate | 36.3% (95% range 30.4 to 42.7) | 35.7% (95% range 29.4 to 42.5) |
| Win rate needed to break even | 49.3% | 54.8% |
| Gross P/L (Bid to Bid, before costs) $ | -9.64 | -37.74 |
| Spread cost $ | -44.22 | -42.82 |
| Commission $ | -0.00 | -0.00 |
| Slippage $ | -43.20 | -37.10 |
| Net P/L $ | -97.06 | -117.66 |
| Average net per trade $ | -0.415 | -0.591 |
| 95% range of the average (months resampled) $ | -0.642 to -0.230 | -0.803 to -0.395 |
| Average gross per trade $ | -0.041 | -0.190 |
| Profit factor | 0.59 | 0.46 |
| Largest fall, closed trades $ | 98.59 | 120.90 |
| Longest losing streak | 8 | 6 |
| Average holding time | 247 seconds | 238 seconds |
| Target hit | 36 (15.4%) | 27 (13.6%) |
| Stop hit | 87 (37.2%) | 86 (43.2%) |
| Time exit | 111 (47.4%) | 86 (43.2%) |
| Average winning trade $ | +1.627 | +1.400 |
| Average losing trade $ | -1.580 | -1.696 |
| Worst trade $ | -3.19 | -3.38 |
| Trades that lost more than $3 (gaps) | 4 | 4 |

## B: by spread at entry

| spread | trades | win % | net $ | average $ | profit factor |
|---|---|---|---|---|---|
| $0.20 or less | 247 | 32.8 | -119.09 | -0.482 | 0.50 |
| $0.21 to $0.30 | 186 | 40.3 | -95.63 | -0.514 | 0.55 |
| $0.31 to $0.40 | 0 | - | - | - | - |

## B: dependence on one month or a few trades

| | value |
|---|---|
| net | -214.72 |
| best month | 2026-08 (+1.87) |
| worst month | 2025-09 (-34.76) |
| months | 16 |
| profitable months | 1 |
| without best month | -216.59 |
| without worst month | -179.96 |
| without 5 best trades | -227.28 |
| without 10 best trades | -239.78 |

## B: by year

| year | trades | win % | net $ | average $ | profit factor |
|---|---|---|---|---|---|
| 2025 | 193 | 32.1 | -89.88 | -0.466 | 0.49 |
| 2026 | 240 | 39.2 | -124.84 | -0.520 | 0.55 |

## B: by month

| month | trades | win % | net $ | average $ | profit factor |
|---|---|---|---|---|---|
| 2025-08 | 34 | 29.4 | -7.26 | -0.214 | 0.59 |
| 2025-09 | 72 | 31.9 | -34.76 | -0.483 | 0.43 |
| 2025-10 | 29 | 31.0 | -22.06 | -0.761 | 0.42 |
| 2025-11 | 25 | 40.0 | -7.08 | -0.283 | 0.72 |
| 2025-12 | 33 | 30.3 | -18.72 | -0.567 | 0.45 |
| 2026-01 | 22 | 36.4 | -11.35 | -0.516 | 0.49 |
| 2026-02 | 11 | 45.5 | -2.43 | -0.221 | 0.81 |
| 2026-03 | 7 | 42.9 | -2.62 | -0.374 | 0.74 |
| 2026-04 | 23 | 43.5 | -15.17 | -0.660 | 0.49 |
| 2026-05 | 18 | 22.2 | -24.41 | -1.356 | 0.21 |
| 2026-06 | 24 | 33.3 | -8.74 | -0.364 | 0.67 |
| 2026-07 | 29 | 34.5 | -24.30 | -0.838 | 0.30 |
| 2026-08 | 18 | 44.4 | +1.87 | +0.104 | 1.13 |
| 2026-09 | 24 | 33.3 | -15.49 | -0.645 | 0.50 |
| 2026-10 | 39 | 46.2 | -9.82 | -0.252 | 0.73 |
| 2026-11 | 25 | 48.0 | -12.38 | -0.495 | 0.56 |

## Limits of this test

- Data A is candle data with one recorded spread per candle (usually the spread at its lowest or first quote, so a real fill can pay more). The order of prices inside a candle is unknown: stop first was used, and the 5-minute limit is counted in whole candles.
- The recorded Standard-account spread decides which trades pass the $0.40 filter in A. In 2026 it was usually above $0.40, so A has few 2026 trades. The Ultra Low account is cheaper, which is why B was run.
- B covers only the time the terminal keeps ticks, inside the validation dates. Ticks show quotes, not whether an order of ours would have been filled at them. The $0.10 slippage is an assumption.
- The 95% ranges resample whole months. They assume future months behave like past ones and are not a guarantee.
- No news filter, as the specification has none. No demo order has tested this strategy.

## Code used (SHA-256, first 16)

- engine.py: 9d7a507bdfcda285
- fetch_ticks.py: 95368c608f4687df
- run_backtest.py: 0cce9822a577f144
- test_engine.py: e9dffbed384b3376

## Independent check (28 Nov 2026)
- All 433 trades of data set B were rebuilt from the raw ticks with separate code (trigger candle, M15 filter, swing / breakout / retest and stop, entry tick, exit rule, net result, $3 planned-risk limit): 0 mismatches. (A first version of the checker wrongly included the unfinished M5 candle; the checker was fixed, the strategy code and results did not change.)
- Cutting the data off at a date left every earlier trade unchanged (data A at 12 Jun 2019 and 7 Feb 2024, data B at 11 Mar 2026): no look-ahead found. Data A's trades were not separately rebuilt.
- Engine tests: `research/m15_m5_m1/test_engine.py`, 8 passed.
