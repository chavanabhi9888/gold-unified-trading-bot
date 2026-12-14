# MA 1m and MA 1m scalp: new entry check vs current rules, last 10 days

Plan: research/ma_entry_check_10d/PLAN.md (written before any result). Read-only. Real broker ticks; nothing was changed, deployed or approved.

Period: 2026-11-30 01:00:02.006000042 to 2026-12-08 09:23:10.788000107 (server clock). EMA 9/21 crosses found: 386. Every cross is judged by the live code; both bots use today's exits in every case. 0.01 lot, $ per trade; stop-outs add slippage.

## MA 1m scalp (MA_S1)

### Slippage 0.12

| Case | Trades | Win % | Avg $ | Total $ | Positive days | Worst day $ | Max drawdown $ | Total 95% range (by day) |
|---|---|---|---|---|---|---|---|---|
| CURRENT rules | 264 | 38 | -0.37 | -98.7 | 2/7 | -39.3 | 129.0 | -204 to 15 |
| NEW = current + trend check + pattern check | 245 | 39 | -0.35 | -86.5 | 2/7 | -38.1 | 109.5 | -175 to 6 |
| current + trend check only | 264 | 39 | -0.35 | -92.7 | 2/7 | -39.3 | 129.0 | -204 to 25 |
| current + pattern check only | 246 | 39 | -0.37 | -90.9 | 2/7 | -38.1 | 109.7 | -176 to -0 |

Trades the new check would remove from the current set: 69 (of which refused by both parts: 1); their total $-37.0, win rate 35%, average $-0.54.

### Slippage 0.3

| Case | Trades | Win % | Avg $ | Total $ | Positive days | Worst day $ | Max drawdown $ | Total 95% range (by day) |
|---|---|---|---|---|---|---|---|---|
| CURRENT rules | 264 | 38 | -0.53 | -140.8 | 1/7 | -46.1 | 161.2 | -250 to -24 |
| NEW = current + trend check + pattern check | 245 | 39 | -0.51 | -125.2 | 1/7 | -44.7 | 140.7 | -217 to -29 |
| current + trend check only | 264 | 39 | -0.51 | -134.6 | 2/7 | -46.1 | 158.2 | -250 to -15 |
| current + pattern check only | 246 | 38 | -0.53 | -130.0 | 1/7 | -44.7 | 145.5 | -220 to -37 |

Trades the new check would remove from the current set: 69 (of which refused by both parts: 1); their total $-48.3, win rate 35%, average $-0.70.

**Verdict for MA 1m scalp (MA_S1): BETTER** (total change with the new check: +12.2 at slippage 0.12, +15.6 at 0.30; the removed trades made -37.0).

How the current-rule trades ended (slippage 0.12):

| Exit | Trades | Avg $ | Total $ |
|---|---|---|---|
| stop | 140 | -2.08 | -290.7 |
| target | 30 | 4.00 | 120.0 |
| trail stop | 94 | 0.77 | 72.0 |

## MA 1m (MA_M1)

### Slippage 0.12

| Case | Trades | Win % | Avg $ | Total $ | Positive days | Worst day $ | Max drawdown $ | Total 95% range (by day) |
|---|---|---|---|---|---|---|---|---|
| CURRENT rules | 70 | 56 | -1.18 | -82.6 | 1/6 | -36.8 | 95.9 | -157 to 1 |
| NEW = current + trend check + pattern check | 66 | 59 | -0.89 | -58.6 | 1/6 | -36.8 | 78.1 | -139 to 21 |
| current + trend check only | 69 | 57 | -1.11 | -76.4 | 1/6 | -36.8 | 95.9 | -156 to 6 |
| current + pattern check only | 67 | 58 | -0.97 | -64.7 | 1/6 | -36.8 | 78.1 | -144 to 16 |

Trades the new check would remove from the current set: 5 (of which refused by both parts: 0); their total $-18.7, win rate 20%, average $-3.74.

### Slippage 0.3

| Case | Trades | Win % | Avg $ | Total $ | Positive days | Worst day $ | Max drawdown $ | Total 95% range (by day) |
|---|---|---|---|---|---|---|---|---|
| CURRENT rules | 70 | 34 | -1.35 | -94.6 | 1/6 | -39.1 | 103.9 | -170 to -10 |
| NEW = current + trend check + pattern check | 66 | 36 | -1.06 | -69.9 | 1/6 | -39.1 | 85.4 | -151 to 10 |
| current + trend check only | 69 | 35 | -1.28 | -88.3 | 1/6 | -39.1 | 103.9 | -169 to -4 |
| current + pattern check only | 67 | 36 | -1.14 | -76.2 | 1/6 | -39.1 | 85.4 | -156 to 5 |

Trades the new check would remove from the current set: 5 (of which refused by both parts: 0); their total $-19.6, win rate 20%, average $-3.92.

**Verdict for MA 1m (MA_M1): BETTER** (total change with the new check: +24.0 at slippage 0.12, +24.7 at 0.30; the removed trades made -18.7).

How the current-rule trades ended (slippage 0.12):

| Exit | Trades | Avg $ | Total $ |
|---|---|---|---|
| stop | 30 | -6.29 | -188.7 |
| time | 3 | -0.15 | -0.4 |
| trail stop | 37 | 2.88 | 106.6 |

## What each rule refuses (every cross simulated on its own, slippage 0.12)

| Bot | Rule | Crosses refused | Win % | Total $ | Avg $ |
|---|---|---|---|---|---|
| MA 1m scalp | all crosses | 386 | 38 | -161.3 | -0.42 |
| MA 1m scalp | trend check (big candle / drift) | 4 | 25 | -0.2 | -0.05 |
| MA 1m scalp | pattern check (hammer / W / M) | 111 | 36 | -55.2 | -0.50 |
| MA 1m scalp | new check, either part | 114 | 36 | -55.0 | -0.48 |
| MA 1m | all crosses | 386 | 57 | -194.5 | -0.50 |
| MA 1m | 4.00 support / resistance block (live since 7 Dec) | 312 | 57 | -124.6 | -0.40 |
| MA 1m | trend check (big candle / drift) | 4 | 50 | -4.9 | -1.22 |
| MA 1m | pattern check (hammer / W / M) | 111 | 57 | -50.7 | -0.46 |
| MA 1m | new check, either part | 114 | 56 | -55.7 | -0.49 |
| MA 1m | new check, among crosses the 4.00 block lets through | 5 | 20 | -18.7 | -3.74 |

## For context: the real demo in the same period

- MA_M1: 91 closed trades, total $-38.8
- MA_S1: 39 closed trades, total $-19.1

The real demo used different rules on different days (the ladder, stops and filters were changed on 3-8 Dec), so it is not the same test as the replay above.

## Limits

- 10 days is a small sample; read the 95% range column. Many 'trades removed' are a handful of events.
- Daily loss stop, spread and price-drift checks, health checks and the broker's real stop fills are not simulated. The trend check inside the scalp exit is computed from the full candle history, not the last 100 candles.
- The new check was written on 8 Dec and not tuned on this data; its numbers (1.5 x ATR, 3 x ATR, zone 3.00, ...) are the live ones. Even so, a change picked after seeing a loss is easy to fit by luck.
- Stop-outs that gap through the stop are filled at the worse price here (the 7 Dec study filled them at the stop minus slippage), so the current-rule numbers are slightly lower than in that study.