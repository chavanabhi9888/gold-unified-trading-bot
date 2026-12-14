# MA demo (MA 1m, MA 5m): demo orders only, added 29 Nov 2026 at the owner's request

**Neither strategy has shown an edge. This is demo observation.**
| | History (0.01 lot, with costs) |
|---|---|
| MA 1m: EMA 9/21 cross + study model (`research/ma_learn_m1`) | final check 2020-2022: -$1,026 over 1,745 trades; about zero without spread |
| MA 5m: EMA 20/50 cross | 2015-2022: -$4,625 over 8,504 trades, lost every year; about zero without costs (`reports/ma_demo/M5_CHECK_2015_2022.md`) |

- Stop 3 x ATR, target the same (1:1), close after 60 candles, 0.01 lot, several trades may be open together. M5 skips cross candles closing at or after 23:12 server time.
- **v2 (owner, 30 Nov 2026):** the one-trade-at-a-time limit was removed for both, and the MA 1m minimum score is **0.200** (was 0.248; scores above it are still taken). Neither change was tested on history; the table above is for the old rules. Version 1 files: `work/ma_v1_backup/`.
- **v3 (owner, 30 Nov 2026), replaces the 3 x ATR stop and 1:1 target:** Stop and target from support and resistance (5 and 15 minute turning points, today and 2 trading days back): target $1 before the nearest level, stop $1 beyond the level on the other side. No trade if the target is under $3 or the stop is over 3 x ATR. Profit lock: after +$3 the stop follows $2 behind the best price (never under +$0.50), only while the PC is awake. Closed after 60 candles. Several trades may be open together. Code `ma_demo/sr.py` (locked). With a trade open, the MA tick checks the price every 3 s until just before the next tick. **Not tested on history (the owner chose no backtest).** Version 2 files: `work/ma_v2_backup/`.
- Added safety limits: MA 1m at most 6 and MA 5m at most 8 trades a UTC day; no new entry after the bot's closed result of the day reaches -$20; the bot closes its trades and stops at an own loss of 3% of its starting balance (about $296). The account is shared with the other demos, so these losses also move the equity used by the gold demo's 10% switch.
- Code `ma_demo/` (`model.json` is a copy of the study model), settings `config/ma_demo_execution.toml`, approval `config/MA_DEMO_APPROVAL.txt` (**written by the owner only**), ledger `data/ma_demo_ledger.db`, magic 27110401 / 27110402, task `GOLD_UNIFIED_MA_Demo_Tick` (every minute at :03; created disabled), dashboard tabs "MA 1m" and "MA 5m".
- The settings file locks the rule files. Editing any of them stops the bot until it is approved again (an open trade keeps its broker stop and target; the 60-candle limit pauses).
- Stop only this bot: create `config/KILL_MA_DEMO` (it closes its trades and blocks new ones). `scripts/demo_kill.py` is for the main gold demo.
- Show the approval text: `python scripts\ma_demo_show_config.py`
