# MA_M1 pause after losses in a row, 2015-2022

Rules: research/ma_loss_pause/PLAN.md. $ at ATR $1.8, today-like cost, 0.01 lot.

| rule | trades | kept % | win % | $ per trade | 2015-19 per trade | 2020-22 per trade | 2015-19 total | 2020-22 total |
|---|---|---|---|---|---|---|---|---|
| no rule | 135278 | 100 | 50.4 | -0.204 | -0.098 | -0.377 | -8,246 | -19,308 |
| 2 losses / 60 min (MAIN) | 98132 | 73 | 50.4 | -0.216 | -0.120 | -0.376 | -7,363 | -13,872 |
| 2 losses / 30 min | 114045 | 84 | 50.4 | -0.215 | -0.110 | -0.387 | -7,833 | -16,651 |
| 3 losses / 60 min | 115098 | 85 | 50.4 | -0.227 | -0.130 | -0.385 | -9,315 | -16,764 |
| 3 losses / 120 min | 100070 | 74 | 50.4 | -0.226 | -0.136 | -0.373 | -8,495 | -14,078 |

## Verdict: FAIL (MAIN better per trade and in total in both periods)

## The real demo trades (in-sample, description only)

| rule | trades | won | total $ |
|---|---|---|---|
| as traded | 139 | 54 | -59.7 |
| 2 losses / 60 min (MAIN) | 111 | 45 | -35.7 |
| 2 losses / 30 min | 120 | 49 | -23.4 |
| 3 losses / 60 min | 116 | 45 | -64.8 |
| 3 losses / 120 min | 108 | 44 | -18.5 |
