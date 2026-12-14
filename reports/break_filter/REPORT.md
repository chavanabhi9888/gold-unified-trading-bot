# Break filter: skip trades against a fresh break of yesterday's high / low

Plan and pass rule: research/break_filter/PLAN.md (written before this run). Research only.

## MA 1m (live ADX rule = A)

| | ticks DEV | ticks OOS | 2015-19 | 2020-22 |
|---|---|---|---|---|
| A live: total $ (trades) | -227 (708) | -282 (1032) | -2265 (38303) | -6873 (21999) |
| A + break filter | -199 (685) | -276 (1006) | -2351 (37336) | -6850 (21396) |
| Skipped trades: $ (count, per trade) | -28 (23, -1.21/trade) | -6 (26, -0.22/trade) | +86 (967, +0.09/trade) | -23 (603, -0.04/trade) |

**MA 1m: filter better in 3 of 4 columns -> NOT BETTER.**

## Level bounce (SR_M15)

| Period | Slippage | LIVE trades | LIVE total $ | FILTER trades | FILTER total $ | Change $ |
|---|---|---|---|---|---|---|
| A) owner levels 08 Dec-11 Dec | 0.12 | 9 | -0.9 | 9 | -3.6 | -2.8 |
| A) owner levels 08 Dec-11 Dec | 0.3 | 9 | -2.3 | 9 | -5.1 | -2.8 |
| B) pivot proxy 03 Sep-11 Dec | 0.12 | 232 | -42.5 | 228 | -6.8 | +35.6 |
| B) pivot proxy 03 Sep-11 Dec | 0.3 | 232 | -82.1 | 228 | -45.5 | +36.5 |

**Level bounce: HELPS.**

