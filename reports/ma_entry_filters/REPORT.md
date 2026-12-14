# MA_M1 entry filters, 2015-2022

Rules: research/ma_entry_filters/PLAN.md. +$5 = 2.8 ATR, +$10 = 5.5 ATR; $ per trade at ATR $1.8, today-like cost.

| filter | crosses | kept % | never reach +$5 % | reach +$10 % | $ per trade | 2015-19 | 2020-22 |
|---|---|---|---|---|---|---|---|
| NONE | 135278 | 100 | 52.4 | 25.8 | -0.204 | -0.098 | -0.377 |
| TREND15 | 64188 | 47 | 52.1 | 26.7 | -0.115 | -0.001 | -0.302 |
| TREND15 removed ones | 71090 | 53 | 52.8 | 24.9 | -0.284 | -0.186 | -0.445 |
| TRENDH1 | 66510 | 49 | 52.3 | 26.4 | -0.156 | -0.070 | -0.298 |
| TRENDH1 removed ones | 68768 | 51 | 52.6 | 25.2 | -0.249 | -0.125 | -0.453 |
| ROOM | 16548 | 12 | 51.9 | 25.5 | -0.189 | -0.128 | -0.300 |
| ROOM removed ones | 118730 | 88 | 52.5 | 25.8 | -0.206 | -0.094 | -0.387 |
| ATLEVEL | 72514 | 54 | 52.6 | 25.3 | -0.226 | -0.100 | -0.424 |
| ATLEVEL removed ones | 62764 | 46 | 52.2 | 26.4 | -0.178 | -0.096 | -0.320 |
| VOL | 66976 | 50 | 52.6 | 26.1 | -0.242 | -0.116 | -0.447 |
| VOL removed ones | 68302 | 50 | 52.3 | 25.4 | -0.166 | -0.081 | -0.307 |
| BIGVOL | 20202 | 15 | 52.7 | 27.3 | -0.325 | -0.185 | -0.703 |
| BIGVOL removed ones | 115076 | 85 | 52.4 | 25.5 | -0.182 | -0.080 | -0.338 |
| CALM | 118427 | 88 | 52.5 | 25.8 | -0.203 | -0.104 | -0.366 |
| CALM removed ones | 16851 | 12 | 52.0 | 25.8 | -0.211 | -0.058 | -0.450 |
| ACTIVE | 59379 | 44 | 53.1 | 24.7 | -0.206 | -0.108 | -0.356 |
| ACTIVE removed ones | 75899 | 56 | 51.9 | 26.6 | -0.202 | -0.090 | -0.395 |
| DAY | 76726 | 57 | 53.0 | 24.2 | -0.223 | -0.112 | -0.406 |
| DAY removed ones | 58552 | 43 | 51.8 | 27.8 | -0.179 | -0.079 | -0.340 |
| ALL3 | 2715 | 2 | 52.0 | 26.7 | -0.214 | -0.179 | -0.283 |
| ALL3 removed ones | 132563 | 98 | 52.5 | 25.8 | -0.203 | -0.096 | -0.379 |

## Verdict: FAIL (no filter is above 0 in both periods)
"Never reach +$5" is about 52% and "reach +$10" about 26% with or without every filter: none of these facts picks the winners.
The trend filters (M15 EMA9/21, H1 EMA50) lose less per trade but still lose.
Today's demo trades (today_2026-12-04.csv) are a description only: 28 trades, too few to choose a rule.
