# Volume above the last 10 candles

Plan and pass rule: `research/h1_momentum/PLAN_volume10.md`.

## V1 breakout + volume

| Measure | BUY | BUY stress A | BUY stress B | SELL (info) |
|---|---|---|---|---|
| trades | 988 | 992 | 992 | 967 |
| win % | 29.6 | 28.2 | 28.3 | 24.9 |
| average R | 0.148 | 0.093 | 0.098 | -0.066 |
| 95% range | +0.037 to +0.264 | -0.014 to +0.204 | -0.010 to +0.210 | -0.158 to +0.022 |
| total R | 146.0 | 92.3 | 97.0 | -64.3 |
| largest drawdown R (closed trades) | 35.1 | 41.2 | 41.2 | 105.5 |
| longest losing streak | 17 | 17 | 17 | 22 |
| hit 3R target | 273 | 261 | 263 | 208 |

- 1. at least 200 trades: **PASS**
- 2. above zero, lower 97.5% bound above zero (+0.021): **PASS**
- 3. above zero in all periods {'2014-2017': 0.054, '2018-2022': 0.13, '2023-2026': 0.261}: **PASS**
- 4. above zero under both cost stresses: **PASS**
- 5. above random 97.5th percentile (+0.103; random average -0.002; random runs at least as good 0.3%): **PASS**

**V1 breakout + volume: PASSES - candidate for record-only forward testing**

## V2 green candle + volume

| Measure | BUY | BUY stress A | BUY stress B | SELL (info) |
|---|---|---|---|---|
| trades | 4222 | 4308 | 4299 | 4330 |
| win % | 27.6 | 26.5 | 26.6 | 25.3 |
| average R | 0.008 | -0.036 | -0.03 | -0.071 |
| 95% range | -0.048 to +0.067 | -0.090 to +0.022 | -0.084 to +0.027 | -0.123 to -0.018 |
| total R | 32.1 | -153.1 | -130.6 | -307.7 |
| largest drawdown R (closed trades) | 191.0 | 342.0 | 323.6 | 403.3 |
| longest losing streak | 23 | 24 | 24 | 31 |
| hit 3R target | 940 | 919 | 922 | 904 |

- 1. at least 200 trades: **PASS**
- 2. above zero, lower 97.5% bound above zero (-0.055): **FAIL**
- 3. above zero in all periods {'2014-2017': -0.053, '2018-2022': -0.032, '2023-2026': 0.124}: **FAIL**
- 4. above zero under both cost stresses: **FAIL**
- 5. above random 97.5th percentile (+0.035; random average -0.016; random runs at least as good 17.6%): **FAIL**

**V2 green candle + volume: NOT SUPPORTED**

## Does volume add anything? BUY average R (trades), primary costs. Information only

| Version | average R | trades | total R |
|---|---|---|---|
| V1 without volume condition | +0.125 | 1099 | +137.7 |
| V1 volume > 1.0x | +0.148 | 988 | +146.0 |
| V1 volume > 1.2x | +0.154 | 917 | +141.4 |
| V1 volume > 1.5x | +0.137 | 796 | +108.9 |
| V2 QUIET green candle (volume not above 1.0x) | +0.017 | 3322 | +56.5 |
| V2 volume > 1.0x | +0.008 | 4222 | +32.1 |
| V2 volume > 1.2x | +0.018 | 3963 | +69.4 |
| V2 volume > 1.5x | +0.032 | 3442 | +109.3 |
