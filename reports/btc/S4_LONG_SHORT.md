# S4 on BTCUSD: long-only versus short-only

Post-hoc decomposition (PROTOCOL.md, amendment 2). Frozen S4 (Donchian-80 on H4, trailing stop 3.0 ATR, initial stop 2.5 ATR, 40-day clock), no parameter change. Each side is run ON ITS OWN, one position at a time, so a short signal no longer blocks a long one. Costs: Base = recorded spread + frozen $0.10 slippage; Stress = Base + 2 bp per adverse fill; Gross = spread ~0 (sensitivity). S4N has the same signals apart from news blackouts and behaves the same.

Signals 2018-2026: 516 (308 long, 208 short).

## Results

| | trades | win % | avg R | total R | PF | max DD (R) | 95% interval of avg R |
|---|---:|---:|---:|---:|---:|---:|---|
| combined, Base | 235 | 38% | +0.093 | +21.9 | 1.20 | 10.4 | [-0.079, +0.271] |
| combined, Stress | 235 | 37% | +0.084 | +19.6 | 1.18 | 10.5 | [-0.091, +0.259] |
| combined, Gross | 252 | 41% | +0.275 | +69.2 | 1.66 | 7.6 | [+0.082, +0.478] |
| long, Base | 134 | 37% | +0.155 | +20.7 | 1.34 | 8.1 | [-0.087, +0.413] |
| long, Stress | 134 | 37% | +0.144 | +19.3 | 1.31 | 8.6 | [-0.094, +0.409] |
| long, Gross | 144 | 41% | +0.381 | +54.8 | 1.92 | 8.2 | [+0.107, +0.679] |
| short, Base | 101 | 39% | +0.012 | +1.2 | 1.03 | 9.6 | [-0.222, +0.271] |
| short, Stress | 101 | 39% | +0.003 | +0.3 | 1.01 | 9.8 | [-0.238, +0.264] |
| short, Gross | 108 | 41% | +0.133 | +14.4 | 1.31 | 5.7 | [-0.114, +0.395] |

## By period (Base)

| | trades | win % | avg R | total R | PF | max DD (R) | 95% interval of avg R |
|---|---:|---:|---:|---:|---:|---:|---|
| long, dev 2018-2022 | 59 | 41% | +0.090 | +5.3 | 1.19 | 6.6 | [-0.226, +0.432] |
| long, val 2023-2024 | 42 | 40% | +0.423 | +17.8 | 2.16 | 5.2 | [-0.064, +0.982] |
| long, test 2025-2026 | 33 | 27% | -0.071 | -2.4 | 0.87 | 7.1 | [-0.505, +0.447] |
| short, dev 2018-2022 | 51 | 37% | -0.077 | -3.9 | 0.84 | 9.6 | [-0.380, +0.258] |
| short, val 2023-2024 | 21 | 29% | +0.006 | +0.1 | 1.01 | 5.8 | [-0.585, +0.752] |
| short, test 2025-2026 | 29 | 48% | +0.173 | +5.0 | 1.47 | 4.6 | [-0.251, +0.672] |

BTC buy and hold over the same periods: dev 2018-2022 +12%, val 2023-2024 +466%, test 2025-2026 -37%.

## By year (Base)

| | trades | win % | avg R | total R | PF | max DD (R) | 95% interval of avg R |
|---|---:|---:|---:|---:|---:|---:|---|
| long, 2018 | 5 | 60% | +0.033 | +0.2 | 1.08 | 1.0 | [-0.763, +0.828] |
| long, 2019 | 12 | 42% | +0.419 | +5.0 | 1.84 | 2.8 | [-0.566, +1.625] |
| long, 2020 | 16 | 38% | +0.015 | +0.2 | 1.03 | 5.7 | [-0.490, +0.573] |
| long, 2021 | 13 | 46% | +0.219 | +2.8 | 1.63 | 1.9 | [-0.345, +0.843] |
| long, 2022 | 13 | 31% | -0.230 | -3.0 | 0.58 | 4.6 | [-0.689, +0.311] |
| long, 2023 | 17 | 47% | +0.728 | +12.4 | 3.71 | 1.4 | [-0.043, +1.586] |
| long, 2024 | 25 | 36% | +0.216 | +5.4 | 1.50 | 5.2 | [-0.368, +0.909] |
| long, 2025 | 16 | 31% | +0.020 | +0.3 | 1.04 | 4.2 | [-0.595, +0.775] |
| long, 2026 | 17 | 24% | -0.157 | -2.7 | 0.73 | 6.6 | [-0.707, +0.598] |
| short, 2018 | 15 | 40% | -0.197 | -3.0 | 0.56 | 3.1 | [-0.600, +0.195] |
| short, 2019 | 4 | 0% | -0.999 | -4.0 | 0.00 | 4.0 | [-1.003, -0.994] |
| short, 2020 | 3 | 67% | +0.129 | +0.4 | 1.39 | 1.0 | [-1.000, +1.139] |
| short, 2021 | 8 | 25% | -0.069 | -0.5 | 0.82 | 3.0 | [-0.572, +0.567] |
| short, 2022 | 21 | 43% | +0.151 | +3.2 | 1.31 | 4.1 | [-0.416, +0.790] |
| short, 2023 | 9 | 22% | +0.218 | +2.0 | 1.39 | 3.7 | [-0.767, +1.664] |
| short, 2024 | 12 | 33% | -0.152 | -1.8 | 0.74 | 5.0 | [-0.740, +0.538] |
| short, 2025 | 14 | 43% | -0.062 | -0.9 | 0.86 | 4.6 | [-0.569, +0.568] |
| short, 2026 | 15 | 53% | +0.393 | +5.9 | 2.30 | 1.8 | [-0.238, +1.152] |

## How the trades end and how long they last (Base)

**long**

| rule        |   trades |   avg_R |   total_R |   avg_hold_days |
|:------------|---------:|--------:|----------:|----------------:|
| be_or_trail |      107 |   0.447 |    47.799 |           4.046 |
| sl          |       27 |  -1.003 |   -27.084 |           1.624 |

**short**

| rule        |   trades |   avg_R |   total_R |   avg_hold_days |
|:------------|---------:|--------:|----------:|----------------:|
| be_or_trail |       76 |   0.345 |    26.234 |           3.61  |
| sl          |       25 |  -1.001 |   -25.022 |           1.341 |

- long: in the market 477 days of about 3,249 (15%).
- short: in the market 308 days of about 3,249 (9%).

- Difference in average R, long minus short (Base): +0.143R, 95% bootstrap interval [-0.208, +0.489].
