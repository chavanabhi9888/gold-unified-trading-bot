# MA 1m bot: technical audit (4 December 2026, read-only)

No code, configuration or existing file was changed. Companion table: `trade_by_trade.csv` (59 closed MA 1m orders, 30 Nov to 4 Dec, last one opened 21:04 on 4 Dec).
One later order (opened 22:04, initial stop, -$6.10) closed while the audit was being written and is **not** in the table or totals.
The pasted request referred to a "supplied CSV"; none was attached, so this uses the bot's own ledger (`data/ma_demo_ledger.db`) joined with broker ticks.

Money is USD at 0.01 lot (1.00 price move = $1). Times are IST unless marked UTC.

Evidence labels: **CONFIRMED** = seen in the code and (where stated) in the records. **WEAKNESS** = real behaviour that costs or risks money but works as written. **HYPOTHESIS** = not proven.

## 0. Short answers

| Question | Answer |
|---|---|
| Why do trades close within 1 minute? | 8 of 59. 7 were closed on purpose by a post-fill check in the old v1.2 rules (target outside the allowed range). 1 was a normal small stop. None since v1.4. |
| Why the losses? | 26 trades never reached +3.00 (-$112). The entry takes every EMA 9/21 cross with no filter. History tests show no edge before costs and a loss after costs. |
| Is the $6 stop right? | Not provable either way. It is fixed and ignores volatility. v1.4 trades with ATR 3 or more lost; 6 trades is too few. |
| How does trailing work? | Nothing until +5.00, then stop to +1.00, then one of two stop rules per closed candle. |
| Why is profit given back? | The stop sits 3.00 or more behind, moves once a minute, and a level the price has already passed is ignored. |
| Are SL changes executed correctly? | 151 of 153 recorded as successful and verified. 2 failed with "no connection"; at least one had in fact reached the broker. Several related defects below. |

## 1. Architecture and execution flow

```
Task GOLD_UNIFIED_MA_Demo_Tick (every 1 minute, IgnoreNew, 2-minute limit)
 scripts/ma_demo_tick.py -> ma_demo/tick.py:run_tick
   approval_state (config hash + locked rule files)
   collect        M1 10,000 and M5 2,000 candles from the STANDARD terminal, symbol GOLD
   evaluate       EMA 9/21 cross on every unprocessed closed M1 candle
   _trade         on the ULTRA LOW demo terminal, symbol GOLD.i#
       enforce_kill -> sync_trades -> manage_time_limit -> manage_lock -> new orders
       gold_unified/demo/executor.py:process_signal -> safety.py:evaluate_gates -> order_send
   watch          while a trade is open: manage_lock every 3 s until second 55
```
Ledger: `data/ma_demo_ledger.db`. Config: `config/ma_demo_execution.toml`. All MT5 use is serialised by `work/mt5.lock`, shared with the other bots.

## 2. Entry logic (current version MA-M1-v1.4)

| Item | Rule | Where |
|---|---|---|
| BUY | EMA 9 crosses above EMA 21 on a closed M1 candle (Standard feed), ATR(14) > 0 | `tick.py:evaluate`, `rules.py:averages` |
| SELL | EMA 9 crosses below EMA 21, same | same |
| Higher timeframe confirmation | **None** | |
| Volume, support/resistance, session, news filter | **None** (`require_class = "ANY"`) | |
| Timing | Market order at the next tick after the candle closes. Delay: median 6 s, max 49 s. Signal expires after 60 s | `evaluate`, `evaluate_gates` |
| Duplicate prevention | Deterministic `signal_id` (strategy, version, candle, side); `orders.signal_id` unique; claimed before sending | `ledger.py:claim_order` |
| Opposite side | No new trade while an MA 1m trade of the other side is open | `tick.py:_trade` |
| Same side | Unlimited stacking (`allow_concurrent = true`) | |
| Re-entry / cooldown | **No cooldown**. The next cross is taken | |
| Daily limits | 40 trades per UTC day; stop new entries after -$60 closed result that day | `tick.py:blocked_by_limits` |
| Kill switch | File, or this bot's loss reaching 3% of its starting balance | `tick.py:enforce_kill` |

Order gates: stop on the right side; stop-distance change <= 30%; execution-feed candle available and within 1.50 of the signal feed; price drift <= 25% of the stop (1.50), in **either** direction; spread <= 1.50; margin. Per-trade, daily, weekly and open-position **risk caps are recorded but not enforced** (`enforce_risk_caps = false`).

Since v1.4 started: 15 decisions, 1 refused for drift and 1 for an unavailable feed candle.

## 3. Exit logic

| Exit | Rule | Checked |
|---|---|---|
| Initial stop | **Fixed 6.00 from the fill** (`stop_min_usd = 6`, `stop_max_atr = 0.01`, so S/R never changes it) | broker |
| Take profit | 10 x stop = 60.00 safety target (`min_reward_r = max_reward_r = 10`) | broker |
| Trend exit | After +5.00, in TREND mode: close if EMA9/21 is no longer on the trade side, or the close is on the wrong side of EMA21 | once per closed candle |
| Time exit | After 60 closed M1 candles counted from the entry candle | once per minute |
| Trailing stop | Section 4 | |
| Price already at +1.00 when arming | Market close | every check |
| Post-fill protection failure | Market close at once | at entry |
| Kill switch | Close all | once per minute |
| Opposite EMA cross | **Not an exit** for MA 1m (it is for MA 5m) | |

The initial stop is first set from the pre-trade quote, then corrected to 6.00 from the real fill (`executor.py:process_signal`).

## 4. Stop management (`tick.py:manage_lock`, `sr.py:m1_exit_step`)

1. `best` = highest closing-side price **seen by a check** (Bid for BUY, Ask for SELL). It is sampled, not taken from candle highs.
2. Below `entry + 5.00`: nothing moves. There is no separate break-even step.
3. At +5.00: stop to entry +1.00 (retried every check until it succeeds).
4. Then, only on candles that close after arming, the bot picks per candle:
   - **LINE** if 20-candle efficiency in the trade direction >= 0.35 and ATR(14) >= its 240-candle median. BUY stop = EMA9 - 3.00. SELL stop = EMA21 + 3.00.
   - **TREND** otherwise. Trend broken: close. Volume >= 20-candle average: stop 0.25 x ATR beyond EMA21. Lower volume: stop 3.00 behind `best`.
5. A new stop is used only if it is tighter than the current one **and** the price has not passed it.
6. The stop never moves back by the bot. A manual change that widens it is accepted and never restored.

Frequency: management runs at the start of each minute and then every 3 s until second 55. Measured gap while trades were held: median 12 s per minute, 90th percentile 16 s.
Broker limits on GOLD.i#: `trade_stops_level = 0`, `freeze_level = 0`, so minimum-distance rejection cannot currently occur.

## 5. Findings

### 5.1 CONFIRMED defects

| # | Defect | Where | Evidence | Effect |
|---|---|---|---|---|
| C1 | A failed "protection failure" close is never retried. `close_position` raises on a disconnected terminal and nothing tries again | `executor.py:process_signal`, `close_position`; `tick.py:_trade` | Ticket 2397888908, 13:03: log "closing immediately", then "terminal is not connected". The trade stayed open 28 minutes (it ended +4.53) | A trade the bot judged unsafe stays open |
| C2 | A modification whose reply is lost is recorded as FAILED, and later as "changed by hand" | `executor.py:modify_sltp`, `sync_trades` | Same ticket: retcode 10031, then the broker stop equalled the requested 3644.67 | Wrong audit trail; "by hand" on the dashboard is false here |
| C3 | A failed per-candle stop move is not retried until the next candle: the candle is marked as done before sending | `tick.py:manage_lock` (`led.set_state(bar_key, bar)` before `modify_sltp`) | Ticket 2398538454: move failed 20:09:26, next successful move 20:13:50 | Stop stays loose for a minute or more |
| C4 | Initial-stop losses are labelled `trailing_stop` when the broker stop differs from the recorded one by 0.01-0.02 | `executor.py:_exit_reason` (tolerance 1e-9) | 8 losses (-$25.72) show "trailing stop hit" with no trailing move | Reports overstate trailing losses |
| C5 | A manual stop change followed by a stop-out is also labelled "by the strategy's trailing rule" | same | Ticket 2397835258: widened 3645.14 -> 3641.55 by hand, loss -$10.01 instead of about -$6.3 | Wrong cause recorded |
| C6 | `closing_reason` is saved before the close order succeeds | `executor.py:close_position` | Code only, not seen | A later stop-out would be reported as the earlier failed reason |
| C7 | Open trades are not managed while approval is invalid (no trailing, no 60-candle limit; only broker SL/TP remain) | `tick.py:run_tick` (`if not approved: return`) | Code; not seen with a trade open | Editing a rule file with a trade open abandons its management |

### 5.2 CONFIRMED from code, never observed (fault paths)

| # | Path | Where | Effect |
|---|---|---|---|
| P1 | If `order_send` returns nothing but the order was executed, or the position is not found within 3 s, no trade row is written. `sync_trades` and `manage_lock` only handle ledger trades | `executor.py:process_signal` | Orphan position: broker SL/TP only |
| P2 | `modify_sltp` calls `guard`, which can raise before `add_trade` | same | Same orphan outcome |

### 5.3 WEAKNESSES

| # | Weakness | Evidence |
|---|---|---|
| W1 | Every cross is traded, with no trend, range or volatility filter | 26 of 52 trades never reached +3.00 |
| W2 | Fixed 6.00 stop and 5.00 arm ignore volatility. ATR ranged from about 1.4 to 5 | v1.4, ATR >= 3: 6 trades, 2 wins, -$15.08. ATR < 3: 7 trades, 6 wins, +$22.73 (very small sample) |
| W3 | Nothing protects a trade below +5.00 | 3 trades reached 3.4-3.9 and ended at the full stop (-$16.20) |
| W4 | A new stop the price has already passed is ignored: no move and no exit | `manage_lock`: `side * (price - candidate) > min_gap`. Contributes to giveback |
| W5 | Sampled `best` and 3 s polling miss short touches of +5.00 | 17:41 trade touched +5.00 for 0.1 s; 21:04 trade for under 2 s several times before one was caught |
| W6 | The whole PC stopping leaves trades unmanaged | All bots logged nothing from 15:19 to 16:01 on 4 Dec. The 15:05 trade armed 11 minutes after first reaching +5.00. Sleep/power change is the likely cause (HYPOTHESIS) |
| W7 | SELL stops taken from bid-candle averages ignore the spread (about 0.26), so they are effectively tighter than written | `sr.py:m1_exit_step` |
| W8 | LINE mode is asymmetric: BUY uses EMA9, SELL uses EMA21 | `M1_LINE_SPAN`. Owner's design |
| W9 | No limit on stacking same-side trades; risk caps not enforced | config |
| W10 | A manual widening of the stop is accepted | C5 |
| W11 | Two price feeds (signal on Standard, orders on Ultra Low) | offset median 0.15, max 0.16 on filled trades |

Not found: a stop moved backward by the bot; duplicate orders; broker rejection of an entry (60 of 60 MA 1m orders filled).

## 6. Historical trades

**Read with care:** four rule versions are mixed (v1.1: 1, v1.2: 44, v1.3: 1, v1.4: 13). Results from v1.2 say little about the current bot. All sample sizes are too small for conclusions.

| Group | Orders | Wins | Net |
|---|---|---|---|
| All | 59 | 23 | -$20.01 |
| Without the 7 safety closes | 52 | 23 | -$18.23 |
| v1.2 (including safety closes) | 44 | 14 | -$24.15 |
| v1.4 | 13 | 8 | +$7.65 |
| BUY | 33 | 12 | -$27.25 |
| SELL | 26 | 11 | +$7.24 |
| 4 December only | 29 | 12 | -$27.45 |

### By outcome

| Category | Orders | Net |
|---|---|---|
| Loss that never reached +3.00 | 26 | -$112.27 |
| Reached +3.00 or more, ended in loss | 3 | -$16.20 |
| Win that gave back 3.00 or more | 9 | +$41.26 (given back $43.46) |
| Other wins | 14 | +$68.98 |
| Safety close at entry | 7 | -$1.78 |

### True exit type (corrected for C4 and C5)

| Exit | Orders | Net |
|---|---|---|
| Initial stop | 28 | -$118.46 |
| Stop moved by hand | 1 | -$10.01 |
| Trailing stop | 13 | +$47.07 |
| Take profit (older versions) | 8 | +$52.63 |
| Time limit | 1 | +$6.63 |
| Trend exit | 1 | +$3.91 |
| Safety close | 7 | -$1.78 |

### Largest givebacks

| Opened (4 Dec) | Version | Best | Got | Given back |
|---|---|---|---|---|
| 20:00 | v1.4 | 18.38 | 8.35 | 10.03 |
| 18:31 | v1.4 | 11.44 | 3.91 | 7.53 |
| 21:04 | v1.4 | 5.69 | 0.99 | 4.70 |
| 14:18 | v1.4 | 6.82 | 2.20 | 4.62 |

Giveback is measured against the best tick, which no exit rule can reliably capture.

### Trades closed within 1 minute
8 orders, all v1.2: 7 post-fill safety closes (held 0-1 s) and 1 stop at 49 s whose first stop was only 2.6 away. A further group of 14 orders closed between 1 and 3 minutes (1 win, -$37.76).

### Trend at entry (without safety closes)
15m = EMA9/21 on closed M15. 1h = last H1 close against H1 EMA50.

| 15m / 1h | Orders | Wins | Net | BUY net | SELL net |
|---|---|---|---|---|---|
| with / with | 20 | 12 | +$7.97 | -$11.57 | +$19.54 |
| with / against | 7 | 1 | -$16.34 | - | -$16.34 |
| against / with | 9 | 2 | -$9.40 | -$9.40 | - |
| against / against | 16 | 8 | -$0.46 | -$4.93 | +$4.47 |

BUY trades lost even with both trends. "Both against" nearly broke even. This is not a stable pattern.

### History tests already in the project (2015-2022, candle replay)
| Test | Result per trade | File |
|---|---|---|
| Cross with a v1.4-like exit, today-like cost | -$0.20 (about +$0.07 without cost) | `reports/ma_dynamic_exit/REPORT.md` |
| 15m trend filter | -$0.12 | `reports/ma_entry_filters/REPORT.md` |
| 1h trend filter | -$0.16 | same |
| S/R room, S/R behind, volume filters | -$0.19 to -$0.33 | same |
| Early-loss exits, other trailing stops, moving targets | all negative | `reports/ma_dynamic_exit/REPORT.md` |

These use ATR-scaled distances and once-per-candle management. They are **not** an exact replay of the live code (fixed $6, 3 s polling, outages).

**Can losers be filtered without losing winners?** Not with anything tested. With every filter, about 52% of crosses never reached +$5 equivalent and about 26% reached +$10, the same as with no filter.

## 7. Risk and execution

| Item | Measured |
|---|---|
| Size | Fixed 0.01 lot |
| Planned risk per trade (v1.4) | about $6.25 (stop 6.00 + spread allowance), about 0.06% of equity |
| Stacked risk | Not capped; 6 orders were opened while another was open |
| Spread at entry | median 0.26, range 0.20-0.41. Total over 52 trades about $13.5, about three quarters of the net loss |
| Entry slippage | median 0.00, mean 0.01, range -0.98 to +1.12 |
| Stop exit: fill worse than stop | initial: median 0.07, mean 0.12, max 0.82. trailing label: median 0.05, max 0.42 |
| Commission, swap, fee | $0.00 recorded |
| Stop changes | 153 recorded, 2 failed (retcode 10031) |
| Terminal faults | 85 "collect" errors in the event log (includes IPC timeouts and a code error on 1 Dec) |

**Race conditions and delays:** the position and price are read, then the change is sent; a stop can be hit in between (the send then fails and is logged). The watch loop stops at second 55 so the next tick is not skipped. Other bots share the MT5 lock; a busy lock skips that check silently.

## 8. Recommendations, ranked

Nothing here is implemented. Any change to the MA files needs updated lock hashes and a new owner approval, with no MA trade open.

### A. Reliability fixes (do not change the strategy)

| Rank | Change | Fixes | Expected effect | Implementation risk |
|---|---|---|---|---|
| 1 | Retry an unfinished safety close every tick until the position is gone | C1 | High: removes unmanaged unsafe trades | Low-medium |
| 2 | Adopt or close any position with the bot's magic that is missing from the ledger, and alert | P1, P2 | High in a fault | Medium |
| 3 | Mark the candle done only after the stop change succeeds; re-read the broker after a "failed" reply | C2, C3 | Medium | Low |
| 4 | Keep managing open trades when approval is invalid (no new entries), or refuse to go idle silently and alert | C7 | Medium. This changes the approval rule: owner decision | Medium |
| 5 | Keep the PC awake during market hours; alert on missed ticks | W6 | Medium | Low (no code) |
| 6 | Label exits correctly (price tolerance; distinguish hand moves) | C4, C5, C6 | Better data, no money effect | Low |

### B. Strategy ideas (UNPROVEN: test before any use; expected profit effect unknown)

| Idea | Evidence for testing | Risk |
|---|---|---|
| Record only: ATR at entry against outcome | W2 | None (already in the CSV) |
| Volatility-scaled stop and arm | W2 | Changes the whole exit; history tests with ATR scaling were still negative |
| 15m/1h trend as a filter | Loses less per trade on history, still loses | Halves the trade count |
| Act when a new stop is already passed | W4 | May cut winners |

Do not use real money on this strategy: no test has shown an edge after costs.
Under the project's own research rule, history tests use 2015-2022 only.

## 9. Logs and data needed to validate

1. One log line per check: time, bid, ask, best, mode, candidate stop, and why it was or was not applied.
2. Request time, reply time, retcode and broker comment for every order and modification.
3. Candidates that were skipped because the price had passed them (W4).
4. Heartbeat history (not only the last one) with the reason for each idle or missed minute.
5. Both feeds' quotes at signal and fill time.
6. Windows power events and the Task Scheduler operational log (currently disabled), to confirm the cause of W6.
7. A replay that runs the real `manage_lock` on recorded ticks.
8. 100 or more trades on one unchanged version before judging it.

## Limits of this audit
- Best, worst and pullback values come from broker ticks and can differ slightly from what the 3 s loop saw.
- Rules of v1.1-v1.3 are inferred from ledger texts; only the current code was inspected.
- Fault paths P1, P2 and C6 were read in the code, not reproduced. No tests were run for this audit and no fault was injected.
