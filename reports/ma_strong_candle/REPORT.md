# MA_M1 strong signal candle, 2015-2022

Rules: research/ma_strong_candle/PLAN.md. $ per trade at ATR $1.8, today-like cost, 0.01 lot.

| rule | trades | kept % | win % | $ per trade | 2015-19 | 2020-22 | total $ |
|---|---|---|---|---|---|---|---|
| no filter | 135278 | 100 | 50.4 | -0.204 | -0.098 | -0.377 | -27,554 |
| body >= 0.3 ATR | 89121 | 66 | 50.1 | -0.235 | -0.150 | -0.373 | -20,931 |
| body >= 0.5 ATR (MAIN) | 72340 | 53 | 50.0 | -0.233 | -0.150 | -0.371 | -16,877 |
| body >= 0.7 ATR | 55768 | 41 | 50.0 | -0.234 | -0.137 | -0.398 | -13,037 |
| body < 0.5 ATR (skipped ones) | 62938 | 47 | 50.7 | -0.170 | -0.037 | -0.384 | -10,677 |

## Verdict: FAIL (K = 0.5 above 0 in both periods: -0.150 / -0.371)
Better than no filter in both periods: no
