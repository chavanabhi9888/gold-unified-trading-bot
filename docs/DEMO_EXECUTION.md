# DEMO EXECUTION MODE (separate from the shadow forward test)

**Demo account only. Live trading is technically blocked: it is not a supported mode anywhere in this code.** Demo Execution is switched ON (tasks enabled), but it **cannot place any order until you approve the exact configuration in writing**.
The shadow forward test keeps running unchanged. Demo execution has its own ledger, pipeline, reports and dashboard. Frozen strategy files and research results are untouched.

## Which terminals must be open?
**Both, each logged in to its own account and with Algo Trading ON.**
| terminal | account | used for |
|---|---|---|
| **XM Global MT5** (`C:\Program Files\XM Global MT5`) | demo 100000001, server `XMGlobal-MT5 2` | **placing and managing the demo orders** (the only account that is ever traded) |
| **XMTrading MT5** (`C:\Program Files\XMTrading MT5`) | demo 100000002, server `XMGlobal-MT5 9` | the **Standard feed** that the frozen P6, P9b, S4 and S4N strategies were built on (their candles are read from it, read-only), and the home of the forward_h4b, forward_h4pb and forward_h4b_news bots |
If only the XM Global terminal is open, orders still work, but the shadow strategies get no fresh data; the shadow health check would also show errors. If only the XMTrading terminal is open, no demo order can be placed at all. The pipeline reads each terminal one at a time (a lock prevents both being used at once), so having both open is fine.

## Configuration DEMO-CFG-v5 (current): adds forward_h4pb, mirrors the bots' own exits, relaxes the news filter
- **forward_h4pb added** (magic 27110107, Tier C, "pipeline test" hypothesis: H4 EMA20/50 pullback with the D1 trend, RR 3, 30-bar time stop, no trailing stop). Like forward_h4b, the frozen bot runs in its own project on the Standard account; shadow mirror (`mirror_h4b.sync_h4pb`, in the `Fast` task) and demo follower copy its orders read-only at the fixed 0.01 lot. The bot's lot size is never copied.
- **The bots' own exits are mirrored:** when forward_h4b or forward_h4pb closes a trade by its own rule (time stop, max hold, flat before rollover), the copy is closed the same way and recorded as `time_stop` with the reason. SL/TP exits are left to the copy's own broker-side SL/TP. Backstops: forward_h4b max hold 8 h, forward_h4pb 120 h (30 H4 bars).
- **News filter relaxed (demo only):** `[news] require_class = "NOT_BLACKOUT"`: VALID, NEWS_PARTIAL and NEWS_UNVERIFIED signals trade; a scheduled-news blackout (BLOCKED_NEWS) is still rejected. `"VALID"` = strict, `"ANY"` = everything. The class is stored on every decision.
- forward_h4pb's two currently open positions on the Standard account belong to the bot and are not touched.

## Configuration DEMO-CFG-v4: ALL strategies on, fixed 0.01 lot, risk caps OFF (demo only)
- **Gold only (XAUUSD), configuration DEMO-CFG-v7:** P6, P9b, S4, S4N and the native forward_h4b / forward_h4pb ports trade on demo at exactly 0.01 lot, each with its own magic number and its **frozen SL, TP and trailing logic unchanged**. Nothing is rescaled for the lot size. Tiers are unchanged.
- **`enforce_risk_caps = false`:** per-trade, daily, weekly, group, total-open-risk and position-count caps are still computed and stored on every decision ("NOT ENFORCED in demo ... would have REJECTED") but never reject a trade. Larger losses are accepted by the owner for demo testing. These limits are not applied to any live setting.
- **Always kept:** demo-only account block, mandatory SL and TP read back after the fill, duplicate-order protection, broker pre-check, feed/stale/drift/spread checks, margin check, the manual kill switch and the automatic -10% drawdown kill.
- **Recorded per trade:** exact dollar risk and dollar reward, SL, TP, spread, commission, slippage, swap, realised P&L, drawdown.
- (Sections below describe v3; the limit values stay in the file as the figures reported as 'would have rejected'.)

## Configuration DEMO-CFG-v3: fixed 0.01 lot
- **Fixed lot:** every demo order is exactly **0.01 lot**. The lot is never derived from balance, equity, virtual equity or P&L and is never increased (the configuration refuses to load otherwise). **$10,000 is a reporting reference only** (percentages in reports and Telegram); it never sizes, allows or blocks a trade.
- **Exact risk of every trade**, recorded on the trade: stop distance x USD per price unit x 0.01 (from the live contract size, tick size, tick value and the quote-to-USD conversion rate) + one spread of adverse exit slippage + commission (if configured). Stored as risk components, % of real equity and % of the $10,000 reference.
- **Rejection, not forcing:** a trade is rejected when its all-in risk exceeds the per-trade limit (0.5% of REAL equity), or would breach the group cap (1.5%), the total cap (3.0%), the daily (1.5%) or weekly (3.0%) loss limit or the 10-position limit. If a structural stop makes 0.01 lot too risky, the trade is skipped with the reason recorded.
- **Strategies:** **forward_h4b = demo (followed from the frozen bot's ledger; awaiting the owner's confirmation).** **P6 and P9b = shadow-only (demo disabled). S4 and S4N = OFF** (their H4 gold stop of about $116 cannot fit the per-trade limit at 0.01 lot). Nothing is promoted to Tier B.
- **No blocking between strategies**; only the frozen one-trade-at-a-time rule per strategy and symbol applies (forward_h4b is allowed concurrent trades).
- **Protective TP:** S4 and S4N have no profit target in their frozen rule, so a safety-net TP at 10 times the stop is added. It is not a strategy exit: if hit it is recorded as `exit_type = protective_tp`, shown separately and flagged in Telegram. Other exits have their own types (initial stop, trailing stop, strategy target, time stop, manual, kill switch, protection failure, stop-out).
- **Original trailing logic preserved:** S4 and S4N trail by the peak minus 1.2 R, only tightened.
- **Feed check (Standard versus Ultra Low) before every order:** same-bar close compared on both feeds; a missing bar, an offset above 10% of the stop, a stale signal, price drift above 25% of the stop, or a live stop distance more than 20% different from the signal's own all reject the signal. The offset is stored on every trade.
- **Risk table:** `python scripts\demo_risk_table.py` prints and saves (`reports\demo\RISK_TABLE.md`) the actual dollar risk of a 0.01-lot trade for every enabled instrument from the live contract specification and the strategy's stop-distance distribution.

## Unavoidable differences between backtest and demo execution
1. The protective TP exists in demo only (matters only if price travels 10 stop-distances; the exit is then recorded as protective).
2. Trailing stops are applied by stop modifications and only ever tighten.
3. Real fills: slippage, spread, commission and swap on the Ultra Low feed instead of the backtests' cost models; strategy levels come from the Standard feed (verified bar by bar).
4. Latency: orders go out minutes after the bar closes, not at the close.
5. Fixed 0.01 lot: the backtests size by risk percentage, so demo dollar results are not comparable with backtest dollar results; compare in R of the exact per-trade risk.
6. forward_h4b is copied from the bot's own order, so the entry differs by the copy delay and the feed.
The shadow-versus-demo comparison shows the net effect of these differences on every trade.

## Separation
| | shadow forward test | demo execution |
|---|---|---|
| ledger | `data\ledger.db` | `data\demo_ledger.db` |
| orders | never | only after approval, only on the approved demo account |
| reports | `reports\status\STATUS_latest.md` | `reports\demo\DEMO_DAILY_latest.md`, `..._WEEKLY_...`, `..._MONTHLY_...` |
| dashboard | `reports\dashboard.html` | `reports\demo_dashboard.html` |

## How a demo trade happens (every step recorded)
1. A frozen strategy fires (same deterministic signal id as the shadow ledger).
2. **Approval and account guard:** the configuration hash must match your written approval; the terminal must be on the approved DEMO account (broker flag DEMO, approved number, approved server, connected, algo trading on). Checked at startup and before every order.
3. **Gates** (all stored with the decision): kill switch, strategy enabled, market on the approved list, signal fresh, news class VALID, one-at-a-time rule (unless concurrent), live quote, stop validity, **stop-distance consistency, feed price check, price drift, spread**, take profit, **fixed 0.01 lot with its exact all-in risk inside the per-trade limit**, daily and weekly loss limits, maximum open positions, group and total open-risk caps, margin.
4. The order is claimed in the ledger before it is sent (duplicate-proof), pre-checked by the broker, sent with SL and TP.
5. The position is read back and its SL and TP are verified (one repair attempt, otherwise it is closed at once).
6. Recorded: signal, every check, decision, request, fill, slippage, spread, feed offset, sizing, full entry reason.
7. While open: stops move only by the frozen trailing rule, every move logged with its reason.
8. On exit: real exit price, commission, swap, profit, net P&L, net R, exit type and exit reason.

## Kill switch and limits
Create `config\KILL_DEMO` (or `python scripts\demo_kill.py --now`) to close every demo position of the bot and block new orders; it also trips automatically at 10% real-equity drawdown from the starting balance. `python scripts\demo_kill.py --clear` re-arms it. The daily and weekly loss limits stop NEW entries only; open trades keep their stops.

## Sleeping (low RAM and CPU)
`GOLD_UNIFIED_Demo_Tick` wakes every 5 minutes and **sleeps in under a second using only the standard library** unless demo execution is approved AND (a demo position is open, a strategy bar has just closed, or the frozen forward_h4b ledger has a new order). Weekends are skipped. Nothing stays in memory between ticks. The one heavy item is P6/P9b analysis (about 2.5 minutes of CPU after each M15 close); drop one of them from the list if the PC struggles.

## Telegram
Token and two chat ids come from `.env`. Each entry is two messages: a photo (strategy timeframe, with entry, SL and TP drawn on the chart) with a short headline, then a structured message with sections WHY THIS TRADE AND WHY NOW, TRADE DETAILS (aligned table: entry, stop, target, reward:risk, lots, exact risk and its breakdown, % of real equity and of the reference, conversion rate, spread, slippage, feed offset), TIMING, CHECKS and ACCOUNT. Experimental trades carry a warning line; protective targets are labelled. Each close sends a result message with the exit reason, costs, net P&L, net R and exit type. Sample: `python scripts\demo_telegram_test.py first exit` (labelled TEST, first chat only).

## Approval (required before the first order)
1. `python scripts\demo_show_config.py` prints the full configuration, the live account verification, every symbol, the differences above and the configuration SHA-256.
2. Create `config\DEMO_APPROVAL.txt` yourself with exactly four lines: `I APPROVE DEMO ORDER TRADING`, `CONFIG SHA256: <hash>`, `ACCOUNT: 100000001`, `NO LIVE TRADING`. This code never creates it.
3. Any edit to the configuration invalidates the approval.

## How to look at things
- **Shadow trades:** `reports\dashboard.html` (refresh: `python scripts\make_dashboard.py`): strategies, net R and expectancy, closed shadow trades, open shadow positions, blocked signals, health. Detail: `reports\status\STATUS_latest.md`.
- **Demo execution:** `python scripts\demo_reports.py`, then `reports\demo_dashboard.html` (starting balance, balance, equity, daily/weekly/monthly P&L, trades, wins, losses, win rate, net expectancy, profit factor, maximum drawdown, strategy and instrument results, exit types, shadow-versus-demo, open positions kept separate, trade history with entry and exit reasons, decisions, modifications, notes). Period reports are in `reports\demo\`.
- **Add an observation:** `python scripts\demo_note.py "what you saw" --scope trade --ref TICKET`.
- **In MT5:** magic numbers P6 27110102, P9b 27110103, S4 27110104, S4N 27110105, forward_h4b 27110106; the signal id is in the order comment.
- Only CLOSED trades count as wins or losses; open trades are listed separately.
