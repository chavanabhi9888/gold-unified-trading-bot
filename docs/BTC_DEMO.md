# BTCUSD demo trading of S4 (demo only, separate from the gold demo)

**What it is.** The frozen S4 (Donchian-80 breakout on H4, trailing stop 3.0 ATR, initial stop 2.5 ATR, 40-day clock) is run on BTCUSD and its signals are traded on the XM demo account (…325) as the symbol `BTCUSD#`, fixed 0.01 lot (0.01 BTC). Evidence so far: the 2018-2026 backtest (`reports/btc/BACKTEST_REPORT.md`) shows +0.09R per trade with a 95% interval of [-0.08, +0.28], so there is **no evidence of an edge**; the profit is mostly long trades in a market that rose 50 times. This demo is for observing the strategy and the broker's behaviour, not a decision to trade BTC.

**Separate from gold (nothing is shared except the generic code).** Own configuration, approval, ledger, store, magic number, scheduled task, heartbeat and kill switch:

| | Gold demo | BTC demo |
|---|---|---|
| configuration | `config\demo_execution.toml` | `config\btc_demo_execution.toml` |
| approval file (written by you) | `config\DEMO_APPROVAL.txt` | `config\BTC_DEMO_APPROVAL.txt` |
| ledger | `data\demo_ledger.db` | `data\btc_demo_ledger.db` |
| candle store | `data\gold`, `data\s4store` | `data\btc_live\BTC_H4_utc.parquet` |
| magic number | 27110101-27110109 | **27110201** |
| scheduled task | `GOLD_UNIFIED_Demo_Tick` | `GOLD_UNIFIED_BTC_Demo_Tick` (every 5 min) |
| kill switch file | `config\KILL_DEMO` | `config\KILL_BTC_DEMO` |
| code | `gold_unified\demo\*` (unchanged) | `btc_demo\*`, `scripts\btc_demo_*.py` |

The BTC code only CALLS the generic, instrument-agnostic functions of `gold_unified.demo` (account block, gates, order, SL/TP verification, trailing stop, kill switch) with BTC's own configuration and ledger. No gold file is modified, and each engine only manages positions with its own magic numbers (tested).

**Flow (`btc_demo\tick.py`).** Every 5 minutes: not approved -> idle. When an H4 bar has just closed (BTCUSD trades 24/7): top up the BTC store from the Standard terminal (read-only), run the frozen S4 in its own process (`btc_demo\s4_btc_adapter.py`, uses the hash-checked `legacy\s4`), then on the verified demo account: kill switch, sync, trailing stop (1.2 R behind the peak), 40-day time stop, then decide and place at most one order per signal with a mandatory stop loss and a 10R safety-net take profit (S4 has no target; recorded as `protective_tp`). Telegram messages are labelled "BTC DEMO". Gates: demo-only account block, signal at most 20 minutes old, price drift 25% of the stop, spread at most 15% of the stop, Standard-versus-Ultra-Low close within 10% of the stop, margin, duplicate protection. The risk caps are informational (same owner choice as the gold demo).

**To start trading (you do this).**
1. Review `config\btc_demo_execution.toml`.
2. `python -X utf8 scripts\btc_demo_show_config.py --terminal` prints its SHA-256 and checks the account and `BTCUSD#`.
3. Create `config\BTC_DEMO_APPROVAL.txt` yourself with exactly four lines: `I APPROVE DEMO ORDER TRADING`, `CONFIG SHA256: <that hash>`, `ACCOUNT: 100000001`, `NO LIVE TRADING`. Any edit to the configuration invalidates it.
Until then the tick idles (heartbeat `reports\status\btc_demo_heartbeat.json`) and no order can be sent.

**Stop it.** Create `config\KILL_BTC_DEMO` (the next tick, within 5 minutes, closes the BTC positions and blocks new BTC orders), or disable the task `GOLD_UNIFIED_BTC_Demo_Tick`. Delete the file to re-arm.

**Known limits.**
- BTCUSD# spread on the Ultra Low account is about $15 now; the backtest used the Standard account's recorded spread ($30-$128), which is a different feed.
- The 10% automatic stop is BTC-only (`btc_demo/killswitch.py`): the BTC ledger's closed P&L plus the open BTC positions' P&L, against the account balance at the BTC ledger's first tick. A gold loss cannot trip it. (The comment in `btc_demo_execution.toml` still says 'account equity'; the file was left unchanged to keep your approval valid.)
- BTC swap (long about -$24 per 1.0 lot per day) is paid on positions held overnight; S4 holds for days.
- A signal older than 20 minutes at the tick is rejected (as with the gold S4). The tick runs every 5 minutes and collects 60 seconds after the bar closes, so this normally does not happen.
- Shown in the Telegram digest (an `S4BTC` row and card after the gold strategies, BTC price in the header, a health issue if the BTC tick is stale or not approved) and in the web dashboard (tab `S4 BTC`, BTC ledger only, never summed into the gold `All bots` tab). BTC code for both lives in `btc_demo\status.py` and `btc_demo` data only.
