# MA scalp 1m: quick exit on or off, real ticks

Plan and pass rule: research/s1_quick_exit/PLAN.md (written before this run). 0.01 lot, real bid/ask.

Trades: 1740 (DEV: 708, OOS: 1032)

| Version | DEV $ | OOS $ | All $ | $ per trade | Win % | Worst $ | Max drawdown $ |
|---|---|---|---|---|---|---|---|
| A. Live now: quick exit 42 s, stop -2.5, target +4, 60 min | -282.7 | -302.3 | -585.0 | -0.336 | 31 | -3.72 | 589.3 |
| B. No quick exit, stop -2.5, target +4, 60 min | -207.1 | -332.5 | -539.6 | -0.310 | 34 | -3.80 | 543.8 |

## How trades ended

- A: 60 min 1 (+1.4), data end 1 (+1.9), quick exit 1236 (-570.8), stop -2.5 311 (-811.4), target +4 191 (+793.9)
- B: 60 min 9 (+10.1), data end 22 (+11.7), stop -2.5 1132 (-2937.0), target +4 577 (+2375.6)

The 1236 trades the quick exit closed: -570.8 with it, -525.3 without it (without: target +4 386, stop 821, 60 min 8).

## Verdict (rule in PLAN.md)

- **B does NOT beat A in both halves: keep the quick exit**
