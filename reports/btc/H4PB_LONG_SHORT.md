# forward_h4pb on BTCUSD: long-only versus short-only

Post-hoc decomposition (PROTOCOL.md, amendment 2). Frozen h4pb (H4 EMA20/50 pullback in the D1 trend, RR 3, 30-bar horizon), no parameter change. Each side is run ON ITS OWN, one position at a time. Costs: Base = recorded spread (entry); Stress = Base + 2 bp per adverse fill; Gross = spread ~0 (sensitivity, not a result to trade on).

Signals 2018-2026: 792 (528 long, 264 short).

## Results (one position at a time)

| | trades | win % | avg R | total R | PF | max DD (R) | 95% interval of avg R |
|---|---:|---:|---:|---:|---:|---:|---|
| combined, Base | 325 | 24% | -0.191 | -62.1 | 0.74 | 72.9 | [-0.348, -0.021] |
| combined, Stress | 325 | 24% | -0.216 | -70.1 | 0.72 | 80.5 | [-0.374, -0.056] |
| combined, Gross | 292 | 30% | +0.039 | +11.4 | 1.06 | 21.6 | [-0.143, +0.225] |
| long, Base | 204 | 25% | -0.148 | -30.2 | 0.80 | 40.9 | [-0.348, +0.063] |
| long, Stress | 204 | 25% | -0.171 | -34.9 | 0.77 | 43.1 | [-0.369, +0.041] |
| long, Gross | 190 | 30% | +0.029 | +5.5 | 1.04 | 21.9 | [-0.191, +0.261] |
| short, Base | 121 | 21% | -0.264 | -31.9 | 0.65 | 43.3 | [-0.510, +0.003] |
| short, Stress | 121 | 21% | -0.291 | -35.2 | 0.63 | 46.4 | [-0.543, -0.024] |
| short, Gross | 102 | 30% | +0.058 | +5.9 | 1.09 | 14.5 | [-0.252, +0.383] |

## Overlapping positions allowed (the live / demo behaviour), Base and Gross

| | trades | win % | avg R | total R | PF | max DD (R) | 95% interval of avg R |
|---|---:|---:|---:|---:|---:|---:|---|
| long, Base | 522 | 27% | -0.031 | -15.9 | 0.96 | 67.8 | [-0.169, +0.111] |
| long, Gross | 522 | 30% | +0.081 | +42.5 | 1.12 | 63.0 | [-0.061, +0.229] |
| short, Base | 261 | 18% | -0.361 | -94.2 | 0.55 | 111.9 | [-0.523, -0.189] |
| short, Gross | 261 | 25% | -0.111 | -28.9 | 0.85 | 63.1 | [-0.296, +0.084] |

## By period (Base, one position at a time)

| | trades | win % | avg R | total R | PF | max DD (R) | 95% interval of avg R |
|---|---:|---:|---:|---:|---:|---:|---|
| long, dev 2018-2022 | 84 | 23% | -0.248 | -20.9 | 0.67 | 30.4 | [-0.537, +0.072] |
| long, val 2023-2024 | 86 | 28% | -0.052 | -4.5 | 0.93 | 15.1 | [-0.375, +0.287] |
| long, test 2025-2026 | 34 | 24% | -0.144 | -4.9 | 0.80 | 12.6 | [-0.628, +0.389] |
| short, dev 2018-2022 | 90 | 20% | -0.334 | -30.1 | 0.57 | 41.7 | [-0.606, -0.035] |
| short, val 2023-2024 | 1 | 0% | -1.000 | -1.0 | 0.00 | 1.0 | [-1.000, -1.000] |
| short, test 2025-2026 | 30 | 27% | -0.029 | -0.9 | 0.96 | 10.7 | [-0.581, +0.592] |

BTC buy and hold over the same periods: dev 2018-2022 +12%, val 2023-2024 +466%, test 2025-2026 -37%.

## By year (Base)

| | trades | win % | avg R | total R | PF | max DD (R) | 95% interval of avg R |
|---|---:|---:|---:|---:|---:|---:|---|
| long, 2018 | 7 | 29% | +0.143 | +1.0 | 1.20 | 4.0 | [-1.000, +1.286] |
| long, 2019 | 9 | 11% | -0.681 | -6.1 | 0.15 | 6.2 | [-1.000, -0.213] |
| long, 2020 | 36 | 19% | -0.326 | -11.7 | 0.58 | 20.2 | [-0.749, +0.155] |
| long, 2021 | 32 | 28% | -0.125 | -4.0 | 0.82 | 13.1 | [-0.604, +0.436] |
| long, 2023 | 41 | 20% | -0.266 | -10.9 | 0.65 | 15.1 | [-0.678, +0.200] |
| long, 2024 | 45 | 36% | +0.143 | +6.4 | 1.23 | 9.1 | [-0.308, +0.627] |
| long, 2025 | 31 | 23% | -0.107 | -3.3 | 0.85 | 12.6 | [-0.617, +0.474] |
| long, 2026 | 3 | 33% | -0.524 | -1.6 | 0.21 | 1.6 | [-1.000, +0.427] |
| short, 2018 | 20 | 20% | -0.273 | -5.5 | 0.66 | 15.0 | [-0.873, +0.454] |
| short, 2019 | 16 | 6% | -0.849 | -13.6 | 0.09 | 13.6 | [-1.000, -0.548] |
| short, 2020 | 6 | 0% | -1.000 | -6.0 | 0.00 | 6.0 | [-1.000, -1.000] |
| short, 2022 | 48 | 27% | -0.105 | -5.0 | 0.85 | 12.1 | [-0.513, +0.359] |
| short, 2023 | 1 | 0% | -1.000 | -1.0 | 0.00 | 1.0 | [-1.000, -1.000] |
| short, 2025 | 7 | 14% | -0.429 | -3.0 | 0.50 | 6.0 | [-1.000, +0.714] |
| short, 2026 | 23 | 30% | +0.092 | +2.1 | 1.14 | 8.0 | [-0.558, +0.809] |

## Exits (Base)

**long**

| rule   |   trades |   avg_R |   total_R |
|:-------|---------:|--------:|----------:|
| TIME30 |       29 |   0.717 |    20.802 |
| stop   |      144 |  -1     |  -144     |
| target |       31 |   3     |    93     |

**short**

| rule   |   trades |   avg_R |   total_R |
|:-------|---------:|--------:|----------:|
| TIME30 |       12 |   0.421 |     5.052 |
| stop   |       91 |  -1     |   -91     |
| target |       18 |   3     |    54     |

- long: median stop distance $780; median recorded entry spread as a share of the stop 21% (mean).
- short: median stop distance $351; median recorded entry spread as a share of the stop 44% (mean).

- Difference in average R, long minus short (Base): +0.116R, 95% bootstrap interval [-0.218, +0.444].
