# Tighten the stop on a 5-minute spike? (forward_h4pb)

Plan and decision rule: `research/spike_stop/PLAN.md`.

885 trades followed on M5 (115 signals skipped: unfinished or no M5 data). Spikes of 2.5x or more (either direction): 7.1 per trading day on average.

## Spike = 2.5x  (primary)

| Measure | Keep | A behind spike | B half distance | C close |
|---|---|---|---|---|
| average R | 0.21 | 0.023 | 0.063 | 0.002 |
| total R | 186.2 | 20.5 | 56.1 | 2.0 |
| profitable % | 33.2 | 37.5 | 34.2 | 37.7 |
| average losing trade R | -0.99 | -0.49 | -0.6 | -0.46 |
| largest drawdown R (closed trades) | 86.7 | 40.1 | 49.1 | 34.4 |
| trades with a spike action | 0 | 744 | 744 | 744 |
| trades better than Keep | 0 | 476 | 478 | 478 |
| trades worse than Keep | 0 | 259 | 201 | 266 |
| 3R winners reached | 230 | 36 | 89 | 27 |
| of Keep's winners, lost | 0 | 194 | 141 | 203 |

- A behind spike: average difference from Keep -0.187R per trade, 95% range -0.353 to -0.024.
- B half distance: average difference from Keep -0.147R per trade, 95% range -0.294 to -0.005.
- C close: average difference from Keep -0.208R per trade, 95% range -0.380 to -0.037.

### Total R by period (2.5x)

| Measure | 2014-2017 | 2018-2022 | 2023-2026 |
|---|---|---|---|
| Keep | 60.2 | -14.5 | 140.5 |
| A behind spike | -15.6 | -9.8 | 45.9 |
| B half distance | -3.1 | -15.5 | 74.7 |
| C close | -9.6 | -14.5 | 26.1 |

## Spike = 2.0x  (information only)

| Measure | Keep | A behind spike | B half distance | C close |
|---|---|---|---|---|
| average R | 0.21 | -0.045 | -0.01 | -0.046 |
| total R | 186.2 | -39.9 | -8.6 | -41.1 |
| profitable % | 33.2 | 34.9 | 33.7 | 34.6 |
| average losing trade R | -0.99 | -0.37 | -0.49 | -0.34 |
| largest drawdown R (closed trades) | 86.7 | 51.0 | 44.4 | 47.2 |
| trades with a spike action | 0 | 821 | 821 | 821 |
| trades better than Keep | 0 | 535 | 533 | 536 |
| trades worse than Keep | 0 | 282 | 248 | 285 |
| 3R winners reached | 230 | 12 | 47 | 8 |
| of Keep's winners, lost | 0 | 218 | 183 | 222 |

- A behind spike: average difference from Keep -0.255R per trade, 95% range -0.439 to -0.068.
- B half distance: average difference from Keep -0.220R per trade, 95% range -0.390 to -0.048.
- C close: average difference from Keep -0.257R per trade, 95% range -0.442 to -0.070.

## Spike = 3.0x  (information only)

| Measure | Keep | A behind spike | B half distance | C close |
|---|---|---|---|---|
| average R | 0.21 | 0.016 | 0.112 | -0.019 |
| total R | 186.2 | 14.6 | 99.4 | -16.7 |
| profitable % | 33.2 | 36.0 | 33.7 | 36.8 |
| average losing trade R | -0.99 | -0.61 | -0.69 | -0.57 |
| largest drawdown R (closed trades) | 86.7 | 68.0 | 53.7 | 65.5 |
| trades with a spike action | 0 | 646 | 646 | 646 |
| trades better than Keep | 0 | 397 | 397 | 399 |
| trades worse than Keep | 0 | 230 | 154 | 247 |
| 3R winners reached | 230 | 62 | 135 | 43 |
| of Keep's winners, lost | 0 | 168 | 95 | 187 |

- A behind spike: average difference from Keep -0.194R per trade, 95% range -0.337 to -0.053.
- B half distance: average difference from Keep -0.098R per trade, 95% range -0.220 to +0.018.
- C close: average difference from Keep -0.229R per trade, 95% range -0.383 to -0.076.

## Verdict under the pre-written rule: NO spike rule is supported
