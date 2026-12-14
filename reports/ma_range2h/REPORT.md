# MA 1m: 2-hour range check on top of ADX

Plan and pass rule: research/ma_range2h/PLAN.md (written before this run). Same trades and exits as research/ma_any_of_three.

## $ per trade

| Rule | ticks DEV | ticks OOS | 2015-19 | 2020-22 |
|---|---|---|---|---|
| ALL every crossover | -0.36 | -0.28 | -0.10 | -0.38 |
| A ADX15 >= 25 (live) | -0.32 | -0.27 | -0.06 | -0.31 |
| A+R30 range >= 0.30% | -0.34 | -0.26 | -0.12 | -0.31 |
| A+R40 range >= 0.40% | -0.44 | -0.29 | -0.14 | -0.38 |

## Total $ (trades)

| Rule | ticks DEV | ticks OOS | 2015-19 | 2020-22 |
|---|---|---|---|---|
| ALL every crossover | -634 (1740) | -618 (2195) | -8246 (84068) | -19308 (51210) |
| A ADX15 >= 25 (live) | -227 (708) | -282 (1032) | -2265 (38303) | -6873 (21999) |
| A+R30 range >= 0.30% | -211 (619) | -230 (895) | -2051 (17161) | -4188 (13417) |
| A+R40 range >= 0.40% | -211 (476) | -212 (722) | -1506 (10573) | -3539 (9275) |

## Verdict

- A+R30 range >= 0.30%: $ per trade better than A in 2 of 4 columns, total not lower in 4 of 4 -> NOT BETTER.
- A+R40 range >= 0.40%: $ per trade better than A in 0 of 4 columns, total not lower in 4 of 4 -> NOT BETTER.
- **Result: NOT BETTER.**

Share of tick-period crossovers with a 2-hour range under 0.30%: 13%; under 0.40%: 34%. In 2015-22: 59% and 75%.
