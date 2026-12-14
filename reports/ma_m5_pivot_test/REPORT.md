# MA 5m: daily pivot rule on or off, real ticks

Plan: research/ma_m5_pivot_test/PLAN.md (written before any result). Read-only. 0.01 lot, $.

## Slippage 0.12

| Case | Period | Trades | Win % | Avg $ | Total $ | Worst day $ | Max drawdown $ |
|---|---|---|---|---|---|---|---|
| A LIVE (pivot rule on) | P1 5 Sep-31 Oct | 58 | 45 | -1.27 | -73.4 | -28.0 | 80.6 |
| A LIVE (pivot rule on) | P2 2 Nov-10 Dec | 28 | 64 | 5.03 | 140.9 | -26.5 | 34.3 |
| B NO PIVOT RULE | P1 5 Sep-31 Oct | 70 | 44 | -1.42 | -99.6 | -29.9 | 100.4 |
| B NO PIVOT RULE | P2 2 Nov-10 Dec | 43 | 56 | 2.34 | 100.7 | -43.1 | 48.8 |

## Slippage 0.3

| Case | Period | Trades | Win % | Avg $ | Total $ | Worst day $ | Max drawdown $ |
|---|---|---|---|---|---|---|---|
| A LIVE (pivot rule on) | P1 5 Sep-31 Oct | 58 | 45 | -1.38 | -80.3 | -28.0 | 85.0 |
| A LIVE (pivot rule on) | P2 2 Nov-10 Dec | 28 | 64 | 4.90 | 137.3 | -26.7 | 35.2 |
| B NO PIVOT RULE | P1 5 Sep-31 Oct | 70 | 44 | -1.54 | -108.0 | -30.2 | 108.3 |
| B NO PIVOT RULE | P2 2 Nov-10 Dec | 43 | 56 | 2.22 | 95.5 | -43.5 | 49.4 |

Trades only B takes (slippage 0.12): 27, won 11, total -66.3. (Not exact: taking them can also block or move later trades, one trade at a time.)

## Verdict (rule in PLAN.md)

- **B NO PIVOT RULE: NOT BETTER - keep the pivot rule**

Limits: daily loss stop, broker minimum stop distance and health checks not simulated; one 3-month window.
