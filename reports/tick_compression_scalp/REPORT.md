# TCS: micro-compression + tick-speed breakout, XAUUSD 0.01 lot

## VERDICT: INCONCLUSIVE

- Sample: 145 validation trades, 78 BUY, 67 SELL (need 300 / 100 / 100): **not met**
- 1. Gross average in validation -0.275, lower 95% bound -0.526 (both must be above 0): **not met**
- 2. Net average above 0: development -0.443, validation -0.660: **not met**
- 3. Validation profit factor 0.46 (need 1.25): **not met**
- 4. Without best 5 days -121.20; without best 10 trades -144.03 (both above 0): **not met**
- 5. Positive months 3 of 14, quarters 0 of 6 (more than half of each): **not met**
- 6. Days below -$10.00: development 0, validation 0: **met**

## Does the tick filter add edge over the same tight range without it? **NOT SHOWN** (rule in PLAN.md 6b)

| Data | filtered net average | baseline net average | difference | 95% range of difference | gross difference | 95% range |
|---|---|---|---|---|---|---|
| dev main | -0.443 | -0.516 | +0.073 | -0.080 to +0.282 | +0.073 | -0.079 to +0.281 |
| validation main (Ultra Low) | -0.660 | -0.565 | -0.095 | -0.425 to +0.273 | -0.112 | -0.447 to +0.263 |

Rules frozen before the first run: `research/tick_compression_scalp/PLAN.md`, `freeze.json`. Development measurements: `DEV_MEASURE.md`. Feed check: `FEED_CHECK.md`.

## Data runs

- **dev main:** 93,464,817 quotes, 17 Nov 2023 to 31 Jul 2025 (server dates), 439 session days
- **dev raw Standard:** 93,464,817 quotes, 17 Nov 2023 to 31 Jul 2025 (server dates), 439 session days
- **validation main (Ultra Low):** 115,911,708 quotes, 18 Aug 2025 to 27 Nov 2026 (server dates), 332 session days
- **validation Standard:** 115,776,400 quotes, 18 Aug 2025 to 27 Nov 2026 (server dates), 332 session days
- Forward period from 28 Nov 2026: not opened.

## Filtered strategy (slippage $0.10)

| | dev main | dev raw Standard | validation main (Ultra Low) | validation Standard |
|---|---|---|---|---|
| Session days | 439 | 439 | 332 | 332 |
| Trades | 602 | 597 | 145 | 129 |
| BUY / SELL | 287 / 315 | 283 / 314 | 78 / 67 | 68 / 61 |
| Winning / losing / zero trades | 173 / 427 / 2 | 146 / 449 / 2 | 46 / 98 / 1 | 33 / 96 / 0 |
| Win rate | 28.7% | 24.5% | 31.7% | 25.6% |
| GROSS average, mid to mid $ | +0.016 | -0.002 | -0.275 | -0.456 |
| Gross 95% range $ | -0.120 to +0.187 | -0.133 to +0.153 | -0.526 to +0.050 | -0.746 to -0.287 |
| Gross total $ | +9.70 | -1.30 | -39.82 | -58.83 |
| Spread cost $ | -156.52 | -222.39 | -27.02 | -57.46 |
| Slippage $ | -120.10 | -119.10 | -28.90 | -25.80 |
| Commission $ | 0.00 | 0.00 | 0.00 | 0.00 |
| NET total $ | -266.92 | -342.80 | -95.74 | -142.10 |
| NET average per trade $ | -0.443 | -0.574 | -0.660 | -1.102 |
| Net 95% range $ | -0.580 to -0.272 | -0.706 to -0.418 | -0.907 to -0.351 | -1.416 to -0.935 |
| Profit factor | 0.41 | 0.31 | 0.46 | 0.19 |
| Average winner / loser $ | +1.07 / -1.06 | +1.07 / -1.11 | +1.78 / -1.81 | +1.03 / -1.83 |
| Median planned risk R $ | 1.96 | 2.06 | 3.06 | 3.14 |
| Average result in R | -0.240 | -0.286 | -0.251 | -0.377 |
| Largest fall, closed trades $ | 273.64 | 345.06 | 98.02 | 142.10 |
| Longest losing streak | 19 | 18 | 7 | 16 |
| Average holding time | 5.9 min | 5.6 min | 6.1 min | 5.4 min |
| Trades per session day | 1.37 | 1.36 | 0.44 | 0.39 |
| AVERAGE net per session day $ | -0.608 | -0.781 | -0.288 | -0.428 |
| Median day $ | -0.16 | -0.30 | +0.00 | +0.00 |
| Profitable / losing / zero days | 15.9% / 52.4% / 31.7% | 13.4% / 54.4% / 32.1% | 7.5% / 18.1% / 74.4% | 3.6% / 18.1% / 78.3% |
| Days at +$10 or more | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) |
| Best / worst day $ | +7.93 / -5.97 | +6.16 / -6.30 | +7.79 / -7.89 | +3.31 / -5.97 |
| Days below -$10.00 | 0 | 0 | 0 | 0 |
| Days with 0 / 1 / 2-5 / over 5 trades | 139 / 128 / 165 / 7 | 141 / 128 / 163 / 7 | 247 / 53 / 32 / 0 | 260 / 43 / 28 / 1 |
| Exits | stall 429, stop 81, time limit 50, trail stop 39, target 3 | stall 447, stop 79, time limit 40, trail stop 28, target 3 | stall 75, stop 36, trail stop 18, time limit 14, breakeven stop 1, target 1 | stall 78, stop 32, trail stop 10, time limit 8, breakeven stop 1 |
| Worst trade $ | -3.93 | -3.98 | -4.12 | -4.26 |

## Baseline without the tick filters (slippage $0.10)

| | dev main | dev raw Standard | validation main (Ultra Low) | validation Standard |
|---|---|---|---|---|
| Session days | 439 | 439 | 332 | 332 |
| Trades | 2299 | 2271 | 946 | 733 |
| BUY / SELL | 1123 / 1176 | 1119 / 1152 | 484 / 462 | 382 / 351 |
| Winning / losing / zero trades | 637 / 1653 / 9 | 577 / 1690 / 4 | 340 / 598 / 8 | 212 / 518 / 3 |
| Win rate | 27.7% | 25.4% | 35.9% | 28.9% |
| GROSS average, mid to mid $ | -0.057 | -0.050 | -0.163 | -0.155 |
| Gross 95% range $ | -0.123 to +0.008 | -0.101 to +0.002 | -0.334 to -0.003 | -0.318 to -0.011 |
| Gross total $ | -130.37 | -112.62 | -153.82 | -113.64 |
| Spread cost $ | -597.74 | -839.93 | -192.34 | -347.61 |
| Slippage $ | -458.50 | -453.10 | -188.20 | -146.10 |
| Commission $ | 0.00 | 0.00 | 0.00 | 0.00 |
| NET total $ | -1186.61 | -1405.65 | -534.37 | -607.36 |
| NET average per trade $ | -0.516 | -0.619 | -0.565 | -0.829 |
| Net 95% range $ | -0.583 to -0.451 | -0.673 to -0.565 | -0.743 to -0.395 | -1.006 to -0.677 |
| Profit factor | 0.39 | 0.32 | 0.55 | 0.40 |
| Average winner / loser $ | +1.19 / -1.17 | +1.12 / -1.22 | +1.91 / -1.98 | +1.88 / -1.94 |
| Median planned risk R $ | 1.95 | 2.06 | 3.42 | 3.47 |
| Average result in R | -0.265 | -0.301 | -0.174 | -0.248 |
| Largest fall, closed trades $ | 1188.04 | 1406.73 | 540.03 | 611.91 |
| Longest losing streak | 22 | 22 | 14 | 14 |
| Average holding time | 5.8 min | 5.6 min | 6.4 min | 6.0 min |
| Trades per session day | 5.24 | 5.17 | 2.85 | 2.21 |
| AVERAGE net per session day $ | -2.703 | -3.202 | -1.610 | -1.829 |
| Median day $ | -2.70 | -3.25 | -0.43 | -0.96 |
| Profitable / losing / zero days | 18.2% / 80.2% / 1.6% | 14.4% / 83.6% / 2.1% | 24.4% / 54.2% / 21.4% | 15.7% / 57.2% / 27.1% |
| Days at +$10 or more | 1 (0.2%) | 1 (0.2%) | 5 (1.5%) | 2 (0.6%) |
| Best / worst day $ | +12.72 / -9.85 | +11.46 / -9.89 | +15.36 / -9.95 | +19.70 / -9.85 |
| Days below -$10.00 | 0 | 0 | 0 | 0 |
| Days with 0 / 1 / 2-5 / over 5 trades | 7 / 13 / 236 / 183 | 7 / 14 / 237 / 181 | 71 / 52 / 152 / 57 | 90 / 75 / 134 / 33 |
| Exits | stall 1442, stop 462, trail stop 198, time limit 176, target 13, breakeven stop 8 | stall 1499, stop 447, trail stop 154, time limit 154, target 11, breakeven stop 6 | stall 478, stop 216, trail stop 137, time limit 98, target 10, breakeven stop 7 | stall 421, stop 167, trail stop 77, time limit 60, target 5, breakeven stop 3 |
| Worst trade $ | -4.16 | -4.24 | -7.78 | -5.44 |

## Slippage sensitivity

| Data | variant | slippage | trades | net total $ | net average $ | PF | gross average $ | average per day $ |
|---|---|---|---|---|---|---|---|---|
| dev main | filtered | 0.00 | 606 | -153.94 | -0.254 | 0.60 | +0.006 | -0.351 |
| dev main | filtered | 0.10 | 602 | -266.92 | -0.443 | 0.41 | +0.016 | -0.608 |
| dev main | filtered | 0.15 | 598 | -329.20 | -0.551 | 0.33 | +0.009 | -0.750 |
| dev main | baseline | 0.00 | 2330 | -808.09 | -0.347 | 0.53 | -0.087 | -1.841 |
| dev main | baseline | 0.10 | 2299 | -1186.61 | -0.516 | 0.39 | -0.057 | -2.703 |
| dev main | baseline | 0.15 | 2271 | -1399.97 | -0.616 | 0.32 | -0.057 | -3.189 |
| dev raw Standard | filtered | 0.00 | 608 | -219.29 | -0.361 | 0.49 | +0.012 | -0.500 |
| dev raw Standard | filtered | 0.10 | 597 | -342.80 | -0.574 | 0.31 | -0.002 | -0.781 |
| dev raw Standard | filtered | 0.15 | 593 | -406.13 | -0.685 | 0.25 | -0.013 | -0.925 |
| dev raw Standard | baseline | 0.00 | 2320 | -999.75 | -0.431 | 0.45 | -0.061 | -2.277 |
| dev raw Standard | baseline | 0.10 | 2271 | -1405.65 | -0.619 | 0.32 | -0.050 | -3.202 |
| dev raw Standard | baseline | 0.15 | 2238 | -1617.41 | -0.723 | 0.26 | -0.054 | -3.684 |
| validation main (Ultra Low) | filtered | 0.00 | 157 | -82.08 | -0.523 | 0.55 | -0.334 | -0.247 |
| validation main (Ultra Low) | filtered | 0.10 | 145 | -95.74 | -0.660 | 0.46 | -0.275 | -0.288 |
| validation main (Ultra Low) | filtered | 0.15 | 139 | -114.81 | -0.826 | 0.37 | -0.341 | -0.346 |
| validation main (Ultra Low) | baseline | 0.00 | 1060 | -385.35 | -0.364 | 0.70 | -0.158 | -1.161 |
| validation main (Ultra Low) | baseline | 0.10 | 946 | -534.37 | -0.565 | 0.55 | -0.163 | -1.610 |
| validation main (Ultra Low) | baseline | 0.15 | 878 | -583.58 | -0.665 | 0.48 | -0.164 | -1.758 |
| validation Standard | filtered | 0.00 | 147 | -111.38 | -0.758 | 0.39 | -0.307 | -0.335 |
| validation Standard | filtered | 0.10 | 129 | -142.10 | -1.102 | 0.19 | -0.456 | -0.428 |
| validation Standard | filtered | 0.15 | 123 | -143.22 | -1.164 | 0.18 | -0.422 | -0.431 |
| validation Standard | baseline | 0.00 | 879 | -583.69 | -0.664 | 0.48 | -0.184 | -1.758 |
| validation Standard | baseline | 0.10 | 733 | -607.36 | -0.829 | 0.40 | -0.155 | -1.829 |
| validation Standard | baseline | 0.15 | 672 | -611.26 | -0.910 | 0.35 | -0.140 | -1.841 |

## Outliers and consistency (filtered, slippage $0.10)

| | dev main | dev raw Standard | validation main (Ultra Low) | validation Standard |
|---|---|---|---|---|
| net | -266.92 | -342.80 | -95.74 | -142.10 |
| without_best_5_days | -297.49 | -369.46 | -121.20 | -154.09 |
| without_best_10_trades | -320.58 | -394.13 | -144.03 | -164.87 |
| positive_months | 1 | 1 | 3 | 1 |
| months | 21 | 21 | 14 | 15 |
| positive_quarters | 1 | 0 | 0 | 0 |
| quarters | 8 | 8 | 6 | 6 |
| best_month | +25.95 | +16.64 | +2.74 | +1.72 |
| worst_month | -24.04 | -28.08 | -31.06 | -31.46 |

## dev main: by side

| side | trades | win % | gross $ | net $ | net average $ | PF |
|---|---|---|---|---|---|---|
| BUY | 287 | 29.3 | +2.94 | -128.98 | -0.449 | 0.36 |
| SELL | 315 | 28.3 | +6.76 | -137.94 | -0.438 | 0.45 |

## dev main: by session

| session | trades | win % | gross $ | net $ | net average $ | PF |
|---|---|---|---|---|---|---|
| London window | 494 | 27.7 | +6.67 | -220.37 | -0.446 | 0.41 |
| New York window | 108 | 33.3 | +3.03 | -46.55 | -0.431 | 0.41 |

## dev main: by exit

| exit | trades | win % | gross $ | net $ | net average $ | PF |
|---|---|---|---|---|---|---|
| stall | 429 | 22.6 | -47.59 | -244.93 | -0.571 | 0.11 |
| stop | 81 | 0.0 | -126.75 | -164.01 | -2.025 | 0.00 |
| target | 3 | 100.0 | +16.05 | +14.97 | +4.990 | inf |
| time limit | 50 | 68.0 | +75.50 | +52.50 | +1.050 | 5.42 |
| trail stop | 39 | 100.0 | +92.49 | +74.54 | +1.911 | inf |

## dev main: by planned risk

| planned risk | trades | win % | gross $ | net $ | net average $ | PF |
|---|---|---|---|---|---|---|
| $1.50-2.00 | 186 | 22.6 | -13.45 | -98.91 | -0.532 | 0.24 |
| $2.00-3.00 | 209 | 31.6 | -1.17 | -97.21 | -0.465 | 0.45 |
| $3.00-4.00 | 78 | 39.7 | +11.94 | -23.94 | -0.307 | 0.69 |
| R up to $1.50 | 129 | 26.4 | +12.38 | -46.87 | -0.363 | 0.31 |

## dev main: by quarter

| quarter | trades | win % | gross $ | net $ | net average $ | PF |
|---|---|---|---|---|---|---|
| 2023Q4 | 46 | 32.6 | -2.49 | -23.65 | -0.514 | 0.17 |
| 2024Q1 | 134 | 23.9 | +9.46 | -52.09 | -0.389 | 0.26 |
| 2024Q2 | 112 | 30.4 | -0.82 | -52.24 | -0.466 | 0.37 |
| 2024Q3 | 57 | 24.6 | -0.88 | -27.10 | -0.475 | 0.33 |
| 2024Q4 | 53 | 15.1 | -24.72 | -49.10 | -0.926 | 0.09 |
| 2025Q1 | 72 | 25.0 | -15.48 | -48.60 | -0.675 | 0.19 |
| 2025Q2 | 91 | 42.9 | +46.87 | +5.11 | +0.056 | 1.06 |
| 2025Q3 | 37 | 35.1 | -2.24 | -19.27 | -0.521 | 0.37 |

## dev main: by month

| month | trades | win % | gross $ | net $ | net average $ | PF |
|---|---|---|---|---|---|---|
| 2023-11 | 7 | 28.6 | -0.61 | -3.83 | -0.547 | 0.27 |
| 2023-12 | 39 | 33.3 | -1.88 | -19.82 | -0.508 | 0.14 |
| 2024-01 | 42 | 28.6 | +0.69 | -18.63 | -0.444 | 0.16 |
| 2024-02 | 57 | 17.5 | +3.37 | -22.75 | -0.399 | 0.26 |
| 2024-03 | 35 | 28.6 | +5.40 | -10.71 | -0.306 | 0.36 |
| 2024-04 | 41 | 36.6 | +3.51 | -15.25 | -0.372 | 0.48 |
| 2024-05 | 39 | 25.6 | -5.76 | -23.70 | -0.608 | 0.23 |
| 2024-06 | 32 | 28.1 | +1.43 | -13.30 | -0.415 | 0.42 |
| 2024-07 | 22 | 27.3 | +1.54 | -8.58 | -0.390 | 0.45 |
| 2024-08 | 20 | 20.0 | -1.21 | -10.41 | -0.521 | 0.25 |
| 2024-09 | 15 | 26.7 | -1.21 | -8.11 | -0.541 | 0.26 |
| 2024-10 | 18 | 27.8 | -0.99 | -9.27 | -0.515 | 0.25 |
| 2024-11 | 9 | 0.0 | -11.66 | -15.80 | -1.756 | 0.00 |
| 2024-12 | 26 | 11.5 | -12.08 | -24.04 | -0.924 | 0.07 |
| 2025-01 | 13 | 15.4 | -4.64 | -10.62 | -0.817 | 0.08 |
| 2025-02 | 35 | 28.6 | -3.14 | -19.24 | -0.550 | 0.32 |
| 2025-03 | 24 | 25.0 | -7.70 | -18.74 | -0.781 | 0.08 |
| 2025-04 | 19 | 42.1 | +3.92 | -4.82 | -0.253 | 0.78 |
| 2025-05 | 38 | 34.2 | +1.45 | -16.03 | -0.422 | 0.61 |
| 2025-06 | 34 | 52.9 | +41.49 | +25.95 | +0.763 | 2.19 |
| 2025-07 | 37 | 35.1 | -2.24 | -19.27 | -0.521 | 0.37 |

## dev main: daily net distribution

| daily net $ | days |
|---|---|
| below -10 | 0 |
| -10 to -7.5 | 0 |
| -7.5 to -5 | 5 |
| -5 to -2 | 68 |
| -2 to 0 | 157 |
| zero | 139 |
| 0 to 2 | 53 |
| 2 to 5 | 8 |
| 5 to 10 | 9 |
| over 10 | 0 |

## validation main (Ultra Low): by side

| side | trades | win % | gross $ | net $ | net average $ | PF |
|---|---|---|---|---|---|---|
| BUY | 78 | 37.2 | -12.35 | -42.34 | -0.543 | 0.52 |
| SELL | 67 | 25.4 | -27.47 | -53.40 | -0.797 | 0.40 |

## validation main (Ultra Low): by session

| session | trades | win % | gross $ | net $ | net average $ | PF |
|---|---|---|---|---|---|---|
| London window | 119 | 31.9 | -28.02 | -73.58 | -0.618 | 0.47 |
| New York window | 26 | 30.8 | -11.80 | -22.16 | -0.852 | 0.45 |

## validation main (Ultra Low): by exit

| exit | trades | win % | gross $ | net $ | net average $ | PF |
|---|---|---|---|---|---|---|
| breakeven stop | 1 | 0.0 | +0.27 | -0.09 | -0.090 | 0.00 |
| stall | 75 | 25.3 | -33.64 | -62.99 | -0.840 | 0.13 |
| stop | 36 | 0.0 | -88.59 | -102.51 | -2.848 | 0.00 |
| target | 1 | 100.0 | +5.80 | +5.52 | +5.520 | inf |
| time limit | 14 | 57.1 | +30.11 | +24.98 | +1.784 | 10.25 |
| trail stop | 18 | 100.0 | +46.23 | +39.35 | +2.186 | inf |

## validation main (Ultra Low): by planned risk

| planned risk | trades | win % | gross $ | net $ | net average $ | PF |
|---|---|---|---|---|---|---|
| $1.50-2.00 | 20 | 10.0 | -7.78 | -14.76 | -0.738 | 0.30 |
| $2.00-3.00 | 48 | 35.4 | -6.42 | -24.19 | -0.504 | 0.51 |
| $3.00-4.00 | 77 | 35.1 | -25.62 | -56.79 | -0.738 | 0.47 |

## validation main (Ultra Low): by quarter

| quarter | trades | win % | gross $ | net $ | net average $ | PF |
|---|---|---|---|---|---|---|
| 2025Q3 | 56 | 21.4 | -29.12 | -49.25 | -0.879 | 0.22 |
| 2025Q4 | 37 | 35.1 | -2.54 | -16.02 | -0.433 | 0.66 |
| 2026Q1 | 9 | 44.4 | +0.49 | -2.67 | -0.297 | 0.74 |
| 2026Q2 | 5 | 20.0 | -9.04 | -11.27 | -2.254 | 0.01 |
| 2026Q3 | 15 | 40.0 | -0.58 | -7.13 | -0.475 | 0.65 |
| 2026Q4 | 23 | 43.5 | +0.96 | -9.40 | -0.409 | 0.63 |

## validation main (Ultra Low): by month

| month | trades | win % | gross $ | net $ | net average $ | PF |
|---|---|---|---|---|---|---|
| 2025-08 | 31 | 12.9 | -20.14 | -31.06 | -1.002 | 0.11 |
| 2025-09 | 25 | 32.0 | -8.99 | -18.19 | -0.728 | 0.36 |
| 2025-10 | 10 | 40.0 | -0.53 | -4.22 | -0.422 | 0.65 |
| 2025-11 | 10 | 30.0 | +6.30 | +2.74 | +0.274 | 1.30 |
| 2025-12 | 17 | 35.3 | -8.31 | -14.54 | -0.855 | 0.43 |
| 2026-01 | 6 | 33.3 | -2.19 | -4.31 | -0.718 | 0.37 |
| 2026-02 | 3 | 66.7 | +2.69 | +1.64 | +0.547 | 1.46 |
| 2026-05 | 3 | 33.3 | -5.44 | -6.76 | -2.253 | 0.01 |
| 2026-06 | 2 | 0.0 | -3.60 | -4.51 | -2.255 | 0.00 |
| 2026-07 | 4 | 50.0 | -0.01 | -1.71 | -0.428 | 0.61 |
| 2026-08 | 7 | 42.9 | -4.26 | -7.40 | -1.057 | 0.29 |
| 2026-09 | 4 | 25.0 | +3.70 | +1.98 | +0.495 | 1.34 |
| 2026-10 | 18 | 50.0 | +5.28 | -2.81 | -0.156 | 0.84 |
| 2026-11 | 5 | 20.0 | -4.31 | -6.59 | -1.318 | 0.11 |

## validation main (Ultra Low): daily net distribution

| daily net $ | days |
|---|---|
| below -10 | 0 |
| -10 to -7.5 | 1 |
| -7.5 to -5 | 2 |
| -5 to -2 | 31 |
| -2 to 0 | 26 |
| zero | 247 |
| 0 to 2 | 13 |
| 2 to 5 | 10 |
| 5 to 10 | 2 |
| over 10 | 0 |

## Funnel (slippage $0.10)

| | dev main filtered | dev main baseline | dev raw Standard filtered | dev raw Standard baseline | validation main (Ultra Low) filtered | validation main (Ultra Low) baseline | validation Standard filtered | validation Standard baseline |
|---|---|---|---|---|---|---|---|---|
| compression boxes armed | 6763 | 3389 | 6786 | 3452 | 8664 | 6282 | 8741 | 6856 |
| no break within 5 minutes | 847 | 437 | 853 | 444 | 1260 | 939 | 1272 | 1022 |
| break without a tick-filter signal | 5234 | 0 | 5247 | 0 | 6927 | 0 | 6990 | 0 |
| signal: no quote soon enough to enter | 1 | 7 | 1 | 11 | 0 | 0 | 0 | 2 |
| signal: outside the session at entry | 15 | 50 | 15 | 51 | 11 | 67 | 8 | 72 |
| signal: news block | 8 | 30 | 8 | 30 | 3 | 35 | 3 | 36 |
| signal: spread above $0.35 | 0 | 0 | 0 | 0 | 3 | 39 | 0 | 0 |
| signal: daily stop (-$7.50) reached | 0 | 249 | 0 | 293 | 0 | 189 | 0 | 184 |
| signal: stop already reached at entry | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| signal: planned loss above $4.00 | 56 | 294 | 65 | 319 | 315 | 3969 | 339 | 4754 |
| signal: would not fit the -$10 day limit | 0 | 23 | 0 | 33 | 0 | 98 | 0 | 53 |
| signal: data ended before the exit | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| completed trades | 602 | 2299 | 597 | 2271 | 145 | 946 | 129 | 733 |

## Limits

- Quotes are not trades: 'direction pressure' is mid-price upticks and downticks, not order flow. Real fills, queueing and rejections cannot be tested; slippage is an assumption.
- Development 'main' uses a modelled $0.26 spread around the Standard mid. The two feeds share almost the same quote stream, so the Standard validation run is a cost comparison, not independent evidence.
- The validation dates were used by earlier studies of other rules. No result of this rule set existed before this run.
- The news calendar holds only NFP, CPI, FOMC and ISM. Swap is not included (trades last at most 15 minutes).

## Checks
- Unit tests `research/tick_compression_scalp/test_tcs_engine.py`: 13 passed. The first run had 4 failures caused by the made-up test data (too few quotes or signals, a cut inside the warm-up); only the test data changed, before any run on real data.
- Independent rebuild without engine code (`REBUILD_CHECK.md`): 3,992 trades (validation main filtered 145 and baseline 946; development main filtered 602 and baseline 2,299): 0 discrepancies. The Standard comparison and raw development runs and the other slippage levels were not separately rebuilt.
- Look-ahead cut on real validation quotes: filtered, data cut at 2025-11-12 15:37: 73 earlier trades identical: True.
- Look-ahead cut on real validation quotes: filtered, data cut at 2026-07-08 10:11: 108 earlier trades identical: True.
- Look-ahead cut on real validation quotes: baseline, data cut at 2025-11-12 15:37: 283 earlier trades identical: True.
- Look-ahead cut on real validation quotes: baseline, data cut at 2026-07-08 10:11: 605 earlier trades identical: True.
- Frozen plan, engine and thresholds unchanged since before the first run: True.
