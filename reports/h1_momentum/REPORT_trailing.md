# Trailing stop for the H1 breakout BUY

Plan and pass rule: `research/h1_momentum/PLAN_trailing.md`.

Check: Keep reproduces the earlier V1 result exactly (988 trades, +146.0R).

## How far did Keep's losing trades go before the stop?

| Reached before the stop | trades | share of losers |
|---|---|---|
| +0.5R or more | 344 | 50% |
| +1R or more | 202 | 29% |
| +1.5R or more | 122 | 18% |
| +2R or more | 72 | 10% |
| +2.5R or more | 24 | 3% |

Losing (stopped) trades: 690. 3R winners: 273. Of these winners, 82 (30%) came back to the ENTRY after first reaching +1R; 68 (25%) came back to +1R after first reaching +2R.

## Same entries as Keep (main comparison)

| Measure | Keep | A breakeven | B steps | C late step | D trail 1R after +1R | E trail 1.2R |
|---|---|---|---|---|---|---|
| trades | 988 | 988 | 988 | 988 | 988 | 988 |
| total R | 146.0 | 91.3 | 92.1 | 159.4 | 67.8 | 73.4 |
| average R | 0.148 | 0.092 | 0.093 | 0.161 | 0.069 | 0.074 |
| profitable % | 29.5 | 19.7 | 27.6 | 37.0 | 47.9 | 36.4 |
| about breakeven % | 0.1 | 30.8 | 22.9 | 0.1 | 2.6 | 2.7 |
| full losses (-1R or worse) % | 69.8 | 49.4 | 49.4 | 62.6 | 49.4 | 20.6 |
| reached 3R | 273 | 191 | 153 | 205 | 87 | 108 |
| largest fall R | 35.1 | 36.3 | 36.7 | 25.6 | 30.0 | 31.8 |
| longest losing streak | 17 | 9 | 9 | 11 | 9 | 11 |

## What changes against Keep

| Measure | A breakeven | B steps | C late step | D trail 1R after +1R | E trail 1.2R |
|---|---|---|---|---|---|
| full losses made smaller | 202 | 202 | 72 | 202 | 487 |
| 3R winners lost | 82 | 120 | 68 | 186 | 165 |
| R gained on trades helped | 206.1 | 269.2 | 152.0 | 335.9 | 368.1 |
| R lost on trades hurt | -260.9 | -323.1 | -138.6 | -414.1 | -440.7 |
| net change R | -54.8 | -53.9 | 13.4 | -78.2 | -72.6 |

## Pass rule

| Version | difference per trade | 99% lower bound | by period 14-17 / 18-22 / 23-26 | stress A | stress B | result |
|---|---|---|---|---|---|---|
| A breakeven | -0.055 | -0.133 | -0.020 / -0.050 / -0.097 | -0.056 | -0.059 | not shown better |
| B steps | -0.055 | -0.148 | +0.045 / -0.048 / -0.160 | -0.058 | -0.061 | not shown better |
| C late step | +0.014 | -0.051 | +0.100 / +0.007 / -0.063 | -0.005 | -0.003 | not shown better |
| D trail 1R after +1R | -0.079 | -0.177 | -0.007 / -0.049 / -0.187 | -0.081 | -0.080 | not shown better |
| E trail 1.2R | -0.073 | -0.178 | +0.038 / -0.067 / -0.190 | -0.066 | -0.059 | not shown better |

## Each version on its own (one trade at a time)

### Primary: recorded spread

| Measure | Keep | A breakeven | B steps | C late step | D trail 1R after +1R | E trail 1.2R |
|---|---|---|---|---|---|---|
| trades | 988 | 1035 | 1042 | 1000 | 1065 | 1084 |
| total R | 146.0 | 85.3 | 84.1 | 151.4 | 58.5 | 67.1 |
| average R | 0.148 | 0.082 | 0.081 | 0.151 | 0.055 | 0.062 |
| profitable % | 29.5 | 19.4 | 27.2 | 36.7 | 47.4 | 36.1 |
| about breakeven % | 0.1 | 31.0 | 23.0 | 0.1 | 2.7 | 2.7 |
| full losses (-1R or worse) % | 69.8 | 49.5 | 49.7 | 62.9 | 49.8 | 20.7 |
| reached 3R | 273 | 197 | 159 | 206 | 90 | 112 |
| largest fall R | 35.1 | 41.3 | 41.7 | 26.6 | 37.0 | 36.4 |
| longest losing streak | 17 | 9 | 9 | 11 | 9 | 11 |

### Stress A: $0.55 spread

| Measure | Keep | A breakeven | B steps | C late step | D trail 1R after +1R | E trail 1.2R |
|---|---|---|---|---|---|---|
| trades | 992 | 1038 | 1044 | 1004 | 1067 | 1086 |
| total R | 92.3 | 33.6 | 31.6 | 83.1 | 2.7 | 17.5 |
| average R | 0.093 | 0.032 | 0.03 | 0.083 | 0.003 | 0.016 |
| profitable % | 28.1 | 18.8 | 26.1 | 34.7 | 45.4 | 34.5 |
| about breakeven % | 0.1 | 28.6 | 21.3 | 0.1 | 1.8 | 2.3 |
| full losses (-1R or worse) % | 71.3 | 52.6 | 52.7 | 64.7 | 52.9 | 24.4 |
| reached 3R | 261 | 191 | 154 | 193 | 89 | 108 |
| largest fall R | 41.2 | 47.9 | 49.3 | 38.5 | 48.3 | 47.0 |
| longest losing streak | 17 | 11 | 11 | 11 | 11 | 11 |

### Stress B: spread + $0.20 slippage

| Measure | Keep | A breakeven | B steps | C late step | D trail 1R after +1R | E trail 1.2R |
|---|---|---|---|---|---|---|
| trades | 992 | 1038 | 1045 | 1005 | 1068 | 1086 |
| total R | 97.0 | 35.7 | 30.6 | 86.9 | 5.7 | 27.0 |
| average R | 0.098 | 0.034 | 0.029 | 0.087 | 0.005 | 0.025 |
| profitable % | 28.2 | 18.7 | 26.0 | 34.8 | 45.5 | 35.1 |
| about breakeven % | 0.1 | 29.2 | 21.6 | 0.1 | 2.0 | 2.3 |
| full losses (-1R or worse) % | 71.2 | 52.1 | 52.3 | 64.7 | 52.5 | 23.7 |
| reached 3R | 263 | 190 | 152 | 194 | 88 | 109 |
| largest fall R | 41.2 | 50.9 | 51.3 | 36.7 | 53.3 | 44.4 |
| longest losing streak | 17 | 11 | 11 | 11 | 11 | 11 |

## Total R by period (same entries)

| Measure | 2014-2017 | 2018-2022 | 2023-2026 |
|---|---|---|---|
| Keep | 16.3 | 49.4 | 80.3 |
| A breakeven | 10.4 | 30.5 | 50.4 |
| B steps | 29.9 | 31.3 | 31.0 |
| C late step | 46.3 | 52.0 | 61.1 |
| D trail 1R after +1R | 14.1 | 30.9 | 22.8 |
| E trail 1.2R | 27.7 | 23.9 | 21.9 |
