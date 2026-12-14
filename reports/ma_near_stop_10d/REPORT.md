# MA 1m: trades that came close to the initial stop, did not hit it, and later made money

Observational, read-only. Plan (written before the result): `research/ma_near_stop_10d/PLAN.md`. Code: `research/ma_near_stop_10d/run.py`. Nothing in the bot, configuration, approval files, hashes or live folder was touched; no approval code; no stop setting is tested or recommended.

## 1. Data and verification

- 72 closed MA 1m trades (30 Nov to 7 Dec 2026): 38 BUY, 34 SELL. The trade opened on 7 Dec 04:04 UTC (ticket 2400121302, open when the study was ordered) is excluded. Real ticks: 2,162,096 bid/ask ticks (broker clock = UTC + 2).
- Initial stop distances in the ledger: {0.96: 1, 1.56: 1, 1.71: 1, 1.84: 1, 1.89: 1, 1.99: 1, 2.03: 1, 2.07: 1, 2.11: 1, 2.12: 1, 2.16: 1, 2.19: 1, 2.53: 1, 2.59: 1, 2.7: 1, 2.76: 1, 2.98: 1, 3.14: 1, 3.24: 1, 4.0: 13, 4.05: 1, 4.19: 1, 4.33: 1, 4.35: 1, 4.39: 1, 4.85: 1, 4.94: 1, 5.25: 1, 6.0: 27, 7.94: 1, 9.02: 1, 9.63: 1, 11.19: 1, 12.5: 1} (the first days used smaller stops; each trade is measured against its own stop).
- Executable trigger: BUY = bid at or below the stop, SELL = ask at or above the stop. The ledger says 'initial stop' for 26 trades, but the terminal's tick history reaches the stop level on only 4 of them: on the other 22 the closest tick stayed a median of 0.18 short of the stop (largest 1.84). The broker's server decides the stop with its own tick stream, and the terminal's copy misses some extreme ticks. **So the ledger is used as the truth for 'the SL was hit' (group A), and the tick distance is accurate only to about this error: the $0.10 and $0.25 bands are blurred.**
- 3 more trades are labelled 'trailing stop hit' with the stop at the initial level and their ticks went through the initial SL; counted as hit: tickets 2395885625, 2397835258, 2398186325.
- 7 more trades are also labelled 'trailing stop hit' although the stop had only been nudged 0.01-0.02 from the initial level (final loss equal to the initial stop): they are initial-stop losses and counted as hit (tickets 2394223786, 2394494830, 2394618124, 2395770349, 2397394443, 2398634439, 2398925992). Without this correction they would look like trades that nearly hit the SL and lost.

## 2. The four groups (separate)

| group | trades | closed in profit | closed at a loss |
|---|---|---|---|
| A hit SL | 36 | 0 | 36 |
| B near-stop | 6 | 5 | 1 |
| C never close | 30 | 24 | 6 |

A = the initial SL was actually hit (ledger stop-out, or the executable price went through it and the trade closed there). B = never triggered, but came within 1.50 of it. C = never closer than 1.50.

## 3. Table A: near-stop reversal summary

Cumulative (a trade is in every threshold it passes) and unique bands (each trade once). Only trades that did NOT hit the SL.

| distance from SL | trades (cumulative) | eventually profitable | eventually losing | unique band | trades in band | profitable | losing |
|---|---|---|---|---|---|---|---|
| within $0.10 | 0 | 0 | 0 | <= 0.10 | 0 | 0 | 0 |
| within $0.25 | 1 | 1 | 0 | 0.10 to 0.25 | 1 | 1 | 0 |
| within $0.50 | 1 | 1 | 0 | 0.25 to 0.50 | 0 | 0 | 0 |
| within $1.00 | 2 | 2 | 0 | 0.50 to 1.00 | 1 | 1 | 0 |
| within $1.50 | 6 | 5 | 1 | 1.00 to 1.50 | 4 | 3 | 1 |
| **unique total (<= 1.50)** | **6** | **5** | **1** | | | | |

## 4. Table B: reversal timing (minutes from the closest approach: median / average / min / max)

A reversal is counted when the executable price is 0.50 above the low (confirmed bounce). n = trades that reached it.

| distance from SL | recovery begins (+0.50) | to break-even | to +$1 | to +$3 | to +$5 |
|---|---|---|---|---|---|
| within $0.10 (n=0) | n/a (none) | n/a (none) | n/a (none) | n/a (none) | n/a (none) |
| within $0.25 (n=1) | 0.0 / 0.0 / 0.0 / 0.0 (n=1) | 1.7 / 1.7 / 1.7 / 1.7 (n=1) | 2.3 / 2.3 / 2.3 / 2.3 (n=1) | 4.2 / 4.2 / 4.2 / 4.2 (n=1) | 5.7 / 5.7 / 5.7 / 5.7 (n=1) |
| within $0.50 (n=1) | 0.0 / 0.0 / 0.0 / 0.0 (n=1) | 1.7 / 1.7 / 1.7 / 1.7 (n=1) | 2.3 / 2.3 / 2.3 / 2.3 (n=1) | 4.2 / 4.2 / 4.2 / 4.2 (n=1) | 5.7 / 5.7 / 5.7 / 5.7 (n=1) |
| within $1.00 (n=2) | 0.0 / 0.0 / 0.0 / 0.0 (n=2) | 2.7 / 2.7 / 1.7 / 3.6 (n=2) | 3.0 / 3.0 / 2.3 / 3.8 (n=2) | 4.2 / 4.2 / 4.2 / 4.2 (n=2) | 5.7 / 5.7 / 5.7 / 5.7 (n=1) |
| within $1.50 (n=6) | 0.0 / 0.1 / 0.0 / 0.1 (n=5) | 1.7 / 2.1 / 0.7 / 3.6 (n=5) | 2.3 / 2.6 / 0.9 / 4.2 (n=5) | 4.2 / 4.7 / 1.2 / 9.2 (n=5) | 4.7 / 4.7 / 3.5 / 5.7 (n=3) |

Only the profitable near-stop trades:

| distance from SL | recovery begins | to break-even | to +$1 | to +$3 | to +$5 |
|---|---|---|---|---|---|
| within $0.10 (n=0) | n/a (none) | n/a (none) | n/a (none) | n/a (none) | n/a (none) |
| within $0.25 (n=1) | 0.0 / 0.0 / 0.0 / 0.0 (n=1) | 1.7 / 1.7 / 1.7 / 1.7 (n=1) | 2.3 / 2.3 / 2.3 / 2.3 (n=1) | 4.2 / 4.2 / 4.2 / 4.2 (n=1) | 5.7 / 5.7 / 5.7 / 5.7 (n=1) |
| within $0.50 (n=1) | 0.0 / 0.0 / 0.0 / 0.0 (n=1) | 1.7 / 1.7 / 1.7 / 1.7 (n=1) | 2.3 / 2.3 / 2.3 / 2.3 (n=1) | 4.2 / 4.2 / 4.2 / 4.2 (n=1) | 5.7 / 5.7 / 5.7 / 5.7 (n=1) |
| within $1.00 (n=2) | 0.0 / 0.0 / 0.0 / 0.0 (n=2) | 2.7 / 2.7 / 1.7 / 3.6 (n=2) | 3.0 / 3.0 / 2.3 / 3.8 (n=2) | 4.2 / 4.2 / 4.2 / 4.2 (n=2) | 5.7 / 5.7 / 5.7 / 5.7 (n=1) |
| within $1.50 (n=5) | 0.0 / 0.1 / 0.0 / 0.1 (n=5) | 1.7 / 2.1 / 0.7 / 3.6 (n=5) | 2.3 / 2.6 / 0.9 / 4.2 (n=5) | 4.2 / 4.7 / 1.2 / 9.2 (n=5) | 4.7 / 4.7 / 3.5 / 5.7 (n=3) |

Time from the ENTRY to the closest approach (near-stop trades, minutes median / average / min / max): 14.9 / 15.9 / 0.0 / 46.9 (n=6). Total trade duration: 29.9 / 29.4 / 0.0 / 56.2 (n=6).

## 5. How far did they recover, and how did they end

| distance from SL | recovered to entry | reached +$1 | +$2 | +$3 | +$5 | closed profit |
|---|---|---|---|---|---|---|
| within $0.10 (n=0) | 0 | 0 | 0 | 0 | 0 | 0 |
| within $0.25 (n=1) | 1 | 1 | 1 | 1 | 1 | 1 |
| within $0.50 (n=1) | 1 | 1 | 1 | 1 | 1 | 1 |
| within $1.00 (n=2) | 2 | 2 | 2 | 2 | 1 | 2 |
| within $1.50 (n=6) | 5 | 5 | 5 | 5 | 3 | 5 |

Counts include trades that had already been in profit before the closest approach; 3 of the 6 near-stop trades had been at +$1 or better BEFORE they came close to the stop.

## 6. Table C: trade by trade (group B, near-stop, sorted by distance; times in minutes; IST)

| trade | side | entry time | entry | initial SL | closest price | distance from SL | mins to closest | reversal after (mins) | to break-even (mins) | max recovery | final P&L |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2396012845 | BUY | 03 Dec 09:02 | 3669.43 | 3666.73 | 3666.94 | 0.21 | 16.0 | 0.0 | 1.7 | +5.53 | +2.87 |
| 2398930176 | BUY | 05 Dec 01:15 | 3783.92 | 3777.92 | 3778.59 | 0.67 | 46.9 | 0.0 | 3.6 | +4.53 | +0.92 |
| 2397276386 | BUY | 03 Dec 22:42 | 3745.11 | 3739.86 | 3740.97 | 1.11 | 18.3 | 0.0 | 1.4 | +4.61 | +1.67 |
| 2394592491 | SELL | 02 Dec 07:19 | 3585.78 | 3588.76 | 3587.54 | 1.22 | 0.5 | 0.1 | 0.7 | +5.93 | +5.97 |
| 2394335850 | BUY | 01 Dec 23:57 | 3601.60 | 3600.04 | 3601.36 | 1.32 | 0.0 | never | never | -0.24 | -0.20 |
| 2398858813 | BUY | 05 Dec 00:01 | 3761.58 | 3755.58 | 3756.96 | 1.38 | 13.8 | 0.1 | 3.1 | +27.64 | +24.37 |

The full table for all 72 trades, including groups A and C, is in `reports/ma_near_stop_10d/trades.csv`.

## 7. Chart versus executable stop trigger

- SELL stops trigger on the ASK, which is about 0.26 above the bid line of a normal chart. On a bid-only chart, 0 trades would sit in a different near-stop class (within 1.50) than they do on executable prices.
- Average distance difference chart vs executable for SELL trades: +0.27; for BUY trades: -0.07.

## 8. Final conclusion (answers)

1. **Out of 72 trades, 5 came within $1.50 of the initial SL without hitting it and closed in profit** (6 came that close and survived; 1 of them closed at a loss). Within $0.50: 1 of 1; within $0.25: 1 of 1; within $0.10: 0 of 0.
2. That is **6.9%** of all 72 trades. For reference: 36 trades (50%) hit the SL, 30 (42%) never came closer than $1.50.
3. **83%** of the near-stop trades (5 of 6) eventually closed in profit.
4. The profitable ones came within a median of $1.11 of the SL (closest $0.21, widest $1.38); the losing near-stop ones within a median of $1.32.
5. From the closest approach the confirmed bounce (+0.50) took a median of 0.0 min, break-even a median of 1.7 min (average 2.1, min 0.7, max 3.6), among the profitable near-stop trades.
6. **5 of the 6 near-stop trades later reached +$3, and 3 reached +$5** (the level where the bot's profit lock starts).
7. Evidence to investigate a stop-management improvement: **only a first look.** 6 near-stop trades in one week, one market mood (high volatility), no tick history before this week; the closest approach is only known afterwards, so these numbers describe what happened, not something a rule could have used live. The count, the 83% survival rate and the timing say whether the question deserves a larger study; they do not justify a stop change, and none is proposed here. A proper study would need tick data from years (not only this week) so that thousands of trades, both near-stop survivors and the trades that really hit the stop, can be compared the same way.

## 9. Limits

- 72 trades, one week, one volatility mood; no significance claim.
- Ticks are the broker's quote ticks (no order book, no real stop-order queue). The bot's stop is a server-side stop at the broker; ticks show when the executable price crossed it.
- The closest approach is a hindsight measure. The reversal is defined by a 0.50 bounce so that it could be recognised in real time, but 0.50 is a convention; a different bounce size moves the 'reversal begins' times.
- Trades are measured against their own initial stop (the first days used smaller stops than 6.00).
- The ledger close time is when the bot recorded the close; for stop-outs the real fill time is the first trigger tick.
