# Price-direction prediction study (plan: PLAN.md)

Read-only. 15-minute gold, 2013-2026, walk-forward by year (train on all earlier years, test on the next). Cost 0.38 per trade (spread 0.26 + slip 0.12). Profit in price units (1.00 = $1.00 for 0.01 lot).

## Horizon 1 bars (15 minutes): **INCONCLUSIVE**

Pooled accuracy 51.39% (95% lower bound 51.17%); always-up baseline 50.42%; previous-bar momentum 48.50%. Years with net profit: 0 of 8. Net total -17160, before costs 2010.

| Year | Bars | Accuracy % | Always-up % | Trades | Gross | Net after cost |
|---|---|---|---|---|---|---|
| 2019 | 23524 | 51.54 | 49.7 | 7742 | 3 | -2939 |
| 2020 | 23646 | 52.71 | 51.5 | 7540 | 513 | -2352 |
| 2021 | 23607 | 51.47 | 49.9 | 6411 | 445 | -1992 |
| 2022 | 23652 | 51.64 | 49.5 | 6381 | 278 | -2147 |
| 2023 | 23561 | 51.14 | 49.9 | 5473 | 18 | -2061 |
| 2024 | 23691 | 51.11 | 51.1 | 5384 | 204 | -1842 |
| 2025 | 23562 | 50.41 | 51.6 | 5781 | -350 | -2546 |
| 2026 | 21998 | 51.08 | 50.0 | 5735 | 899 | -1281 |

## Horizon 4 bars (60 minutes): **INCONCLUSIVE**

Pooled accuracy 51.27% (95% lower bound 50.94%); always-up baseline 50.93%; previous-bar momentum 48.79%. Years with net profit: 0 of 8. Net total -3672, before costs 413.

| Year | Bars | Accuracy % | Always-up % | Trades | Gross | Net after cost |
|---|---|---|---|---|---|---|
| 2019 | 23524 | 51.28 | 50.6 | 1651 | 86 | -541 |
| 2020 | 23646 | 52.52 | 52.3 | 1592 | -124 | -729 |
| 2021 | 23607 | 51.13 | 49.9 | 1381 | 335 | -189 |
| 2022 | 23652 | 51.15 | 49.5 | 1384 | 180 | -346 |
| 2023 | 23561 | 51.41 | 50.2 | 1195 | -38 | -492 |
| 2024 | 23691 | 51.34 | 52.6 | 1106 | 382 | -39 |
| 2025 | 23562 | 51.21 | 53.1 | 1186 | 108 | -343 |
| 2026 | 21995 | 50.03 | 49.2 | 1255 | -517 | -994 |

## Horizon 16 bars (240 minutes): **INCONCLUSIVE**

Pooled accuracy 50.26% (95% lower bound 49.65%); always-up baseline 51.60%; previous-bar momentum 49.66%. Years with net profit: 4 of 8. Net total -89, before costs 815.

| Year | Bars | Accuracy % | Always-up % | Trades | Gross | Net after cost |
|---|---|---|---|---|---|---|
| 2019 | 23524 | 48.82 | 51.9 | 356 | -58 | -193 |
| 2020 | 23646 | 50.08 | 53.4 | 389 | 367 | 219 |
| 2021 | 23607 | 51.53 | 50.5 | 244 | 120 | 27 |
| 2022 | 23652 | 49.73 | 48.7 | 293 | -44 | -156 |
| 2023 | 23561 | 51.31 | 50.0 | 222 | 35 | -50 |
| 2024 | 23691 | 51.29 | 54.4 | 224 | 217 | 132 |
| 2025 | 23562 | 50.63 | 55.2 | 281 | 501 | 395 |
| 2026 | 21983 | 48.57 | 48.4 | 369 | -323 | -464 |

## Limits

- Only past data of each test year's start was used for training; features use closed bars only.
- Simple models (logistic regression). More complex models were not tried, to avoid searching until something fits.
- Nothing was changed, deployed or approved.