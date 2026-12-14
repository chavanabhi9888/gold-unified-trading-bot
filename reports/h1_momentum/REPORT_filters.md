# Three filters for the H1 breakout BUY

Plan and pass rule: `research/h1_momentum/PLAN_filters.md`.

## Which of the 988 trades are removed?

| Measure | 1 daily above 200 EMA | 2 close 0.5 ATR above the high |
|---|---|---|
| removed | 339 | 284 |
| removed losers | 247 | 210 |
| removed profitable | 92 | 74 |
| 3R winners removed | 86 | 72 |
| 3R winners kept | 187 | 201 |
| R of removed trades | 21.4 | 12.2 |
| R of kept trades | 124.6 | 133.8 |
| average R removed | 0.063 | 0.043 |
| average R kept | 0.192 | 0.19 |

## Each rule on its own - Primary: recorded spread

| Measure | No filter | 1 daily above 200 EMA | 2 close 0.5 ATR above the high | 3 breakeven |
|---|---|---|---|---|
| trades | 988 | 652 | 742 | 1035 |
| total R | 146.0 | 125.6 | 113.5 | 85.3 |
| average R | 0.148 | 0.193 | 0.153 | 0.082 |
| profitable % | 29.5 | 30.7 | 29.9 | 19.4 |
| about breakeven % | 0.1 | 0.2 | 0.1 | 31.0 |
| full losses (-1R or worse) % | 69.8 | 68.6 | 69.5 | 49.5 |
| reached 3R | 273 | 188 | 205 | 197 |
| largest fall R | 35.1 | 42.0 | 25.5 | 41.3 |
| longest losing streak | 17 | 17 | 16 | 9 |
| total R per R of fall | 4.16 | 2.99 | 4.45 | 2.07 |

## Each rule on its own - Stress A: $0.55 spread

| Measure | No filter | 1 daily above 200 EMA | 2 close 0.5 ATR above the high | 3 breakeven |
|---|---|---|---|---|
| trades | 992 | 656 | 746 | 1038 |
| total R | 92.3 | 93.0 | 75.9 | 33.6 |
| average R | 0.093 | 0.142 | 0.102 | 0.032 |
| profitable % | 28.1 | 29.4 | 28.7 | 18.8 |
| about breakeven % | 0.1 | 0.2 | 0.1 | 28.6 |
| full losses (-1R or worse) % | 71.3 | 69.8 | 70.9 | 52.6 |
| reached 3R | 261 | 181 | 197 | 191 |
| largest fall R | 41.2 | 47.1 | 30.2 | 47.9 |
| longest losing streak | 17 | 17 | 16 | 11 |
| total R per R of fall | 2.24 | 1.97 | 2.51 | 0.7 |

## Each rule on its own - Stress B: spread + $0.20 slippage

| Measure | No filter | 1 daily above 200 EMA | 2 close 0.5 ATR above the high | 3 breakeven |
|---|---|---|---|---|
| trades | 992 | 656 | 746 | 1038 |
| total R | 97.0 | 93.7 | 80.0 | 35.7 |
| average R | 0.098 | 0.143 | 0.107 | 0.034 |
| profitable % | 28.2 | 29.4 | 28.8 | 18.7 |
| about breakeven % | 0.1 | 0.2 | 0.1 | 29.2 |
| full losses (-1R or worse) % | 71.2 | 69.8 | 70.8 | 52.1 |
| reached 3R | 263 | 182 | 198 | 190 |
| largest fall R | 41.2 | 47.1 | 30.2 | 50.9 |
| longest losing streak | 17 | 17 | 16 | 11 |
| total R per R of fall | 2.35 | 1.99 | 2.65 | 0.7 |

## Total R (trades) by period, primary costs

| Measure | 2014-2017 | 2018-2022 | 2023-2026 |
|---|---|---|---|
| No filter | +16.3 (301) | +49.4 (379) | +80.3 (308) |
| 1 daily above 200 EMA | +33.5 (124) | +20.7 (251) | +71.3 (277) |
| 2 close 0.5 ATR above the high | +15.5 (236) | +47.8 (281) | +50.2 (225) |
| 3 breakeven | +10.4 (309) | +22.5 (398) | +52.4 (328) |

## Pass rule, ideas 1 and 2

### 1 daily above 200 EMA
- 1. at least 200 trades (652): **PASS**
- 2. kept minus removed +0.129R, lower 98.3% bound -0.142: **FAIL**
- 3. every period (+0.383 / -0.160 / -0.033): **FAIL**
- 4. both cost stresses (+0.140 / +0.129): **PASS**
- 5. total R per R of fall 2.99 against 4.16: **FAIL**

**NOT SUPPORTED**

### 2 close 0.5 ATR above the high
- 1. at least 200 trades (742): **PASS**
- 2. kept minus removed +0.147R, lower 98.3% bound -0.160: **FAIL**
- 3. every period (+0.100 / +0.292 / +0.024): **PASS**
- 4. both cost stresses (+0.145 / +0.149): **PASS**
- 5. total R per R of fall 4.45 against 4.16: **PASS**

**NOT SUPPORTED**

Idea 3 (breakeven): not shown better (see `REPORT_trailing.md`).
