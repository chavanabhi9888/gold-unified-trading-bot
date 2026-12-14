# DEMO RUN GUIDE

Everything here is demo / paper only. Every strategy is Tier C, so the shadow pipeline logs signals and sends no orders; demo orders are placed only by the separate demo engine.

## One-time setup
1. `cd C:\GOLD_UNIFIED` then `setup.cmd` (installs `requirements.txt` and runs the tests; all must pass).
2. Copy `.env.example` to `.env` and fill in (never share or commit this file):
   - `MT5_MICRO_LOGIN`, `MT5_MICRO_PASSWORD`, `MT5_MICRO_SERVER` (the Ultra Low demo account, server `XMGlobal-MT5 2`), `MT5_MICRO_PATH` (path to that terminal's `terminal64.exe`).
   - `GOLD_BOT_MODULE_B_ACCOUNT` = the demo account number the forward test will use (must be separate from the accounts of forward_h4b, forward_h4pb, forward_h4b_news and manual trades).
   - `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_IDS` (comma separated; optional, console only if empty).
   - `GOLD_WATCH_TERMINALS` (names and `terminal64.exe` paths to watch for algo-trading-off).
3. In each MT5 terminal: log in to the demo account and switch **Algo Trading** on.

## Every day (IST)
- Run at **04:00 IST**: the D1 bar closes at 00:00 server time, which is 02:30 to 03:30 IST depending on EU daylight saving, so 04:00 IST is always after the close.
  1. `python scripts\update_data.py` (appends the new closed D1 bars)
  2. `python scripts\run_daily.py --notify` (writes `reports\daily\daily_<date>.txt/.json`, logs shadow signals in `data\ledger.db`, sends Telegram)
  3. `python scripts\make_dashboard.py` (writes `reports\dashboard.html`)
- The scheduled tasks (Daily_Shadow 04:00, Fast, P6_Hourly, Demo_Tick, Dashboards) run `scripts\run_pipeline.py` presets, `scripts\demo_tick.py` and `scripts\rebuild_dashboards.py` with pythonw.
- Keep `python scripts\algo_watch.py` running (every 60 s it checks each terminal; Telegram alert if algo trading is off or the terminal disconnects, plus a recovery message with the gap length).

## What the daily report says
`NO TRADE TODAY`, or the signals with exact reference price, stop, lots and risk in dollars; plus the status of every market (no signal, blocked with the reason, not tradable on this account), news status, and the tier of every strategy. `NEWS DATA UNAVAILABLE` blocks all entries: **the verified US calendar currently ends on 2026-11-10 and must be extended** before any real signal can pass.

## Forward test of a strategy (only after it reaches Tier B)
- Separate demo account, one process per account, magic number per strategy, guard bound to the account number.
- Success needs at least 100 closed trades per strategy (60 if low frequency) and 6 months; average R above 0 net of real costs and bootstrap lower bound above -0.05 R. Any rule change starts a new run id.
- Check every real deal's commission: commission is verified 0 only for gold symbols so far.

## If something fails
- A refused order shows the guard exit code: 78 not demo, 79 wrong or unconfigured account, 80 no account information.
- After a crash or restart the gateway reconciles claimed orders with open positions and never re-sends (an unmatched claimed order is flagged "unconfirmed" for a manual check).
- Never put live credentials into this project. Live trading needs the owner's written approval.
