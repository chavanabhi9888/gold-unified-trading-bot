# MA_M1 sideways filters, 2015-2022

Rules: research/ma_sideways/PLAN.md. $ per trade at ATR $1.8, today-like cost, 0.01 lot.

| filter | trades taken | kept % | win % | $ per trade | 2015-19 | 2020-22 | total $ |
|---|---|---|---|---|---|---|---|
| no filter | 135278 | 100 | 50.4 | -0.204 | -0.098 | -0.377 | -27,554 |
| GAP15 | 66996 | 50 | 50.5 | -0.198 | -0.107 | -0.350 | -13,269 |
| GAP15 skipped ones | 68282 | 50 | 50.2 | -0.209 | -0.089 | -0.403 | -14,285 |
| QUIET20 | 51054 | 38 | 50.5 | -0.223 | -0.148 | -0.348 | -11,380 |
| QUIET20 skipped ones | 84224 | 62 | 50.3 | -0.192 | -0.068 | -0.394 | -16,174 |
| TRENDY | 4941 | 4 | 49.4 | -0.274 | -0.242 | -0.347 | -1,355 |
| TRENDY skipped ones | 130337 | 96 | 50.4 | -0.201 | -0.092 | -0.378 | -26,199 |
| WIDE | 70011 | 52 | 49.9 | -0.253 | -0.183 | -0.393 | -17,730 |
| WIDE skipped ones | 65267 | 48 | 50.9 | -0.151 | +0.008 | -0.364 | -9,823 |
| SLOPE | 163 | 0 | 50.9 | -0.452 | -0.773 | +0.536 | -74 |
| SLOPE skipped ones | 135115 | 100 | 50.4 | -0.203 | -0.097 | -0.378 | -27,480 |
| BREAKOUT | 24837 | 18 | 49.7 | -0.272 | -0.189 | -0.410 | -6,767 |
| BREAKOUT skipped ones | 110441 | 82 | 50.5 | -0.188 | -0.078 | -0.370 | -20,787 |

## Verdict: FAIL (no filter is above 0 in both periods)

Notes:
- SLOPE kept only 163 crosses: at a crossover the EMA21 has hardly moved yet, so the 0.5 ATR threshold was set too high to say anything. It was not changed after seeing the result.
- Skipping lowers the total loss only because fewer trades are taken. Per trade, GAP15 and QUIET20 are no better than the trades they skip.
