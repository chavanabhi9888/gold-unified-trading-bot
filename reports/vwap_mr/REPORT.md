# VWAP mean reversion with M1 reversal: backtest (XM Standard GOLD, 0.01 lot)

## VERDICT: FAIL

- Sample: 526 validation trades (need 300): **met**
- Net per trade above $0: development -0.515, validation -0.783, real ticks -0.958: **not met**
- Profit factor at least 1.20: validation 0.59, long history 0.52: **not met**
- Average daily net on validation at least $10: -0.409: **not met**
- No day below -$10.00: 0 in long history, 1 on real ticks: **not met**
- Every validation year positive: 2023 -69.32, 2024 -52.00, 2025 -117.41, 2026 -172.98: **not met**
- No dependence on a few days: validation without 5 best days -513.27, without best month -448.97: **not met**

Rules and verdict rule (written before any measurement): `research/vwap_mr/PLAN.md`.

## Frozen definitions (measured on development only, `research/vwap_mr/frozen.json`)

- **K** = 7.854 ATR from the session VWAP. **E** = efficiency ratio 0.448. **R** = 2.033 x ATR. Re-arm below K/2 = 3.927. Eligible development candles: 530,190.

## Data

- A: M1 candles, server time. Development 1 Jan 2015 to 31 Dec 2022 (2,064 trading days); validation 1 Jan 2023 to 24 Nov 2026 13:56 (1,006 days).
- B: XM Standard Bid/Ask ticks (211,856,669 downloaded, Nov 2023 to 27 Nov 2026); tested 2023-11-20 to 2026-11-23 (777 trading days). It overlaps validation.
- Forward from 28 Nov 2026: reserved, not run.

## Daily and trade results

| | A development | A validation | A overall | B real ticks |
|---|---|---|---|---|
| Trading days | 2064 | 1006 | 3070 | 777 |
| Days with at least one trade | 898 | 478 | 1376 | 373 |
| Total trades | 993 | 526 | 1519 | 416 |
| Average trades per day | 0.48 | 0.52 | 0.49 | 0.54 |
| Days with 2 to 5 trades | 4.6% | 4.7% | 4.6% | 5.4% |
| BUY / SELL | 484 / 509 | 215 / 311 | 699 / 820 | 157 / 259 |
| Winning / losing trades | 273 / 720 | 125 / 401 | 398 / 1121 | 101 / 315 |
| Win rate | 27.5% | 23.8% | 26.2% | 24.3% |
| Win rate needed to break even | 45.3% | 34.7% | 40.4% | 36.2% |
| Average winner / loser $ | +1.59 / -1.31 | +4.67 / -2.48 | +2.55 / -1.73 | +5.13 / -2.91 |
| Gross P/L before costs $ | +43.78 | -123.65 | -79.86 | -138.04 |
| Spread cost $ | -356.87 | -183.06 | -539.93 | -177.60 |
| Commission $ | -0.00 | -0.00 | -0.00 | -0.00 |
| Slippage $ | -198.50 | -105.00 | -303.50 | -83.00 |
| Net P/L $ | -511.59 | -411.71 | -923.29 | -398.64 |
| Net expectancy per trade $ | -0.515 | -0.783 | -0.608 | -0.958 |
| 95% range per trade (months resampled) $ | -0.617 to -0.418 | -1.154 to -0.404 | -0.754 to -0.461 | -1.410 to -0.482 |
| Profit factor | 0.46 | 0.59 | 0.52 | 0.56 |
| Largest fall, closed trades $ | 513.08 | 412.87 | 925.94 | 409.50 |
| Longest losing streak | 14 | 17 | 19 | 17 |
| AVERAGE daily net $ | -0.248 | -0.409 | -0.301 | -0.513 |
| 95% range of the daily average $ | -0.293 to -0.203 | -0.605 to -0.211 | -0.373 to -0.228 | -0.763 to -0.254 |
| MEDIAN daily net $ | +0.00 | +0.00 | +0.00 | +0.00 |
| Profitable days (of all days) | 12.0% | 11.7% | 11.9% | 12.1% |
| Losing / flat days | 31.4% / 56.5% | 35.8% / 52.5% | 32.9% / 55.2% | 35.9% / 52.0% |
| Profitable days (of days with trades) | 27.6% | 24.7% | 26.6% | 25.2% |
| Days at +$10 or more | 3 (0.1%) | 15 (1.5%) | 18 (0.6%) | 14 (1.8%) |
| Best / worst day $ | +16.44 / -8.56 | +32.98 / -9.87 | +32.98 / -9.87 | +32.98 / -10.74 |
| Days below -$10.00 (limit breaches) | 0 | 0 | 0 | 1 |
| Days stopped by the risk budget (day at -$8 or worse) | 2 | 9 | 11 | 11 |
| Largest fall of daily equity $ | 513.08 | 412.87 | 925.94 | 408.63 |
| Target / stop / time exits | 1 (0.1%) / 578 (58.2%) / 414 (41.7%) | 2 (0.4%) / 358 (68.1%) / 166 (31.6%) | 3 (0.2%) / 936 (61.6%) / 580 (38.2%) | 2 (0.5%) / 287 (69.0%) / 127 (30.5%) |
| Average holding time | 32.9 minutes | 28.3 minutes | 31.3 minutes | 27.7 minutes |
| Planned loss / planned reward, average $ | 1.69 / 9.22 | 2.87 / 23.52 | 2.10 / 14.18 | 3.20 / 26.63 |

## A (long history): setups and rejections

| step | count |
|---|---|
| excursions (|z| reached K) | 2,110 |
| stretched M5 candles blocked by the expansion filter | 12,474 |
| excursions that never got an open entry window | 427 |
| excursions with a window but no M1 reversal | 34 |
| M1 reversals (triggers) | 1,649 |
| triggers inside the test dates | 1,590 |
| rejected: entry at or after 23:30 server time | 32 |
| rejected: 5 trades already today | 0 |
| rejected: daily risk budget already used up | 0 |
| rejected: a position was already open | 0 |
| rejected: no executable price within 2 minutes | 0 |
| rejected: stop already reached at entry | 0 |
| rejected: no net profit left to VWAP | 0 |
| rejected: structural stop does not fit the daily risk budget | 39 |
| completed trades | 1,519 |

## A (long history): daily net distribution

| daily net | days | share |
|---|---|---|
| below -$10 (breach) | 0 | 0.0% |
| -$10 to -$8 | 11 | 0.4% |
| -$8 to -$5 | 44 | 1.4% |
| -$5 to -$2 | 239 | 7.8% |
| -$2 to just below $0 | 715 | 23.3% |
| exactly $0 | 1695 | 55.2% |
| above $0 to $2 | 228 | 7.4% |
| $2 to $5 | 90 | 2.9% |
| $5 to $10 | 30 | 1.0% |
| $10 to $20 | 17 | 0.6% |
| over $20 | 1 | 0.0% |

Percentiles: 5th -3.05, 25th -0.89, 50th +0.00, 75th +0.00, 95th +1.74

## A (long history): BUY and SELL (daily figures count only that side's trades)

| | BUY | SELL |
|---|---|---|
| Trading days | 3070 | 3070 |
| Days with at least one trade | 657 | 746 |
| Total trades | 699 | 820 |
| Average trades per day | 0.23 | 0.27 |
| Days with 2 to 5 trades | 1.4% | 2.3% |
| BUY / SELL | 699 / 0 | 0 / 820 |
| Winning / losing trades | 192 / 507 | 206 / 614 |
| Win rate | 27.5% | 25.1% |
| Win rate needed to break even | 42.9% | 38.3% |
| Average winner / loser $ | +2.30 / -1.73 | +2.79 / -1.73 |
| Gross P/L before costs $ | -50.33 | -29.54 |
| Spread cost $ | -246.65 | -293.28 |
| Commission $ | -0.00 | -0.00 |
| Slippage $ | -139.60 | -163.90 |
| Net P/L $ | -436.58 | -486.72 |
| Net expectancy per trade $ | -0.625 | -0.594 |
| 95% range per trade (months resampled) $ | -0.836 to -0.426 | -0.780 to -0.404 |
| Profit factor | 0.50 | 0.54 |
| Largest fall, closed trades $ | 439.05 | 514.09 |
| Longest losing streak | 14 | 19 |
| AVERAGE daily net $ | -0.142 | -0.159 |
| 95% range of the daily average $ | -0.192 to -0.096 | -0.210 to -0.106 |
| MEDIAN daily net $ | +0.00 | +0.00 |
| Profitable days (of all days) | 6.1% | 6.2% |
| Losing / flat days | 15.3% / 78.6% | 18.1% / 75.7% |
| Profitable days (of days with trades) | 28.3% | 25.6% |
| Days at +$10 or more | 7 (0.2%) | 10 (0.3%) |
| Best / worst day $ | +18.31 / -9.87 | +32.98 / -9.06 |
| Days below -$10.00 (limit breaches) | 0 | 0 |
| Days stopped by the risk budget (day at -$8 or worse) | 6 | 3 |
| Largest fall of daily equity $ | 437.07 | 514.09 |
| Target / stop / time exits | 2 (0.3%) / 423 (60.5%) / 274 (39.2%) | 1 (0.1%) / 513 (62.6%) / 306 (37.3%) |
| Average holding time | 31.1 minutes | 31.5 minutes |
| Planned loss / planned reward, average $ | 2.08 / 13.57 | 2.12 / 14.69 |

## A (long history): by volatility at entry (thirds measured on development)

| M5 ATR | trades | win % | net $ | average $ | profit factor |
|---|---|---|---|---|---|
| low (M5 ATR under $0.64) | 226 | 20.4 | -111.53 | -0.493 | 0.25 |
| middle ($0.64 to $1.06) | 412 | 28.2 | -180.66 | -0.438 | 0.42 |
| high (over $1.06) | 881 | 26.8 | -631.10 | -0.716 | 0.57 |

## A (long history): by session at entry

| session | trades | win % | net $ | average $ | profit factor |
|---|---|---|---|---|---|
| Asia 00-07 UTC | 67 | 31.3 | -8.56 | -0.128 | 0.91 |
| London 07-13 UTC | 275 | 26.9 | -150.14 | -0.546 | 0.63 |
| London + New York 13-17 UTC | 292 | 25.3 | -238.53 | -0.817 | 0.48 |
| New York 17-24 UTC | 885 | 25.9 | -526.06 | -0.594 | 0.46 |

## A (long history): by spread at entry

| spread | trades | win % | net $ | average $ | profit factor |
|---|---|---|---|---|---|
| $0.30 or less | 453 | 26.5 | -276.49 | -0.610 | 0.52 |
| $0.31-0.40 | 794 | 27.2 | -401.50 | -0.506 | 0.54 |
| $0.41-0.50 | 201 | 23.9 | -167.93 | -0.835 | 0.42 |
| over $0.50 | 71 | 19.7 | -77.37 | -1.090 | 0.61 |

## A (long history): dependence

| | value |
|---|---|
| net | -923.29 |
| without 5 best days | -1024.90 |
| without 20 best days | -1214.41 |
| without best month | -960.56 |
| best month | 2025-10 (+37.26) |
| worst month | 2025-05 (-44.65) |
| profitable months | 24 of 143 |

## A (long history): by year

| year | days | trades | net $ | average per day $ | profitable days % | worst day $ |
|---|---|---|---|---|---|---|
| 2015 | 258 | 120 | -51.15 | -0.198 | 12.4 | -3.38 |
| 2016 | 258 | 125 | -50.97 | -0.198 | 15.9 | -8.55 |
| 2017 | 257 | 108 | -61.06 | -0.238 | 9.3 | -3.22 |
| 2018 | 258 | 111 | -59.97 | -0.232 | 10.1 | -2.88 |
| 2019 | 258 | 147 | -46.92 | -0.182 | 14.7 | -4.94 |
| 2020 | 259 | 106 | -90.17 | -0.348 | 8.9 | -8.56 |
| 2021 | 258 | 131 | -88.87 | -0.344 | 9.7 | -7.09 |
| 2022 | 258 | 145 | -62.48 | -0.242 | 15.1 | -5.34 |
| 2023 | 257 | 125 | -69.32 | -0.270 | 10.5 | -7.42 |
| 2024 | 259 | 138 | -52.00 | -0.201 | 14.3 | -8.52 |
| 2025 | 258 | 149 | -117.41 | -0.455 | 13.2 | -9.40 |
| 2026 | 232 | 114 | -172.98 | -0.746 | 8.6 | -9.87 |

## A (long history): by month

| month | days | trades | net $ | average per day $ | profitable days % | worst day $ |
|---|---|---|---|---|---|---|
| 2015-01 | 21 | 8 | -6.13 | -0.292 | 4.8 | -2.84 |
| 2015-02 | 20 | 7 | -3.25 | -0.162 | 5.0 | -3.24 |
| 2015-03 | 22 | 10 | -9.40 | -0.427 | 4.5 | -2.04 |
| 2015-04 | 21 | 15 | -0.71 | -0.034 | 23.8 | -2.53 |
| 2015-05 | 21 | 7 | -0.35 | -0.017 | 14.3 | -1.69 |
| 2015-06 | 22 | 6 | -0.59 | -0.027 | 9.1 | -1.96 |
| 2015-07 | 23 | 8 | -6.23 | -0.271 | 8.7 | -2.81 |
| 2015-08 | 21 | 11 | -3.02 | -0.144 | 14.3 | -1.83 |
| 2015-09 | 22 | 7 | -5.22 | -0.237 | 4.5 | -3.38 |
| 2015-10 | 22 | 13 | -2.86 | -0.130 | 22.7 | -1.57 |
| 2015-11 | 21 | 14 | -3.82 | -0.182 | 19.0 | -1.80 |
| 2015-12 | 22 | 14 | -9.57 | -0.435 | 18.2 | -1.58 |
| 2016-01 | 20 | 9 | -1.59 | -0.079 | 15.0 | -1.90 |
| 2016-02 | 21 | 13 | -3.62 | -0.172 | 23.8 | -3.64 |
| 2016-03 | 22 | 14 | -2.07 | -0.094 | 22.7 | -1.98 |
| 2016-04 | 21 | 12 | +4.66 | +0.222 | 33.3 | -1.76 |
| 2016-05 | 22 | 8 | -6.65 | -0.302 | 9.1 | -1.73 |
| 2016-06 | 22 | 12 | -10.60 | -0.482 | 9.1 | -3.70 |
| 2016-07 | 21 | 13 | +1.09 | +0.052 | 23.8 | -2.08 |
| 2016-08 | 23 | 11 | -2.70 | -0.117 | 21.7 | -2.10 |
| 2016-09 | 22 | 9 | -6.13 | -0.279 | 13.6 | -2.63 |
| 2016-10 | 21 | 7 | -8.81 | -0.420 | 4.8 | -3.42 |
| 2016-11 | 22 | 12 | -9.09 | -0.413 | 13.6 | -8.55 |
| 2016-12 | 21 | 5 | -5.46 | -0.260 | 0.0 | -1.66 |
| 2017-01 | 21 | 8 | -2.93 | -0.140 | 4.8 | -1.88 |
| 2017-02 | 20 | 8 | -5.87 | -0.293 | 5.0 | -1.21 |
| 2017-03 | 23 | 10 | -12.06 | -0.524 | 0.0 | -2.57 |
| 2017-04 | 19 | 6 | -0.89 | -0.047 | 15.8 | -1.77 |
| 2017-05 | 23 | 10 | -4.49 | -0.195 | 13.0 | -3.03 |
| 2017-06 | 22 | 7 | -2.52 | -0.115 | 9.1 | -1.73 |
| 2017-07 | 21 | 11 | -9.12 | -0.434 | 4.8 | -2.31 |
| 2017-08 | 23 | 7 | -2.77 | -0.120 | 13.0 | -2.16 |
| 2017-09 | 21 | 9 | -11.98 | -0.570 | 0.0 | -3.22 |
| 2017-10 | 22 | 11 | -5.59 | -0.254 | 13.6 | -1.59 |
| 2017-11 | 22 | 11 | +5.02 | +0.228 | 22.7 | -1.34 |
| 2017-12 | 20 | 10 | -7.86 | -0.393 | 10.0 | -2.35 |
| 2018-01 | 22 | 7 | -3.85 | -0.175 | 4.5 | -1.56 |
| 2018-02 | 20 | 10 | -4.32 | -0.216 | 20.0 | -1.33 |
| 2018-03 | 21 | 9 | -6.37 | -0.303 | 9.5 | -1.81 |
| 2018-04 | 21 | 12 | -4.11 | -0.196 | 9.5 | -1.54 |
| 2018-05 | 23 | 8 | +0.68 | +0.030 | 17.4 | -1.08 |
| 2018-06 | 21 | 6 | -5.01 | -0.239 | 4.8 | -2.88 |
| 2018-07 | 22 | 15 | -5.80 | -0.264 | 18.2 | -1.80 |
| 2018-08 | 23 | 15 | -11.33 | -0.493 | 8.7 | -2.85 |
| 2018-09 | 20 | 7 | -5.74 | -0.287 | 5.0 | -1.75 |
| 2018-10 | 23 | 7 | -5.19 | -0.226 | 13.0 | -2.65 |
| 2018-11 | 22 | 8 | -5.32 | -0.242 | 4.5 | -1.00 |
| 2018-12 | 20 | 7 | -3.61 | -0.180 | 5.0 | -2.68 |
| 2019-01 | 22 | 12 | -9.25 | -0.420 | 0.0 | -2.15 |
| 2019-02 | 20 | 14 | -9.12 | -0.456 | 10.0 | -1.59 |
| 2019-03 | 21 | 19 | +1.27 | +0.060 | 28.6 | -1.78 |
| 2019-04 | 21 | 8 | -3.10 | -0.148 | 14.3 | -1.70 |
| 2019-05 | 23 | 10 | -5.34 | -0.232 | 13.0 | -1.77 |
| 2019-06 | 20 | 14 | -0.08 | -0.004 | 20.0 | -1.81 |
| 2019-07 | 23 | 18 | -2.22 | -0.097 | 21.7 | -2.08 |
| 2019-08 | 22 | 13 | -3.19 | -0.145 | 13.6 | -4.94 |
| 2019-09 | 21 | 9 | -1.85 | -0.088 | 9.5 | -1.67 |
| 2019-10 | 23 | 13 | -8.04 | -0.350 | 17.4 | -2.74 |
| 2019-11 | 21 | 11 | -5.23 | -0.249 | 14.3 | -2.70 |
| 2019-12 | 21 | 6 | -0.77 | -0.037 | 14.3 | -1.19 |
| 2020-01 | 22 | 14 | +6.04 | +0.275 | 18.2 | -2.16 |
| 2020-02 | 20 | 9 | +0.02 | +0.001 | 15.0 | -2.55 |
| 2020-03 | 22 | 11 | -23.91 | -1.087 | 4.5 | -8.56 |
| 2020-04 | 21 | 4 | -10.78 | -0.513 | 0.0 | -3.13 |
| 2020-05 | 21 | 5 | -12.78 | -0.609 | 0.0 | -4.45 |
| 2020-06 | 22 | 7 | +6.20 | +0.282 | 18.2 | -1.09 |
| 2020-07 | 23 | 10 | -12.00 | -0.522 | 4.3 | -3.81 |
| 2020-08 | 21 | 9 | -10.98 | -0.523 | 4.8 | -6.77 |
| 2020-09 | 22 | 9 | -0.62 | -0.028 | 13.6 | -2.46 |
| 2020-10 | 22 | 8 | -10.63 | -0.483 | 4.5 | -4.29 |
| 2020-11 | 21 | 9 | -7.83 | -0.373 | 14.3 | -6.91 |
| 2020-12 | 22 | 11 | -12.90 | -0.586 | 9.1 | -4.34 |
| 2021-01 | 20 | 9 | -15.65 | -0.782 | 5.0 | -7.09 |
| 2021-02 | 20 | 9 | -5.91 | -0.295 | 10.0 | -4.44 |
| 2021-03 | 23 | 12 | -2.41 | -0.105 | 13.0 | -3.00 |
| 2021-04 | 21 | 13 | -6.25 | -0.298 | 9.5 | -2.47 |
| 2021-05 | 21 | 9 | -6.32 | -0.301 | 9.5 | -2.81 |
| 2021-06 | 22 | 10 | -9.96 | -0.453 | 4.5 | -3.60 |
| 2021-07 | 22 | 10 | -3.86 | -0.175 | 18.2 | -1.82 |
| 2021-08 | 22 | 11 | -8.68 | -0.395 | 9.1 | -2.47 |
| 2021-09 | 22 | 11 | -5.75 | -0.261 | 13.6 | -2.49 |
| 2021-10 | 21 | 12 | -10.87 | -0.518 | 4.8 | -2.78 |
| 2021-11 | 22 | 16 | -2.85 | -0.130 | 18.2 | -2.89 |
| 2021-12 | 22 | 9 | -10.36 | -0.471 | 0.0 | -2.23 |
| 2022-01 | 21 | 12 | -2.20 | -0.105 | 19.0 | -1.61 |
| 2022-02 | 20 | 13 | +4.02 | +0.201 | 15.0 | -3.09 |
| 2022-03 | 23 | 12 | -9.74 | -0.423 | 13.0 | -2.86 |
| 2022-04 | 20 | 7 | +0.93 | +0.047 | 15.0 | -2.18 |
| 2022-05 | 22 | 15 | -3.39 | -0.154 | 13.6 | -3.10 |
| 2022-06 | 22 | 13 | -3.43 | -0.156 | 18.2 | -1.84 |
| 2022-07 | 21 | 10 | -2.26 | -0.108 | 19.0 | -3.13 |
| 2022-08 | 23 | 16 | -12.63 | -0.549 | 13.0 | -3.47 |
| 2022-09 | 22 | 13 | -5.83 | -0.265 | 13.6 | -2.16 |
| 2022-10 | 21 | 10 | -8.96 | -0.427 | 9.5 | -2.70 |
| 2022-11 | 22 | 13 | -5.13 | -0.233 | 22.7 | -3.04 |
| 2022-12 | 21 | 11 | -13.86 | -0.660 | 9.5 | -5.34 |
| 2023-01 | 21 | 10 | -11.89 | -0.566 | 0.0 | -3.07 |
| 2023-02 | 20 | 5 | -10.70 | -0.535 | 0.0 | -4.78 |
| 2023-03 | 23 | 13 | +5.62 | +0.244 | 17.4 | -4.66 |
| 2023-04 | 19 | 6 | -15.85 | -0.834 | 5.3 | -7.42 |
| 2023-05 | 23 | 13 | -12.36 | -0.537 | 8.7 | -3.27 |
| 2023-06 | 22 | 13 | +2.10 | +0.095 | 18.2 | -4.45 |
| 2023-07 | 21 | 9 | +0.05 | +0.002 | 14.3 | -1.03 |
| 2023-08 | 23 | 10 | -7.27 | -0.316 | 4.3 | -2.19 |
| 2023-09 | 21 | 11 | -6.43 | -0.306 | 4.8 | -2.38 |
| 2023-10 | 22 | 10 | -2.54 | -0.115 | 18.2 | -1.85 |
| 2023-11 | 22 | 12 | -4.65 | -0.211 | 13.6 | -2.21 |
| 2023-12 | 20 | 13 | -5.40 | -0.270 | 20.0 | -5.82 |
| 2024-01 | 22 | 8 | -8.53 | -0.388 | 4.5 | -3.43 |
| 2024-02 | 21 | 8 | +0.45 | +0.021 | 9.5 | -2.02 |
| 2024-03 | 20 | 12 | +7.09 | +0.355 | 25.0 | -1.91 |
| 2024-04 | 22 | 9 | -8.27 | -0.376 | 9.1 | -4.08 |
| 2024-05 | 23 | 13 | -19.07 | -0.829 | 8.7 | -3.89 |
| 2024-06 | 20 | 15 | -14.00 | -0.700 | 15.0 | -4.74 |
| 2024-07 | 23 | 12 | -13.70 | -0.596 | 8.7 | -4.57 |
| 2024-08 | 22 | 12 | -0.78 | -0.035 | 18.2 | -4.31 |
| 2024-09 | 21 | 13 | -9.06 | -0.431 | 14.3 | -3.93 |
| 2024-10 | 23 | 14 | +5.60 | +0.243 | 21.7 | -2.62 |
| 2024-11 | 21 | 11 | +5.67 | +0.270 | 14.3 | -8.52 |
| 2024-12 | 21 | 11 | +2.60 | +0.124 | 23.8 | -3.32 |
| 2025-01 | 22 | 10 | +0.60 | +0.027 | 13.6 | -2.26 |
| 2025-02 | 20 | 13 | -8.69 | -0.434 | 15.0 | -6.02 |
| 2025-03 | 21 | 12 | +1.50 | +0.071 | 28.6 | -6.36 |
| 2025-04 | 21 | 14 | -34.38 | -1.637 | 4.8 | -9.40 |
| 2025-05 | 22 | 15 | -44.65 | -2.030 | 9.1 | -8.81 |
| 2025-06 | 21 | 10 | +4.26 | +0.203 | 14.3 | -3.60 |
| 2025-07 | 23 | 19 | -13.18 | -0.573 | 17.4 | -3.53 |
| 2025-08 | 21 | 14 | -15.22 | -0.725 | 14.3 | -4.16 |
| 2025-09 | 22 | 15 | -19.79 | -0.900 | 13.6 | -5.37 |
| 2025-10 | 23 | 12 | +37.26 | +1.620 | 17.4 | -5.45 |
| 2025-11 | 20 | 11 | -32.19 | -1.610 | 5.0 | -8.70 |
| 2025-12 | 22 | 4 | +7.07 | +0.321 | 4.5 | -4.91 |
| 2026-01 | 21 | 11 | -29.02 | -1.382 | 4.8 | -7.94 |
| 2026-02 | 20 | 12 | -10.21 | -0.511 | 15.0 | -6.22 |
| 2026-03 | 22 | 8 | -16.78 | -0.763 | 9.1 | -9.87 |
| 2026-04 | 21 | 7 | -11.53 | -0.549 | 4.8 | -6.63 |
| 2026-05 | 21 | 10 | -34.57 | -1.646 | 0.0 | -6.60 |
| 2026-06 | 22 | 14 | -7.82 | -0.355 | 18.2 | -8.17 |
| 2026-07 | 23 | 8 | -16.08 | -0.699 | 4.3 | -6.58 |
| 2026-08 | 21 | 14 | -23.43 | -1.116 | 14.3 | -9.53 |
| 2026-09 | 22 | 10 | -24.70 | -1.123 | 4.5 | -5.93 |
| 2026-10 | 22 | 12 | +26.38 | +1.199 | 13.6 | -4.74 |
| 2026-11 | 17 | 8 | -25.22 | -1.484 | 5.9 | -7.66 |

## B (real ticks): setups and rejections

| step | count |
|---|---|
| triggers inside the tick dates | 456 |
| rejected: entry at or after 23:30 server time | 7 |
| rejected: 5 trades already today | 0 |
| rejected: daily risk budget already used up | 0 |
| rejected: a position was already open | 0 |
| rejected: no executable price within 2 minutes | 0 |
| rejected: stop already reached at entry | 0 |
| rejected: no net profit left to VWAP | 0 |
| rejected: structural stop does not fit the daily risk budget | 33 |
| completed trades | 416 |

## B (real ticks): daily net distribution

| daily net | days | share |
|---|---|---|
| below -$10 (breach) | 1 | 0.1% |
| -$10 to -$8 | 10 | 1.3% |
| -$8 to -$5 | 38 | 4.9% |
| -$5 to -$2 | 126 | 16.2% |
| -$2 to just below $0 | 104 | 13.4% |
| exactly $0 | 404 | 52.0% |
| above $0 to $2 | 31 | 4.0% |
| $2 to $5 | 30 | 3.9% |
| $5 to $10 | 19 | 2.4% |
| $10 to $20 | 13 | 1.7% |
| over $20 | 1 | 0.1% |

Percentiles: 5th -5.60, 25th -1.74, 50th +0.00, 75th +0.00, 95th +3.96

## B (real ticks): BUY and SELL (daily figures count only that side's trades)

| | BUY | SELL |
|---|---|---|
| Trading days | 777 | 777 |
| Days with at least one trade | 148 | 230 |
| Total trades | 157 | 259 |
| Average trades per day | 0.20 | 0.33 |
| Days with 2 to 5 trades | 1.2% | 3.6% |
| BUY / SELL | 157 / 0 | 0 / 259 |
| Winning / losing trades | 39 / 118 | 62 / 197 |
| Win rate | 24.8% | 23.9% |
| Win rate needed to break even | 39.4% | 34.3% |
| Average winner / loser $ | +4.84 / -3.14 | +5.30 / -2.77 |
| Gross P/L before costs $ | -83.63 | -54.41 |
| Spread cost $ | -67.05 | -110.55 |
| Commission $ | -0.00 | -0.00 |
| Slippage $ | -31.30 | -51.70 |
| Net P/L $ | -181.98 | -216.66 |
| Net expectancy per trade $ | -1.159 | -0.837 |
| 95% range per trade (months resampled) $ | -1.885 to -0.428 | -1.335 to -0.291 |
| Profit factor | 0.51 | 0.60 |
| Largest fall, closed trades $ | 191.33 | 248.70 |
| Longest losing streak | 15 | 11 |
| AVERAGE daily net $ | -0.234 | -0.279 |
| 95% range of the daily average $ | -0.398 to -0.079 | -0.460 to -0.092 |
| MEDIAN daily net $ | +0.00 | +0.00 |
| Profitable days (of all days) | 5.0% | 7.2% |
| Losing / flat days | 14.0% / 81.0% | 22.4% / 70.4% |
| Profitable days (of days with trades) | 26.4% | 24.3% |
| Days at +$10 or more | 6 (0.8%) | 8 (1.0%) |
| Best / worst day $ | +18.16 / -10.74 | +32.98 / -9.09 |
| Days below -$10.00 (limit breaches) | 1 | 0 |
| Days stopped by the risk budget (day at -$8 or worse) | 5 | 4 |
| Largest fall of daily equity $ | 190.46 | 248.70 |
| Target / stop / time exits | 1 (0.6%) / 111 (70.7%) / 45 (28.7%) | 1 (0.4%) / 176 (68.0%) / 82 (31.7%) |
| Average holding time | 25.8 minutes | 28.8 minutes |
| Planned loss / planned reward, average $ | 3.32 / 27.68 | 3.12 / 25.99 |

## B (real ticks): by volatility at entry (thirds measured on development)

| M5 ATR | trades | win % | net $ | average $ | profit factor |
|---|---|---|---|---|---|
| low (M5 ATR under $0.64) | 4 | 0.0 | -3.19 | -0.797 | 0.00 |
| middle ($0.64 to $1.06) | 13 | 23.1 | -6.97 | -0.536 | 0.47 |
| high (over $1.06) | 399 | 24.6 | -388.48 | -0.974 | 0.57 |

## B (real ticks): by session at entry

| session | trades | win % | net $ | average $ | profit factor |
|---|---|---|---|---|---|
| Asia 00-07 UTC | 29 | 24.1 | -16.06 | -0.554 | 0.80 |
| London 07-13 UTC | 98 | 22.4 | -116.52 | -1.189 | 0.55 |
| London + New York 13-17 UTC | 65 | 21.5 | -85.04 | -1.308 | 0.50 |
| New York 17-24 UTC | 224 | 25.9 | -181.02 | -0.808 | 0.55 |

## B (real ticks): by spread at entry

| spread | trades | win % | net $ | average $ | profit factor |
|---|---|---|---|---|---|
| $0.30 or less | 26 | 19.2 | -32.59 | -1.253 | 0.35 |
| $0.31-0.40 | 189 | 27.0 | -98.74 | -0.522 | 0.69 |
| $0.41-0.50 | 121 | 24.0 | -165.65 | -1.369 | 0.43 |
| over $0.50 | 80 | 20.0 | -101.66 | -1.271 | 0.60 |

## B (real ticks): dependence

| | value |
|---|---|
| net | -398.64 |
| without 5 best days | -499.97 |
| without 20 best days | -668.13 |
| without best month | -434.32 |
| best month | 2025-10 (+35.68) |
| worst month | 2025-05 (-47.02) |
| profitable months | 10 of 37 |

## B (real ticks): by year

| year | days | trades | net $ | average per day $ | profitable days % | worst day $ |
|---|---|---|---|---|---|---|
| 2023 | 29 | 15 | -2.72 | -0.094 | 20.7 | -5.85 |
| 2024 | 259 | 138 | -70.69 | -0.273 | 13.9 | -8.60 |
| 2025 | 258 | 150 | -134.05 | -0.520 | 12.8 | -9.64 |
| 2026 | 231 | 113 | -191.18 | -0.828 | 8.2 | -10.74 |

## B (real ticks): by month

| month | days | trades | net $ | average per day $ | profitable days % | worst day $ |
|---|---|---|---|---|---|---|
| 2023-11 | 9 | 2 | +3.80 | +0.422 | 22.2 | +0.00 |
| 2023-12 | 20 | 13 | -6.52 | -0.326 | 20.0 | -5.85 |
| 2024-01 | 22 | 8 | -9.11 | -0.414 | 4.5 | -3.56 |
| 2024-02 | 21 | 8 | +0.17 | +0.008 | 9.5 | -2.11 |
| 2024-03 | 20 | 12 | +6.37 | +0.319 | 25.0 | -2.01 |
| 2024-04 | 22 | 9 | -10.01 | -0.455 | 9.1 | -4.18 |
| 2024-05 | 23 | 13 | -21.05 | -0.915 | 8.7 | -3.98 |
| 2024-06 | 20 | 15 | -14.82 | -0.741 | 15.0 | -4.92 |
| 2024-07 | 23 | 12 | -14.51 | -0.631 | 8.7 | -4.68 |
| 2024-08 | 22 | 12 | -3.06 | -0.139 | 13.6 | -4.56 |
| 2024-09 | 21 | 13 | -10.82 | -0.515 | 14.3 | -4.23 |
| 2024-10 | 23 | 14 | +4.48 | +0.195 | 21.7 | -2.62 |
| 2024-11 | 21 | 11 | +0.00 | +0.000 | 14.3 | -8.60 |
| 2024-12 | 21 | 11 | +1.67 | +0.080 | 23.8 | -3.57 |
| 2025-01 | 22 | 10 | -0.30 | -0.014 | 13.6 | -2.29 |
| 2025-02 | 20 | 13 | -9.39 | -0.469 | 15.0 | -6.05 |
| 2025-03 | 21 | 12 | -0.04 | -0.002 | 23.8 | -6.54 |
| 2025-04 | 21 | 15 | -37.28 | -1.775 | 4.8 | -9.64 |
| 2025-05 | 22 | 15 | -47.02 | -2.137 | 9.1 | -9.37 |
| 2025-06 | 21 | 10 | +3.36 | +0.160 | 14.3 | -3.69 |
| 2025-07 | 23 | 19 | -14.77 | -0.642 | 17.4 | -3.65 |
| 2025-08 | 21 | 14 | -16.40 | -0.781 | 14.3 | -4.51 |
| 2025-09 | 22 | 15 | -20.61 | -0.937 | 13.6 | -5.71 |
| 2025-10 | 23 | 12 | +35.68 | +1.551 | 17.4 | -6.09 |
| 2025-11 | 20 | 11 | -33.46 | -1.673 | 5.0 | -8.89 |
| 2025-12 | 22 | 4 | +6.18 | +0.281 | 4.5 | -5.19 |
| 2026-01 | 21 | 11 | -31.00 | -1.476 | 4.8 | -8.17 |
| 2026-02 | 20 | 12 | -13.41 | -0.671 | 15.0 | -7.17 |
| 2026-03 | 22 | 7 | -19.70 | -0.895 | 4.5 | -10.74 |
| 2026-04 | 21 | 7 | -12.61 | -0.600 | 4.8 | -6.93 |
| 2026-05 | 21 | 10 | -36.05 | -1.717 | 0.0 | -7.10 |
| 2026-06 | 22 | 14 | -9.50 | -0.432 | 18.2 | -8.24 |
| 2026-07 | 23 | 8 | -16.86 | -0.733 | 4.3 | -6.78 |
| 2026-08 | 21 | 14 | -25.16 | -1.198 | 14.3 | -9.57 |
| 2026-09 | 22 | 10 | -26.56 | -1.207 | 4.5 | -6.02 |
| 2026-10 | 22 | 12 | +25.66 | +1.166 | 13.6 | -4.83 |
| 2026-11 | 16 | 8 | -25.99 | -1.624 | 6.2 | -7.84 |

## Limits

- A is candle data with one recorded spread per candle; the order of prices inside a candle is unknown (stop first). B uses real quotes but cannot show whether an order would have filled; the $0.10 slippage is an assumption.
- VWAP uses the broker's tick volume (number of price changes at this broker), not traded volume.
- The development percentiles are measured on candles; related VWAP ideas were looked at before on this history (see PLAN.md). The 95% ranges resample months and are not a forecast.
- No news filter and no spread filter (the specification has none). No demo or live order has tested this.

## Files used (SHA-256, first 16)

- engine.py: e0e57fe59f77adff
- fetch_ticks.py: f9f1a2ae5b7b4661
- frozen.json: 86d72a6e4a4f7f55
- PLAN.md: 4bf8661a2779d50c
- run_backtest.py: dd87f109e30179e6
- test_vwap_engine.py: a72707c542d39ba3

## Independent check (28 Nov 2026)
- All 416 real-tick trades were rebuilt with separate code from the raw ticks and candles (VWAP, trigger candle, entry window and expansion filter, stop, daily budget, entry tick, exit, net result): 0 mismatches. Data A's trades were not separately rebuilt.
- Cutting data A at 12 Jun 2019 and 7 Feb 2024 left every earlier trade unchanged: no look-ahead found.
- The one day below -$10 (12 Mar 2026, -$10.74): one BUY with a planned loss of $9.89; the price jumped past the stop and the exit (with slippage) was $0.95 beyond it.
- Net by exit: A stops 936 trades -$1,757.46, time exits 580 +$787.97, targets 3 +$46.20. B stops 287 -$863.52, time exits 127 +$427.06, targets 2 +$37.82.
- Tests: `research/vwap_mr/test_vwap_engine.py`, 8 passed (one test's made-up gap was first set to lose exactly $10.00 instead of more; the test value was corrected before any backtest).
