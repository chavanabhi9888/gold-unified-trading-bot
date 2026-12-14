# GB4: Gold breakout, BUY, 1:4 (strategy sheet, 27 Nov 2026)

**Status: research candidate. Recorded since 27 Nov 2026, 17:42 UTC (`FORWARD_RULES_GB4.md`). Rule C: demo orders approved by the owner on 27 Nov 2026 (first approved run 18:21 UTC, no signal). The other versions are recorded only.** Rules frozen in `PLAN_strategy.md`. The owner's +1R stop rule was tested (`REPORT_owner_rule.md`: not shown better) and is recorded separately. Rule C (move after an H1 close above +1R) is recorded since 27 Nov 2026, 17:52 UTC.

## Rules (GOLD, H1, BUY only)
Check when an H1 candle closes. All must be true:
1. It closes above the highest high of the 24 candles before it, and the previous candle had not already done that.
2. It is green and its body (close - open) is at least 1.0 x ATR(14) of the previous candle (Wilder ATR; MT5's built-in ATR differs).
3. Its tick volume is above the average of the 10 candles before it.

- **Entry:** open of the next H1 candle.
- **Stop:** 1.5 x ATR below entry. It is never moved.
- **Target:** 4 x the stop distance.
- **Time limit:** 48 H1 candles, then close.
- **One GB4 trade at a time.**
- **Not used:** SELL, breakeven, trailing stop, daily trend filter, stronger-breakout filter.

## Gold history, 2014 to 20 Nov 2026 (the data the rules were chosen on, so it flatters them)
| | |
|---|---|
| Trades | 934 (about 6 a month) |
| Profitable | 27.2% |
| Total / average | +189R / +0.203R |
| Higher spread $0.55 / extra slippage | +144R / +143R |
| Largest fall (closed trades) | 35R |
| Longest losing streak | 17 |
| Losing years | 2 of 13 (2014, 2022) |
| Profitable months | 61% |
| Longest time without a new high | 1,235 days (Aug 2021 to Jan 2025) |

## Eight other markets (not used to choose the rules)
Verdict: **SIGNAL BEATS RANDOM BUT DOES NOT PAY AFTER COSTS OUTSIDE GOLD** (`REPORT_markets.md`).
All together -0.039R per trade (random entries -0.089R). Profit in US500, US100 and USDJPY; loss in silver, oil, bitcoin, EURUSD and GBPUSD.

## Order of steps
1. Record only (no orders), rules unchanged. Review as in `FORWARD_RULES.md` (progress at 30 and 60, review at 100, stop at a 35R fall).
2. Only if the record supports it, the owner may decide on a small demo trial at the smallest size (0.01 lot). Not automatic.
3. Live money is not part of this plan.

## Demo system for rule C (added 27 Nov 2026, on the owner's request)
Package `gb4_demo`, settings `config/gb4_demo_execution.toml`, approval `config/GB4_DEMO_APPROVAL.txt` (written by the owner only), ledger `data/gb4_demo_ledger.db`, magic 27110301, task `GOLD_UNIFIED_GB4_Demo_Tick` (every minute), dashboard tab "GB4-C".
- The approval holds the settings file's SHA-256; that file holds the SHA-256 of the rule files. Any change stops the bot (an open trade keeps its broker stop and target, but rule C and the 48-candle limit pause).
- Stop this bot only: create `config/KILL_GB4_DEMO` (closes its trade, blocks new ones). `scripts/demo_kill.py` is for the other gold demo, not this one.
- Automatic stops: own loss 10% of the starting balance; closed trades falling 22R from their highest total blocks new entries.
- The account is shared: GB4 results also move the equity used by the gold demo's own 10% drawdown switch.
- Differences from the record: if the broker's minimum distance prevents the stop move, it retries each minute; between checks a dip and recovery can be treated differently. The Telegram digest does not list GB4 (entry and exit messages are sent).
