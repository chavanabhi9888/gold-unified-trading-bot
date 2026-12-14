# Daily range breakout with volume and room check

Rules and pass rule: research/daily_range_breakout/PLAN.md (written before this run). 0.01 lot, so $1 per $1 move. M15 GOLD.

Recent period: 13 Jun 2026 to 11 Dec 2026.

| Version | 2015-22 trades | Win % | Net $ | Profit factor | Years positive | Worst drop $ | Recent trades | Recent net $ | Recent PF | WORKS? |
|---|---|---|---|---|---|---|---|---|---|---|
| PIVOT + volume + room (owner) | 375 | 20 | -342 | 0.55 | 0 of 8 | 341 | 17 | -96 | 0.45 | no |
| PIVOT + room | 652 | 19 | -430 | 0.65 | 0 of 8 | 439 | 42 | -167 | 0.50 | no |
| PDHL + volume + room (owner) | 336 | 22 | -196 | 0.69 | 1 of 8 | 219 | 25 | +31 | 1.15 | no |
| PDHL + room | 608 | 22 | -229 | 0.78 | 2 of 8 | 262 | 50 | -15 | 0.96 | no |
| Reference: PIVOT plain | 1471 | 23 | -766 | 0.74 | 1 of 8 | 795 | 96 | -96 | 0.88 | no |
| Reference: PDHL plain | 1703 | 23 | -977 | 0.70 | 0 of 8 | 1032 | 114 | +169 | 1.19 | no |

## Does volume help? (volume version against its twin without volume)

- PIVOT: does NOT help (2015-22 net -342 vs -430, PF 0.55 vs 0.65; recent net -96 vs -167, PF 0.45 vs 0.50).
- PDHL: does NOT help (2015-22 net -196 vs -229, PF 0.69 vs 0.78; recent net +31 vs -15, PF 1.15 vs 0.96).

## Net $ by year (2015-2022)

| Version | 2015 | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 |
|---|---|---|---|---|---|---|---|---|
| PIVOT + volume + room (owner) | -71 | -4 | -33 | -10 | -37 | -78 | -53 | -56 |
| PIVOT + room | -92 | -16 | -71 | -37 | -63 | -58 | -91 | -1 |
| PDHL + volume + room (owner) | -13 | -19 | -37 | -9 | -45 | +5 | -68 | -11 |
| PDHL + room | -30 | +5 | -52 | -23 | -69 | -12 | -67 | +18 |
| Reference: PIVOT plain | -63 | +4 | -117 | -52 | -69 | -132 | -232 | -104 |
| Reference: PDHL plain | -34 | -101 | -146 | -108 | -98 | -141 | -298 | -51 |

## Exits

- PIVOT + volume + room (owner): 2015-22 stop 299, target 53, day end 23; recent stop 13, target 3, day end 1.
- PIVOT + room: 2015-22 stop 525, target 90, day end 37; recent stop 34, target 6, day end 2.
- PDHL + volume + room (owner): 2015-22 stop 259, target 59, day end 18; recent stop 16, target 8, day end 1.
- PDHL + room: 2015-22 stop 470, target 109, day end 29; recent stop 35, target 11, day end 4.
- Reference: PIVOT plain: 2015-22 stop 1112, target 242, day end 117; recent stop 69, target 18, day end 9.
- Reference: PDHL plain: 2015-22 stop 1295, target 286, day end 122; recent stop 76, target 28, day end 10.
