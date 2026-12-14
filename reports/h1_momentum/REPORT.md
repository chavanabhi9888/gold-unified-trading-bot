# H1 momentum breakout, BUY and SELL

Plan, rule and pass conditions: `research/h1_momentum/PLAN.md`.

Data: 31 Dec 2013 to 20 Nov 2026.

## Primary: recorded spread

| Measure | Both | BUY | SELL |
|---|---|---|---|
| trades | 1470 | 751 | 719 |
| win % | 26.3 | 28.1 | 24.3 |
| average R | -0.0 | 0.09 | -0.094 |
| 95% range | -0.074 to +0.074 | -0.029 to +0.207 | -0.197 to +0.007 |
| total R | -0.1 | 67.3 | -67.4 |
| largest drawdown R (closed trades) | 44.4 | 27.0 | 90.6 |
| longest losing streak | 23 | 19 | 21 |
| hit 3R target | 344 | 195 | 149 |

## Stress A: $0.55 spread

| Measure | Both | BUY | SELL |
|---|---|---|---|
| trades | 1479 | 753 | 726 |
| win % | 24.5 | 26.7 | 22.3 |
| average R | -0.061 | 0.036 | -0.162 |
| 95% range | -0.132 to +0.010 | -0.080 to +0.151 | -0.260 to -0.065 |
| total R | -90.0 | 27.3 | -117.4 |
| largest drawdown R (closed trades) | 120.7 | 37.1 | 128.5 |
| longest losing streak | 23 | 25 | 21 |
| hit 3R target | 327 | 187 | 140 |

## Stress B: spread + $0.20 slippage

| Measure | Both | BUY | SELL |
|---|---|---|---|
| trades | 1480 | 753 | 727 |
| win % | 24.5 | 26.8 | 22.1 |
| average R | -0.06 | 0.042 | -0.166 |
| 95% range | -0.133 to +0.012 | -0.076 to +0.156 | -0.263 to -0.068 |
| total R | -89.0 | 31.5 | -120.5 |
| largest drawdown R (closed trades) | 117.4 | 37.1 | 131.7 |
| longest losing streak | 23 | 25 | 21 |
| hit 3R target | 328 | 188 | 140 |

## By period (primary)

| Measure | 2014-2017 | 2018-2022 | 2023-2026 |
|---|---|---|---|
| Both trades | 523 | 530 | 417 |
| Both average R | 0.012 | -0.007 | -0.006 |
| Both total R | 6.1 | -3.9 | -2.3 |
| BUY trades | 247 | 284 | 220 |
| BUY average R | -0.0 | 0.064 | 0.224 |
| BUY total R | -0.0 | 18.2 | 49.2 |
| SELL trades | 276 | 246 | 197 |
| SELL average R | 0.022 | -0.09 | -0.261 |
| SELL total R | 6.2 | -22.1 | -51.5 |

## By year (primary)

| Year | trades | total R |
|---|---|---|
| 2014 | 140 | -7.4 |
| 2015 | 148 | -4.3 |
| 2016 | 117 | 25.4 |
| 2017 | 118 | -7.6 |
| 2018 | 102 | -22.5 |
| 2019 | 120 | 23.2 |
| 2020 | 88 | -11.2 |
| 2021 | 120 | 6.8 |
| 2022 | 100 | -0.1 |
| 2023 | 133 | -6.2 |
| 2024 | 115 | 8.6 |
| 2025 | 107 | -20.4 |
| 2026 | 62 | 15.7 |

## Against random entries (same side, year, stop, target and costs)

| Measure | Both | BUY | SELL |
|---|---|---|---|
| signal average R | -0.0 | 0.09 | -0.094 |
| random average R | -0.036 | -0.009 | -0.065 |
| random 95th percentile | 0.034 | 0.091 | 0.038 |
| random runs at least as good % | 19.7 | 5.4 | 67.7 |

## Pass rule

- 1. at least 200 trades: **PASS**
- 2. average above zero, lower 95% bound above zero: **FAIL**
- 3. above zero in all three periods: **FAIL**
- 4. above zero under both cost stresses: **FAIL**
- 5. above the random 95th percentile: **FAIL**

## Sensitivity: average R (trades). Information only

| Rule | Both | BUY | SELL |
|---|---|---|---|
| primary | -0.000 (1470) | +0.090 (751) | -0.094 (719) |
| lookback 12 | -0.015 (1857) | +0.059 (946) | -0.093 (911) |
| lookback 48 | +0.069 (1079) | +0.143 (573) | -0.015 (506) |
| body 0.75 | +0.007 (1601) | +0.074 (835) | -0.065 (766) |
| body 1.5 | +0.019 (1099) | +0.122 (554) | -0.086 (545) |
| volume 1.2 | +0.023 (1766) | +0.134 (886) | -0.088 (880) |
| volume 2 | +0.030 (1029) | +0.101 (531) | -0.046 (498) |
| rr 2 | -0.001 (1540) | +0.063 (778) | -0.066 (762) |

## Verdict under the pre-written rule: NOT SUPPORTED
