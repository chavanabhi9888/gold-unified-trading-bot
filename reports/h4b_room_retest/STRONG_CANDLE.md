# h4b: skip near a level unless the breakout candle is strong

Rules and pass rule: research/h4b_room_retest/PLAN_STRONG_CANDLE.md (written before this run). Stand-in levels (previous day high/low, daily pivots). 0.01 lot.

## Recent: 16 Jul to 11 Dec 2026 (halves split 28 Sep)

| Version | Trades | Win % | Net $ | 1st half $ | 2nd half $ | Profit factor |
|---|---|---|---|---|---|---|
| A. Today (live rules) | 258 | 52 | +148 | +243 | -95 | 1.12 |
| E. Skip near level unless strong candle | 160 | 52 | +136 | +179 | -43 | 1.18 |
| F. Skip near level always (reference) | 139 | 52 | +97 | +155 | -58 | 1.15 |

Recent trades near a level: 119 of 258; of those strong: 21. Near & weak (skipped by E): net +12 $. Near & strong (kept by E): net +39 $.

## 2015-2022

| Version | Trades | Win % | Net $ | Profit factor | 2015 | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A. Today (live rules) | 4949 | 41 | -2003 | 0.72 | -244 | -192 | -217 | -265 | -221 | -252 | -423 | -190 |
| E. Skip near level unless strong candle | 3149 | 40 | -1403 | 0.68 | -160 | -160 | -156 | -207 | -160 | -234 | -232 | -94 |
| F. Skip near level always (reference) | 2498 | 39 | -1230 | 0.64 | -104 | -140 | -140 | -142 | -138 | -235 | -198 | -131 |

2015-22 near & weak (skipped by E): 1800 trades, net -600 $. Near & strong (kept by E): 651 trades, net -172 $.

## Verdict (pass rule)

- Recent part: fails.
- 2015-2022 part: passes (E beats A in 8 of 8 years).
- **E is NOT BETTER.**

## With the owner's own levels (information only, too few trades to judge)

| Breakout (server) | Side | Net $ | Near your level | Strong candle | E takes it? |
|---|---|---|---|---|---|
| 08 Dec 16:30 | BUY | -1.4 | yes | no | no (skipped) |
| 09 Dec 10:55 | BUY | +7.5 | yes | no | no (skipped) |
| 09 Dec 16:30 | BUY | -9.7 | yes | no | no (skipped) |
| 09 Dec 21:00 | SELL | +24.6 | yes | yes | yes |
| 10 Dec 10:05 | SELL | -10.5 | yes | no | no (skipped) |
| 10 Dec 13:30 | BUY | -10.4 | yes | no | no (skipped) |
| 10 Dec 16:40 | SELL | +24.0 | yes | no | no (skipped) |
