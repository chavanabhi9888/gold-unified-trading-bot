# Daily range breakout with volume and room check

WIDER STOP 2 x ATR (PLAN_WIDE_STOP.md). Rules and pass rule: research/daily_range_breakout/PLAN.md (written before this run). 0.01 lot, so $1 per $1 move. M15 GOLD.

Recent period: 13 Jun 2026 to 11 Dec 2026.

| Version | 2015-22 trades | Win % | Net $ | Profit factor | Years positive | Worst drop $ | Recent trades | Recent net $ | Recent PF | WORKS? |
|---|---|---|---|---|---|---|---|---|---|---|
| PIVOT + volume + room (owner) | 152 | 27 | -85 | 0.80 | 2 of 8 | 120 | 5 | -90 | 0.00 | no |
| PIVOT + room | 260 | 27 | -124 | 0.81 | 2 of 8 | 186 | 11 | -71 | 0.54 | no |
| PDHL + volume + room (owner) | 148 | 24 | -117 | 0.70 | 0 of 8 | 159 | 7 | -76 | 0.31 | no |
| PDHL + room | 237 | 25 | -121 | 0.80 | 1 of 8 | 176 | 16 | -134 | 0.38 | no |
| Reference: PIVOT plain | 1471 | 29 | -739 | 0.81 | 1 of 8 | 822 | 96 | +30 | 1.03 | no |
| Reference: PDHL plain | 1703 | 27 | -949 | 0.78 | 0 of 8 | 1071 | 114 | +75 | 1.06 | no |

## Does volume help? (volume version against its twin without volume)

- PIVOT: does NOT help (2015-22 net -85 vs -124, PF 0.80 vs 0.81; recent net -90 vs -71, PF 0.00 vs 0.54).
- PDHL: does NOT help (2015-22 net -117 vs -121, PF 0.70 vs 0.80; recent net -76 vs -134, PF 0.31 vs 0.38).

## Net $ by year (2015-2022)

| Version | 2015 | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 |
|---|---|---|---|---|---|---|---|---|
| PIVOT + volume + room (owner) | -36 | +17 | -18 | -25 | -16 | -13 | -5 | +11 |
| PIVOT + room | -30 | +27 | -49 | -18 | -28 | -41 | -32 | +47 |
| PDHL + volume + room (owner) | -1 | -3 | -10 | -25 | -23 | -27 | -26 | -1 |
| PDHL + room | -4 | -2 | -25 | -27 | -20 | -39 | -22 | +19 |
| Reference: PIVOT plain | -83 | +75 | -186 | -15 | -24 | -180 | -259 | -66 |
| Reference: PDHL plain | -92 | -25 | -187 | -85 | -21 | -152 | -359 | -28 |

## Exits

- PIVOT + volume + room (owner): 2015-22 stop 106, day end 25, target 21; recent stop 4, day end 1.
- PIVOT + room: 2015-22 stop 176, day end 42, target 42; recent stop 8, target 2, day end 1.
- PDHL + volume + room (owner): 2015-22 stop 107, target 22, day end 19; recent stop 6, target 1.
- PDHL + room: 2015-22 stop 167, target 41, day end 29; recent stop 13, day end 2, target 1.
- Reference: PIVOT plain: 2015-22 stop 943, day end 307, target 221; recent stop 57, day end 21, target 18.
- Reference: PDHL plain: 2015-22 stop 1156, target 284, day end 263; recent stop 70, day end 25, target 19.
