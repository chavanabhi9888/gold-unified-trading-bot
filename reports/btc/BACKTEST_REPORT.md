# BTCUSD backtest of the project's strategies

Protocol: `research/btc_backtest/PROTOCOL.md` (written before any result). Data audit: `reports/btc/DATA_AUDIT.md`. Frozen strategy code, no parameter change; costs = recorded spread + frozen slippage ($0.10) as **Base**, plus 2 bp per adverse fill as **Stress**.

## Summary (average R per trade; Base = recorded spread; the Gross column is a post-hoc sensitivity)

| Strategy | trades (Base) | Base avg R [95% interval] | Stress avg R | Gross avg R | Verdict (protocol rule, Base) |
|---|---:|---|---:|---|---|
| P6 | 70 | -0.364 [-0.690, -0.023] | -0.401 | +0.002 (n=69) | no evidence |
| P9b | 45 | -0.331 [-0.718, +0.092] | -0.356 | -0.071 (n=45) | no evidence |
| S4 | 235 | +0.093 [-0.079, +0.275] | +0.084 | +0.275 (n=252) | no evidence |
| S4N | 234 | +0.093 [-0.080, +0.278] | +0.083 | +0.273 (n=251) | no evidence |
| forward_h4pb | 325 | -0.191 [-0.347, -0.026] | -0.216 | +0.039 (n=292) | no evidence |
| forward_h4b | 121 | -0.217 [-0.461, +0.040] | -0.294 | -0.001 (n=3333) | no evidence |

## P6

### Results (one position at a time, frozen backtest convention)

| | trades | win % | avg R | total R | PF | max DD (R) | 95% interval of avg R |
|---|---:|---:|---:|---:|---:|---:|---|
| Base, all | 70 | 27% | -0.364 | -25.5 | 0.58 | 29.5 | [-0.680, -0.030] |
| Stress, all | 70 | 27% | -0.401 | -28.1 | 0.55 | 32.0 | [-0.714, -0.055] |
| Gross (spread ~0), all - sensitivity, post-hoc | 69 | 33% | +0.002 | +0.1 | 1.00 | 8.2 | [-0.332, +0.351] |
| Base, dev 2018-2022 | 41 | 24% | -0.536 | -22.0 | 0.43 | 26.0 | [-0.923, -0.103] |
| Base, val 2023-2024 | 13 | 31% | -0.221 | -2.9 | 0.72 | 4.3 | [-0.931, +0.587] |
| Base, test 2025-2026 | 16 | 31% | -0.041 | -0.6 | 0.94 | 8.5 | [-0.683, +0.711] |

The Gross line uses the same signals and rules with the recorded spread replaced by about zero. It is a post-hoc sensitivity (not in the protocol) that separates what the signals earn before costs from what BTC's quoted spread takes away; it is not a result to trade on.

### Long vs short (Base)

| | trades | win % | avg R | total R | PF | max DD (R) | 95% interval of avg R |
|---|---:|---:|---:|---:|---:|---:|---|
| LONG | 41 | 34% | -0.281 | -11.5 | 0.68 | 16.6 | [-0.736, +0.189] |
| SHORT | 29 | 17% | -0.481 | -14.0 | 0.42 | 16.5 | [-0.862, -0.019] |

### By year (Base)

| | trades | win % | avg R | total R | PF | max DD (R) | 95% interval of avg R |
|---|---:|---:|---:|---:|---:|---:|---|
| 2018 | 6 | 33% | -0.162 | -1.0 | 0.76 | 3.0 | [-1.000, +0.705] |
| 2019 | 10 | 10% | -1.025 | -10.3 | 0.05 | 10.3 | [-1.312, -0.623] |
| 2020 | 10 | 30% | -0.753 | -7.5 | 0.37 | 9.7 | [-1.629, +0.266] |
| 2021 | 7 | 29% | -0.267 | -1.9 | 0.68 | 2.6 | [-1.184, +1.028] |
| 2022 | 8 | 25% | -0.168 | -1.3 | 0.78 | 3.3 | [-1.018, +1.000] |
| 2023 | 5 | 40% | -0.065 | -0.3 | 0.90 | 3.4 | [-1.153, +1.023] |
| 2024 | 8 | 25% | -0.319 | -2.5 | 0.63 | 4.2 | [-1.143, +0.826] |
| 2025 | 7 | 43% | +0.400 | +2.8 | 1.68 | 3.1 | [-0.662, +1.681] |
| 2026 | 9 | 22% | -0.384 | -3.5 | 0.52 | 5.4 | [-1.031, +0.547] |

### Exit reasons (Base)

| rule   |   count |   mean |     sum |
|:-------|--------:|-------:|--------:|
| stop   |      51 | -1.179 | -60.147 |
| target |      19 |  1.824 |  34.659 |

**Verdict (protocol rule, Base):** no evidence (avg -0.364R, lower bound -0.680, positive periods 0/3).
**Verdict (Stress):** no evidence (avg -0.401R, lower bound -0.719, positive periods 0/3).

## P9b

### Results (one position at a time, frozen backtest convention)

| | trades | win % | avg R | total R | PF | max DD (R) | 95% interval of avg R |
|---|---:|---:|---:|---:|---:|---:|---|
| Base, all | 45 | 29% | -0.331 | -14.9 | 0.61 | 17.5 | [-0.720, +0.101] |
| Stress, all | 45 | 29% | -0.356 | -16.0 | 0.59 | 18.5 | [-0.745, +0.069] |
| Gross (spread ~0), all - sensitivity, post-hoc | 45 | 31% | -0.071 | -3.2 | 0.90 | 6.6 | [-0.459, +0.361] |
| Base, dev 2018-2022 | 29 | 24% | -0.543 | -15.7 | 0.42 | 16.3 | [-0.983, -0.047] |
| Base, val 2023-2024 | 6 | 50% | +0.418 | +2.5 | 1.75 | 1.1 | [-0.686, +1.723] |
| Base, test 2025-2026 | 10 | 30% | -0.165 | -1.6 | 0.77 | 4.4 | [-1.009, +0.703] |

The Gross line uses the same signals and rules with the recorded spread replaced by about zero. It is a post-hoc sensitivity (not in the protocol) that separates what the signals earn before costs from what BTC's quoted spread takes away; it is not a result to trade on.

### Long vs short (Base)

| | trades | win % | avg R | total R | PF | max DD (R) | 95% interval of avg R |
|---|---:|---:|---:|---:|---:|---:|---|
| LONG | 28 | 32% | -0.319 | -8.9 | 0.64 | 12.2 | [-0.841, +0.261] |
| SHORT | 17 | 24% | -0.351 | -6.0 | 0.54 | 9.3 | [-0.839, +0.284] |

### By year (Base)

| | trades | win % | avg R | total R | PF | max DD (R) | 95% interval of avg R |
|---|---:|---:|---:|---:|---:|---:|---|
| 2018 | 3 | 33% | -0.133 | -0.4 | 0.80 | 1.0 | [-1.000, +1.600] |
| 2019 | 7 | 14% | -1.036 | -7.3 | 0.07 | 7.3 | [-1.429, -0.461] |
| 2020 | 7 | 29% | -0.554 | -3.9 | 0.48 | 5.3 | [-1.593, +0.709] |
| 2021 | 7 | 29% | -0.267 | -1.9 | 0.68 | 2.6 | [-1.184, +0.740] |
| 2022 | 5 | 20% | -0.469 | -2.3 | 0.42 | 2.3 | [-1.044, +0.638] |
| 2023 | 2 | 50% | +0.237 | +0.5 | 1.43 | 1.1 | [-1.114, +1.588] |
| 2024 | 4 | 50% | +0.508 | +2.0 | 1.92 | 1.1 | [-1.110, +2.127] |
| 2025 | 3 | 33% | -0.066 | -0.2 | 0.90 | 1.0 | [-1.000, +1.803] |
| 2026 | 7 | 29% | -0.207 | -1.5 | 0.72 | 3.4 | [-1.042, +0.686] |

### Exit reasons (Base)

| rule   |   count |   mean |     sum |
|:-------|--------:|-------:|--------:|
| stop   |      32 | -1.18  | -37.774 |
| target |      13 |  1.761 |  22.888 |

**Verdict (protocol rule, Base):** no evidence (avg -0.331R, lower bound -0.705, positive periods 1/3).
**Verdict (Stress):** no evidence (avg -0.356R, lower bound -0.741, positive periods 1/3).

## S4

### Results (one position at a time, frozen backtest convention)

| | trades | win % | avg R | total R | PF | max DD (R) | 95% interval of avg R |
|---|---:|---:|---:|---:|---:|---:|---|
| Base, all | 235 | 38% | +0.093 | +21.9 | 1.20 | 10.4 | [-0.077, +0.274] |
| Stress, all | 235 | 37% | +0.084 | +19.6 | 1.18 | 10.5 | [-0.089, +0.261] |
| Gross (spread ~0), all - sensitivity, post-hoc | 252 | 41% | +0.275 | +69.2 | 1.66 | 7.6 | [+0.082, +0.473] |
| Base, dev 2018-2022 | 110 | 39% | +0.012 | +1.3 | 1.03 | 10.4 | [-0.209, +0.250] |
| Base, val 2023-2024 | 63 | 37% | +0.284 | +17.9 | 1.65 | 6.5 | [-0.096, +0.716] |
| Base, test 2025-2026 | 62 | 37% | +0.043 | +2.7 | 1.09 | 6.8 | [-0.268, +0.389] |

The Gross line uses the same signals and rules with the recorded spread replaced by about zero. It is a post-hoc sensitivity (not in the protocol) that separates what the signals earn before costs from what BTC's quoted spread takes away; it is not a result to trade on.

### Long vs short (Base)

| | trades | win % | avg R | total R | PF | max DD (R) | 95% interval of avg R |
|---|---:|---:|---:|---:|---:|---:|---|
| LONG | 134 | 37% | +0.155 | +20.7 | 1.34 | 8.1 | [-0.086, +0.410] |
| SHORT | 101 | 39% | +0.012 | +1.2 | 1.03 | 9.6 | [-0.223, +0.266] |

### By year (Base)

| | trades | win % | avg R | total R | PF | max DD (R) | 95% interval of avg R |
|---|---:|---:|---:|---:|---:|---:|---|
| 2018 | 20 | 45% | -0.140 | -2.8 | 0.68 | 2.9 | [-0.510, +0.223] |
| 2019 | 16 | 31% | +0.065 | +1.0 | 1.10 | 4.8 | [-0.708, +1.050] |
| 2020 | 19 | 42% | +0.033 | +0.6 | 1.07 | 6.0 | [-0.423, +0.533] |
| 2021 | 21 | 38% | +0.109 | +2.3 | 1.30 | 3.2 | [-0.306, +0.545] |
| 2022 | 34 | 38% | +0.005 | +0.2 | 1.01 | 6.0 | [-0.397, +0.461] |
| 2023 | 26 | 38% | +0.551 | +14.3 | 2.49 | 4.0 | [-0.109, +1.277] |
| 2024 | 37 | 35% | +0.097 | +3.6 | 1.20 | 6.5 | [-0.358, +0.611] |
| 2025 | 30 | 37% | -0.019 | -0.6 | 0.96 | 4.3 | [-0.446, +0.470] |
| 2026 | 32 | 38% | +0.101 | +3.2 | 1.22 | 5.3 | [-0.343, +0.634] |

### Exit reasons (Base)

| rule        |   count |   mean |     sum |
|:------------|--------:|-------:|--------:|
| be_or_trail |     183 |  0.405 |  74.033 |
| sl          |      52 | -1.002 | -52.106 |

**Verdict (protocol rule, Base):** no evidence (avg +0.093R, lower bound -0.081, positive periods 3/3).
**Verdict (Stress):** no evidence (avg +0.084R, lower bound -0.091, positive periods 3/3).

## S4N

### Results (one position at a time, frozen backtest convention)

| | trades | win % | avg R | total R | PF | max DD (R) | 95% interval of avg R |
|---|---:|---:|---:|---:|---:|---:|---|
| Base, all | 234 | 38% | +0.093 | +21.8 | 1.20 | 10.8 | [-0.078, +0.280] |
| Stress, all | 234 | 37% | +0.083 | +19.5 | 1.18 | 10.9 | [-0.088, +0.264] |
| Gross (spread ~0), all - sensitivity, post-hoc | 251 | 41% | +0.273 | +68.5 | 1.65 | 7.6 | [+0.082, +0.481] |
| Base, dev 2018-2022 | 109 | 39% | +0.011 | +1.2 | 1.02 | 10.8 | [-0.205, +0.252] |
| Base, val 2023-2024 | 63 | 37% | +0.284 | +17.9 | 1.65 | 6.5 | [-0.106, +0.725] |
| Base, test 2025-2026 | 62 | 37% | +0.043 | +2.7 | 1.09 | 6.8 | [-0.276, +0.388] |

The Gross line uses the same signals and rules with the recorded spread replaced by about zero. It is a post-hoc sensitivity (not in the protocol) that separates what the signals earn before costs from what BTC's quoted spread takes away; it is not a result to trade on.

### Long vs short (Base)

| | trades | win % | avg R | total R | PF | max DD (R) | 95% interval of avg R |
|---|---:|---:|---:|---:|---:|---:|---|
| LONG | 134 | 37% | +0.149 | +19.9 | 1.32 | 8.1 | [-0.089, +0.417] |
| SHORT | 100 | 38% | +0.019 | +1.9 | 1.04 | 9.6 | [-0.227, +0.286] |

### By year (Base)

| | trades | win % | avg R | total R | PF | max DD (R) | 95% interval of avg R |
|---|---:|---:|---:|---:|---:|---:|---|
| 2018 | 20 | 45% | -0.140 | -2.8 | 0.68 | 2.9 | [-0.506, +0.219] |
| 2019 | 16 | 31% | +0.065 | +1.0 | 1.10 | 4.8 | [-0.715, +1.037] |
| 2020 | 19 | 42% | +0.011 | +0.2 | 1.02 | 6.0 | [-0.455, +0.521] |
| 2021 | 21 | 38% | +0.091 | +1.9 | 1.24 | 3.6 | [-0.329, +0.547] |
| 2022 | 33 | 36% | +0.026 | +0.8 | 1.05 | 5.2 | [-0.381, +0.496] |
| 2023 | 26 | 38% | +0.551 | +14.3 | 2.49 | 4.0 | [-0.102, +1.299] |
| 2024 | 37 | 35% | +0.097 | +3.6 | 1.20 | 6.5 | [-0.349, +0.625] |
| 2025 | 30 | 37% | -0.019 | -0.6 | 0.96 | 4.3 | [-0.437, +0.469] |
| 2026 | 32 | 38% | +0.101 | +3.2 | 1.22 | 5.3 | [-0.352, +0.638] |

### Exit reasons (Base)

| rule        |   count |   mean |     sum |
|:------------|--------:|-------:|--------:|
| be_or_trail |     182 |  0.406 |  73.88  |
| sl          |      52 | -1.002 | -52.089 |

**Verdict (protocol rule, Base):** no evidence (avg +0.093R, lower bound -0.081, positive periods 3/3).
**Verdict (Stress):** no evidence (avg +0.083R, lower bound -0.089, positive periods 3/3).

## forward_h4pb

### Results (one position at a time, frozen backtest convention)

| | trades | win % | avg R | total R | PF | max DD (R) | 95% interval of avg R |
|---|---:|---:|---:|---:|---:|---:|---|
| Base, all | 325 | 24% | -0.191 | -62.1 | 0.74 | 72.9 | [-0.348, -0.028] |
| Stress, all | 325 | 24% | -0.216 | -70.1 | 0.72 | 80.5 | [-0.375, -0.047] |
| Gross (spread ~0), all - sensitivity, post-hoc | 292 | 30% | +0.039 | +11.4 | 1.06 | 21.6 | [-0.147, +0.225] |
| Base, dev 2018-2022 | 174 | 21% | -0.293 | -50.9 | 0.62 | 63.6 | [-0.493, -0.069] |
| Base, val 2023-2024 | 87 | 28% | -0.063 | -5.5 | 0.91 | 16.1 | [-0.374, +0.266] |
| Base, test 2025-2026 | 64 | 25% | -0.090 | -5.8 | 0.87 | 17.8 | [-0.461, +0.297] |

The Gross line uses the same signals and rules with the recorded spread replaced by about zero. It is a post-hoc sensitivity (not in the protocol) that separates what the signals earn before costs from what BTC's quoted spread takes away; it is not a result to trade on.

### Long vs short (Base)

| | trades | win % | avg R | total R | PF | max DD (R) | 95% interval of avg R |
|---|---:|---:|---:|---:|---:|---:|---|
| LONG | 204 | 25% | -0.148 | -30.2 | 0.80 | 40.9 | [-0.351, +0.057] |
| SHORT | 121 | 21% | -0.264 | -31.9 | 0.65 | 43.3 | [-0.513, +0.006] |

### By year (Base)

| | trades | win % | avg R | total R | PF | max DD (R) | 95% interval of avg R |
|---|---:|---:|---:|---:|---:|---:|---|
| 2018 | 27 | 22% | -0.165 | -4.5 | 0.79 | 15.0 | [-0.704, +0.481] |
| 2019 | 25 | 8% | -0.789 | -19.7 | 0.11 | 19.7 | [-1.000, -0.512] |
| 2020 | 42 | 17% | -0.422 | -17.7 | 0.48 | 26.2 | [-0.792, +0.001] |
| 2021 | 32 | 28% | -0.125 | -4.0 | 0.82 | 13.1 | [-0.606, +0.428] |
| 2022 | 48 | 27% | -0.105 | -5.0 | 0.85 | 12.1 | [-0.507, +0.351] |
| 2023 | 42 | 19% | -0.283 | -11.9 | 0.63 | 16.1 | [-0.674, +0.176] |
| 2024 | 45 | 36% | +0.143 | +6.4 | 1.23 | 9.1 | [-0.318, +0.629] |
| 2025 | 38 | 21% | -0.166 | -6.3 | 0.78 | 13.1 | [-0.639, +0.363] |
| 2026 | 26 | 31% | +0.021 | +0.6 | 1.03 | 8.0 | [-0.554, +0.668] |

### Exit reasons (Base)

| rule   |   count |   mean |      sum |
|:-------|--------:|-------:|---------:|
| TIME30 |      41 |  0.631 |   25.853 |
| stop   |     235 | -1     | -235     |
| target |      49 |  3     |  147     |

### Overlapping positions allowed (the live / demo behaviour), Base

| | trades | win % | avg R | total R | PF | max DD (R) | 95% interval of avg R |
|---|---:|---:|---:|---:|---:|---:|---|
| all signals | 783 | 24% | -0.141 | -110.1 | 0.81 | 152.3 | [-0.248, -0.032] |

**Verdict (protocol rule, Base):** no evidence (avg -0.191R, lower bound -0.351, positive periods 0/3).
**Verdict (Stress):** no evidence (avg -0.216R, lower bound -0.373, positive periods 0/3).

## forward_h4b

Signals found by the frozen strategy 2018-2026: **3339**. Removed by the frozen 15% cost filter ((spread + $0.20) / stop): **3215**. Traded: **121**. At BTC's recorded spread the frozen filter removes almost every signal, so the result below rests on a small, selected remainder (the cheapest-spread, widest-stop signals).

### Results (one position at a time, frozen backtest convention)

| | trades | win % | avg R | total R | PF | max DD (R) | 95% interval of avg R |
|---|---:|---:|---:|---:|---:|---:|---|
| Base, all | 121 | 24% | -0.217 | -26.3 | 0.70 | 48.1 | [-0.467, +0.050] |
| Stress, all | 121 | 24% | -0.294 | -35.5 | 0.63 | 54.9 | [-0.541, -0.025] |
| Gross (spread ~0), all - sensitivity, post-hoc | 3333 | 27% | -0.001 | -2.2 | 1.00 | 111.6 | [-0.058, +0.057] |
| Base, dev 2018-2022 | 17 | 29% | -0.101 | -1.7 | 0.85 | 6.0 | [-0.766, +0.648] |
| Base, val 2023-2024 | 3 | 67% | +1.667 | +5.0 | 6.00 | 1.0 | [-1.000, +3.000] |
| Base, test 2025-2026 | 101 | 22% | -0.293 | -29.6 | 0.61 | 48.1 | [-0.546, -0.023] |

The Gross line uses the same signals and rules with the recorded spread replaced by about zero. It is a post-hoc sensitivity (not in the protocol) that separates what the signals earn before costs from what BTC's quoted spread takes away; it is not a result to trade on.
Without the spread the frozen cost filter removes 0 of 3339 signals; 3335 are traded.

### Long vs short (Base)

| | trades | win % | avg R | total R | PF | max DD (R) | 95% interval of avg R |
|---|---:|---:|---:|---:|---:|---:|---|
| LONG | 58 | 31% | -0.097 | -5.6 | 0.85 | 19.2 | [-0.455, +0.294] |
| SHORT | 63 | 17% | -0.328 | -20.7 | 0.58 | 32.4 | [-0.656, +0.044] |

### By year (Base)

| | trades | win % | avg R | total R | PF | max DD (R) | 95% interval of avg R |
|---|---:|---:|---:|---:|---:|---:|---|
| 2018 | 12 | 42% | +0.274 | +3.3 | 1.52 | 4.0 | [-0.570, +1.275] |
| 2022 | 5 | 0% | -1.000 | -5.0 | 0.00 | 5.0 | [-1.000, -1.000] |
| 2024 | 3 | 67% | +1.667 | +5.0 | 6.00 | 1.0 | [-1.000, +3.000] |
| 2025 | 51 | 24% | -0.219 | -11.2 | 0.70 | 27.0 | [-0.589, +0.194] |
| 2026 | 50 | 20% | -0.368 | -18.4 | 0.52 | 22.3 | [-0.707, +0.018] |

### Exit reasons (Base)

| rule     |   count |   mean |     sum |
|:---------|--------:|-------:|--------:|
| ROLLOVER |       7 |  1.113 |   7.789 |
| TIME     |      11 |  0.086 |   0.948 |
| stop     |      86 | -1.001 | -86.051 |
| target   |      17 |  3     |  51     |

**Verdict (protocol rule, Base):** no evidence (avg -0.217R, lower bound -0.466, positive periods 1/3).
**Verdict (Stress):** no evidence (avg -0.294R, lower bound -0.542, positive periods 1/3).

## P6 and P9b: what the dollar limits do on BTC

Frozen limits: S/R-setup stop between $1.5 and $15.0, zones $0.3-$3.0, buffer $0.5; P6 needs a stop of at least 1.5 x ATR(14), P9b 2.5 x. Pattern setups (flags, triple bottom, hammer) are bounded by ATR, not by the $15 cap.

- Sample check, calmest year-start window 2019-01..2019-07: 12236 M15 bars, signals P6 6, P9b 2; M15 ATR(14) median $15.2, 5th percentile $5.8.
- Sample check, recent window 2025-09..2026-11: 43215 M15 bars, signals P6 13, P9b 8; M15 ATR(14) median $215.0, 5th percentile $79.2.

So the S/R setups can fire only in calm periods (ATR(14) below about $10 on M15), mostly 2018-2020; the pattern setups are what trades in the later, volatile years. The full results are in the P6 and P9b sections above.

## Benchmark: BTC buy and hold

Close 1,196 (2017-04-18) -> 59,874 (2026-11-24): x50.0.
- dev 2018-2022: +12%
- val 2023-2024: +466%
- test 2025-2026: -37%

## Caveats

- Swap is not modelled (long about -$24 per 1.0 lot per day).
- The recorded spread is about $126-128 in almost every bar of 2019-2021 and $30-95 afterwards (see the audit). The 2019-2021 values look like a placeholder rather than real quotes, and they are larger than a whole H4 ATR in 2018-2019. Base results for 2018-2022 are therefore dominated by cost and should be read together with the Gross line.
- 2018-2021 data covers ~70% of calendar hours (24/5); 24/7 from 2022. Recorded spreads vary from $30 to $128 by year (see the audit).
- S4 and S4N have a long bias in a market that rose 50x; the long/short tables show how much of the result is the market.
- Eight strategy/cost lines were examined; a single interval barely above zero would be weak evidence.