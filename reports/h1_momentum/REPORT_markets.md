# GB4 on markets never used for this rule

Plan and pass rule: `research/h1_momentum/PLAN_strategy.md`.

| Market | years used | trades | win % | average R | total R | random average R | beats random | random runs at least as good % | same signals, 3R: average R | typical spread / stop % |
|---|---|---|---|---|---|---|---|---|---|---|
| SILVER | 2015-2026 (12) | 890 | 19.3 | -0.144 | -127.8 | -0.279 | yes | 0.8 | -0.154 | 24.6 |
| US500Cash | 2017-2026 (10) | 693 | 27.1 | 0.149 | 103.1 | 0.028 | yes | 5.0 | 0.087 | 5.3 |
| US100Cash | 2017-2026 (10) | 709 | 26.7 | 0.168 | 119.5 | 0.065 | yes | 7.6 | 0.117 | 4.1 |
| OILCash | 2018-2026 (9) | 640 | 23.6 | -0.012 | -7.6 | -0.013 | yes | 49.0 | -0.009 | 5.9 |
| BTCUSD | 2018-2026 (9) | 881 | 17.8 | -0.239 | -210.3 | -0.281 | yes | 20.4 | -0.253 | 16.5 |
| EURUSD | 2014-2026 (13) | 981 | 21.1 | -0.103 | -101.4 | -0.097 | no | 54.5 | -0.072 | 7.9 |
| GBPUSD | 2014-2026 (13) | 938 | 21.6 | -0.089 | -83.1 | -0.081 | no | 55.0 | -0.093 | 7.0 |
| USDJPY | 2014-2026 (13) | 958 | 25.7 | 0.047 | 45.5 | 0.015 | yes | 29.1 | 0.052 | 6.6 |

## Pass rule

- 1. all together above zero: -0.039R (6690 trades, total -262.2R), 95% range -0.088 to +0.010: **FAIL**
- 2. above the random 95th percentile (-0.054; random average -0.089; random runs at least as good 1.0%): **PASS**
- 3. at least 6 of 8 markets beat random (6 of 8): **PASS**
- 4. SILVER above zero (-0.144R): **FAIL**

3R target, all together (information): -0.049R, 7046 trades, total -344.8R.

## Verdict: SIGNAL BEATS RANDOM BUT DOES NOT PAY AFTER COSTS OUTSIDE GOLD
