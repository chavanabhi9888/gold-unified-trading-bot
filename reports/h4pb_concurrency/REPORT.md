# forward_h4pb: one open trade or several?

Plan and decision rule: `research/h4pb_concurrency/PLAN.md`.

Check against the frozen engine's saved results: 977 trades matched, largest difference 3.6e-14 R. Data: 02 Jan 2014 to 20 Nov 2026, 1000 signals, 978 finished.

## Primary: recorded spread

| Measure | Several | One |
|---|---|---|
| trades | 978 | 392 |
| win % | 33.2 | 31.9 |
| average R | 0.206 | 0.114 |
| total R | 201.6 | 44.6 |
| largest drawdown R | 92.6 | 30.9 |
| total R per R of drawdown | 2.18 | 1.45 |
| longest losing streak | 24 | 12 |
| most open at once | 10 | 1 |
| worst 24 hours R | -15.8 | -3.5 |
| worst 7 days R | -17.6 | -3.9 |
| total $ (0.01 lot) | 2971 | 616 |
| largest drawdown $ | 1146 | 683 |

- Several: 978 trades, average +0.206R, 95% range +0.012 to +0.395.
- One: 392 trades, average +0.114R, 95% range -0.056 to +0.290.
- Extra trades only: 586 trades, average +0.268R, 95% range +0.034 to +0.507.

### By period

| Measure | 2014-2017 Several | 2014-2017 One | 2018-2022 Several | 2018-2022 One | 2023-2026 Several | 2023-2026 One |
|---|---|---|---|---|---|---|
| trades | 284 | 120 | 386 | 152 | 308 | 120 |
| average R | 0.246 | 0.179 | -0.031 | -0.112 | 0.466 | 0.334 |
| total R | 70.0 | 21.5 | -11.9 | -17.0 | 143.5 | 40.1 |
| largest drawdown R | 25.7 | 8.5 | 86.1 | 30.9 | 20.9 | 11.2 |
| total R per R of drawdown | 2.72 | 2.53 | -0.14 | -0.55 | 6.88 | 3.59 |

## Stress: fixed $0.55 spread

| Measure | Several | One |
|---|---|---|
| trades | 978 | 395 |
| win % | 32.4 | 30.9 |
| average R | 0.171 | 0.077 |
| total R | 167.5 | 30.2 |
| largest drawdown R | 109.9 | 34.4 |
| total R per R of drawdown | 1.52 | 0.88 |
| longest losing streak | 23 | 12 |
| most open at once | 10 | 1 |
| worst 24 hours R | -15.7 | -3.6 |
| worst 7 days R | -17.5 | -3.9 |
| total $ (0.01 lot) | 2580 | 546 |
| largest drawdown $ | 1145 | 683 |

- Several: 978 trades, average +0.171R, 95% range -0.020 to +0.359.
- One: 395 trades, average +0.077R, 95% range -0.092 to +0.254.
- Extra trades only: 583 trades, average +0.235R, 95% range +0.001 to +0.476.

### By period

| Measure | 2014-2017 Several | 2014-2017 One | 2018-2022 Several | 2018-2022 One | 2023-2026 Several | 2023-2026 One |
|---|---|---|---|---|---|---|
| trades | 284 | 120 | 386 | 155 | 308 | 120 |
| average R | 0.172 | 0.089 | -0.054 | -0.132 | 0.452 | 0.333 |
| total R | 48.9 | 10.6 | -20.7 | -20.4 | 139.2 | 40.0 |
| largest drawdown R | 28.6 | 9.2 | 94.8 | 34.0 | 24.3 | 11.2 |
| total R per R of drawdown | 1.71 | 1.15 | -0.22 | -0.6 | 5.73 | 3.58 |

## Verdict under the pre-written rule: SEVERAL ADDS VALUE
