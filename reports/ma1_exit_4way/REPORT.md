# MA 1m: four exits on real ticks

Plan and pass rule: research/ma1_exit_4way/PLAN.md (written before this run). Live ADX rule entries only; real bid/ask; 0.01 lot.

Trades: 1740 (DEV 1 Sep - 10 Oct: 708, OOS 11 Oct - 29 Nov: 1032). Share of trades that were +$5 or better at some point within 60 min: 55%; +$10 or better: 29%.

| Exit | DEV total $ | OOS total $ | All $ | $ per trade | Win % | Worst trade $ | Max drawdown $ |
|---|---|---|---|---|---|---|---|
| A. Live now: quick exit, stop -6, nothing else | -315.5 | -200.9 | -516.4 | -0.297 | 28 | -7.29 | 566.7 |
| B. No quick exit, stop -6, close at 60 min (owner) | -259.3 | -129.6 | -388.9 | -0.224 | 37 | -7.65 | 617.4 |
| C. B + profit ladder | -231.9 | -472.9 | -704.8 | -0.405 | 61 | -7.65 | 736.7 |
| D. B + take profit at +5 | -132.8 | -277.6 | -410.3 | -0.236 | 51 | -7.65 | 432.6 |
| A2. Before the freeze: quick exit + ladder + EMA exit (reference) | -227.0 | -281.7 | -508.7 | -0.292 | 41 | -6.67 | 529.1 |

## How trades ended

- A: 60 min 319 (+2608.0), data end 16 (+43.8), quick exit 1045 (-968.4), stop -6 360 (-2199.9)
- B: 60 min 783 (+5068.1), data end 58 (+26.8), stop -6 899 (-5483.9)
- C: 60 min 145 (+646.7), data end 45 (-18.5), profit lock 974 (+2178.8), stop -6 576 (-3511.8)
- D: 60 min 159 (-62.1), data end 47 (-36.8), stop -6 728 (-4439.6), target +5 806 (+4128.2)

## Verdict (rule in PLAN.md)

- B. No quick exit, stop -6, close at 60 min (owner): BEATS A in both halves
- C. B + profit ladder: does NOT beat A in both halves
- D. B + take profit at +5: does NOT beat A in both halves
- **Result: B. No quick exit, stop -6, close at 60 min (owner) is the best**
