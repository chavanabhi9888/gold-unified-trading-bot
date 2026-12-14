# Best stop-trailing pattern per timeframe, 2015-2022

Rules: research/ma_trail_all_tf/PLAN.md. Chosen on 2015-2019, checked on 2020-2022. $ per trade at 0.01 lot, today's volatility.

| tf | choice | stop ATR (about $) | target R | trail | arm R | trades | win % 15-19 | $ 15-19 | win % 20-22 | $ 20-22 | avg win 20-22 | avg loss 20-22 | years positive |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| M1 | most money | 4 ($7) | 0 | atr1 | 1 | 49615 | 48 | -0.01 | 47 | -0.29 | +6.36 | -6.23 | 2/8 |
| M1 | most winners | 4 ($7) | 1 | atr1 | 0.5 | 61082 | 61 | -0.18 | 60 | -0.37 | +3.65 | -6.51 | 0/8 |
| M1 | patterns positive in both periods | 0 of 272 | | | | | | | | | | | |
| M5 | most money | 3 ($14) | 0 | none | 0 | 10967 | 26 | +0.51 | 24 | -0.41 | +29.03 | -9.75 | 4/8 |
| M5 | most winners | 2 ($9) | 1 | atr1 | 0.5 | 10967 | 59 | -0.18 | 58 | -0.45 | +4.88 | -7.69 | 1/8 |
| M5 | patterns positive in both periods | 0 of 272 | | | | | | | | | | | |
| M15 | most money | 4 ($34) | 0 | be | 0.5 | 3583 | 53 | +1.59 | 49 | +0.51 | +20.46 | -18.64 | 7/8 |
| M15 | most winners | 2 ($17) | 1 | be | 0.5 | 3583 | 60 | -0.27 | 59 | -0.86 | +8.06 | -13.77 | 2/8 |
| M15 | patterns positive in both periods | 13 of 272 | | | | | | | | | | | |
| M30 | most money | 1.5 ($18) | 0 | be | 0.5 | 1843 | 59 | +2.32 | 61 | +2.00 | +13.25 | -15.42 | 6/8 |
| M30 | most winners | 2 ($25) | 0 | be | 0.5 | 1843 | 60 | +1.46 | 62 | +2.70 | +16.63 | -19.70 | 7/8 |
| M30 | patterns positive in both periods | 108 of 272 | | | | | | | | | | | |
| H1 | most money | 3 ($54) | 0 | none | 0 | 926 | 27 | +0.51 | 28 | +5.84 | +105.78 | -33.68 | 5/8 |
| H1 | most winners | 2 ($36) | 1 | be | 0.5 | 926 | 58 | -1.15 | 61 | +1.18 | +19.62 | -27.45 | 3/8 |
| H1 | patterns positive in both periods | 1 of 272 | | | | | | | | | | | |
| H4 | most money | 3 ($110) | 0 | be | 1 | 249 | 41 | +16.65 | 40 | +8.01 | +130.10 | -74.84 | 6/8 |
| H4 | most winners | 3 ($110) | 0 | be | 0.5 | 249 | 55 | +7.61 | 54 | +0.16 | +64.14 | -75.72 | 5/8 |
| H4 | patterns positive in both periods | 40 of 272 | | | | | | | | | | | |

## Robustness of the passing choices

| tf, stop ATR | trades | per year | win % | $ per trade | after swap | 95% range (after swap) | total | total without 10 best | BUY $ | SELL $ | worst fall | losses in a row | held (days, median) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| M15, 4 | 3583 | 448 | 52 | +1.18 | +1.02 | -0.21 to +2.32 | +3669 | -55 | +2.11 | -0.06 | -1304 | 12 | 0.19 |
| M30, 1.5 | 1843 | 230 | 58 | +2.21 | +2.04 | +0.27 to +4.01 | +3754 | -66 | +2.84 | +1.23 | -987 | 6 | 0.08 |
| M30, 2 | 1843 | 230 | 60 | +1.92 | +1.70 | -0.23 to +3.67 | +3140 | -557 | +2.18 | +1.23 | -1348 | 8 | 0.15 |
| H4, 3 | 249 | 31 | 40 | +13.39 | +10.41 | -10.89 to +33.17 | +2592 | -4312 | +24.20 | -3.49 | -1646 | 9 | 5.50 |
