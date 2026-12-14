# Volatility prediction and MA-cross filter (plan: PLAN2.md)

Read-only; 15-minute gold 2013-2026; walk-forward by year (train on earlier years, test the next).

## Part 1: next-hour volatility: **PASS**

Model beats the better baseline in 8 of 8 years. Mean R-squared: model 0.617, last-4-bars 0.442, same-hour average 0.200.
The third of hours the model calls most volatile actually moved on average 2.64 times as much as the third it calls quietest.

| Year | R2 model | R2 last 4 bars | R2 same-hour | Correlation | Top third / bottom third move |
|---|---|---|---|---|---|
| 2019.0 | 0.632 | 0.537 | 0.335 | 0.796 | 2.92 |
| 2020.0 | 0.662 | 0.438 | -0.096 | 0.814 | 2.91 |
| 2021.0 | 0.589 | 0.470 | 0.424 | 0.770 | 2.51 |
| 2022.0 | 0.609 | 0.480 | 0.299 | 0.781 | 2.46 |
| 2023.0 | 0.603 | 0.499 | 0.393 | 0.778 | 2.55 |
| 2024.0 | 0.612 | 0.479 | 0.268 | 0.783 | 2.49 |
| 2025.0 | 0.661 | 0.427 | 0.026 | 0.813 | 2.87 |
| 2026.0 | 0.565 | 0.208 | -0.047 | 0.753 | 2.41 |

## Part 2: filter for M15 EMA 9/21 crosses (hold 8 bars = 2 h, cost 0.38): **INCONCLUSIVE**

All crosses: 8510 trades, net -2759. Filtered: 762 trades, net -228, profitable years 1 of 8. Mean net per filtered trade -0.299 (95% range -1.848 to 1.218).

| Year | All crosses | All net | Filtered | Filtered net | Filtered mean | Filtered win % | Cut-off |
|---|---|---|---|---|---|---|---|
| 2019.0 | 1070.0 | -435 | 0.0 | 0 | 0.00 | 0 | 0.00 |
| 2020.0 | 1133.0 | -358 | 0.0 | 0 | 0.00 | 0 | 0.02 |
| 2021.0 | 1078.0 | -429 | 0.0 | 0 | 0.00 | 0 | 0.00 |
| 2022.0 | 1044.0 | -462 | 0.0 | 0 | 0.00 | 0 | 0.00 |
| 2023.0 | 1099.0 | -631 | 0.0 | 0 | 0.00 | 0 | 0.00 |
| 2024.0 | 1085.0 | -478 | 3.0 | 15 | 5.07 | 67 | 0.00 |
| 2025.0 | 1027.0 | -729 | 240.0 | -142 | -0.59 | 45 | 0.00 |
| 2026.0 | 974.0 | 761 | 519.0 | -101 | -0.20 | 48 | 0.00 |

## Limits

- M15 only (13 years); the real bots trade M1/M5, so this only hints at what could work there.
- Linear models, one fixed hold of 8 bars, no stop; nothing was tuned on a test year.
- Nothing was changed, deployed or approved.