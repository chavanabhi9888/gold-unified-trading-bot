# RISK DESK dashboard (read-only web page)

A small web page that shows the demo orders and the shadow (recorded-only) signals of every bot, on your PC and on your phone. It only READS the ledgers. It never places, closes or modifies a trade, never writes to any bot file, never reads `.env` and never talks to MetaTrader.

## Files
| File | What it is |
|---|---|
| `server.py` | the web server (Python standard library only), port 8050 |
| `index.html` | the page (plain JavaScript; plain JavaScript and SVG, no external libraries) |
| `charts.py` | separate process (scheduled every 5 minutes by `GOLD_UNIFIED_Trade_Charts`): draws a chart screenshot of every trade into `reports	rade_charts\<bot id>\<ticket or signal id>.png` and writes the current bid/ask and recent candles of open trades to `live.json` (read-only: ledgers, candle stores and, for open trades only, `symbol_info_tick` of the Standard terminal) |
| `start_dashboard.bat` | starts the server in a restart loop and opens the browser |
| `ff_calendar.py` | downloads the **USD** events of the ForexFactory calendar page (this week and next week: time, impact, actual, forecast, previous) into `reports\trade_charts\ff_calendar.json`; run by `live_prices.py` every minute, downloads hourly (every 5 minutes while a released actual is missing). If the page cannot be read it keeps the last good copy, and after a day falls back to the public weekly export (no actuals). `data\calendar` is shown only if nothing was ever downloaded |
| `README.md` | this file |

Data it reads (read-only): `data\demo_ledger.db` (real orders on the demo account) and `data\ledger.db` (shadow signals and their results). Chart images, if a bot saves any, are read from `reports\trade_charts\<bot id>\*.png`.

## Start
1. Double-click `start_dashboard.bat` (or run `python server.py`). The browser opens `http://127.0.0.1:8050`.
2. Check the data loads: `python server.py --test` prints, for every bot, how many demo trades, shadow signals and chart images it found.

## What you see
- **Header:** live GOLD price and spread, a **Demo orders / Shadow (recorded)** switch, price age, and the refresh interval (15 s, 30 s, 60 s, off). Live prices are re-read every 15 seconds.
- **Overview:** bot heartbeats and kill switch, Tokyo / London / New York sessions in IST, the demo account (balance, equity, floating, equity curve from the ledger's snapshots), live totals, live position cards, one card per bot, a P/L calendar (tap a day), today's schedule and upcoming news (below). There is no headline feed. Tap any calendar date for that day's trade summary. A date is green for profit and red for loss: closed trades first; if nothing closed that day, the live result of trades opened that day that are still open (dashed border).
- **Live position cards:** recent candles with entry / stop / target / now, a stop-to-target R bar with best and worst R (approximate, from the candle feed), stop / target / time-limit checks, why it was taken and the chart screenshot. This is a view of the ledger, not a trade watchdog.
- **One page per bot** (All gold, P6, P9b, S4, S4N, h4b, h4pb, and S4 BTC, which reads the separate BTC demo ledger `datatc_demo_ledger.db`): date bar, cumulative curve ($ or R), key figures, daily and by-hour bars, by strategy, day by day, and the order list with filters and search. Tap a trade for all its numbers, **why it was taken**, **why it closed** and its chart. The date bar applies to everything: a trade shows when it was **opened or closed** inside the dates; profit totals count closed trades by close date.
- Demo trades are dated by close date, shadow signals by signal time (the ledger's exit times use mixed time zones). All times are IST.
- In Shadow, R is the figure that matters; the dollar amounts are hypothetical ($10,000 at 0.5% risk).
- "Running" on a bot card means the strategy is enabled in the config, the 5-minute tick reported in the last 15 minutes and the market is open.
- The page draws its own charts, so it loads nothing from the internet.
- Extra read-only endpoints: `/api/status` and `/api/news`.

## Access (who can open it)
The server listens on `0.0.0.0:8050` but answers only this PC (`127.0.0.0/8`) and Tailscale addresses (`100.64.0.0/10`). Every other address gets `403 forbidden`. Only GET requests are served (anything else gets 405), and images are limited to `.png` files inside `reports\trade_charts\<bot id>\`.

The switch is `REMOTE_TAILSCALE` at the top of `server.py`: `True` = this PC + Tailscale, `False` = this PC only (the server then listens on 127.0.0.1 only).

### Phone and friends via Tailscale (no router port forwarding, nothing on the public internet)
1. Install Tailscale on the PC and on the phone and sign in with the same account (https://tailscale.com/download).
2. On the PC, find its Tailscale address: `tailscale ip -4` (it looks like `100.x.y.z`), or open the Tailscale app.
3. On the phone, with Tailscale connected, open `http://100.x.y.z:8050`.
4. If Windows Firewall asks about Python, allow it on the **Private** network. The server still refuses non-Tailscale addresses itself.
5. To let a friend see it: Tailscale admin page (https://login.tailscale.com/admin/machines) -> your PC -> `...` -> **Share**, and send them the invite. They install Tailscale, accept the share, and open the same `http://100.x.y.z:8050`.

## Add a bot
Add one line to the `BOTS` list in `server.py`, using the strategy names exactly as the ledgers write them:

```python
dict(id="NEW", name="New bot", strategies=["new_strategy_name"], tf=60, magic=27110110),
```
`tf` is the strategy's bar length in minutes (used to date shadow signals). Add the same name to `TF_BY_STRATEGY` and, if you want a short label, to `LABEL`. Restart the server.

## Chart images
The Telegram trade charts are drawn in memory and are not saved, so no chart images exist yet (`--test` shows 0). When a bot starts saving PNGs, put them in `reports\trade_charts\<bot id>\` named `<ticket or signal id>*.png` and they appear in that trade's detail.

## Notes
- The existing static dashboards in `reports\` (`dashboard.html`, `demo_dashboard.html`) are unchanged and still rebuilt every hour.
- The server reads the ledgers on every request, so it needs no restart when the data changes.

## Trade charts and live details (2026-11-26)
- Every order has a chart screenshot (entry, stop, target when it is real, exit, result in the title). The **Chart** link in the Orders table and on each live card opens the image; clicking an order opens the details with the screenshot. A link like `http://<address>:8050/#t=D<ticket>` opens one trade directly.
- **Live positions** show, per open trade, the live P/L in $ and R, a bar from -1R to +3R, entry / now / stop / target, age and why it was taken. Prices come from `live.json` (terminal bid/ask, falling back to the last stored candle close; the header chip shows how old they are).
- **Order popup (2026-11-27):** clicking an order opens a popup with the **exit reason** and **why it lost / made a profit**: price move, stop slippage, planned against actual loss, other costs, best and worst price while open, time held, and other losing trades closed within 15 minutes. Built only from the records and stored candles; it never says why the market moved. Best / worst come from `excursions` in `live.json`, saved by `charts.py` every 5 minutes (approximate: whole M15 gold / H4 BTC candles inside the trade, so a newly closed trade may show "not available yet"). Shadow signals show only the exit rule (when saved) and R.
- **🎯 Next trade button (2026-11-27):** per strategy the rule in short, when it can trigger, a checklist of what is met / missing, current levels and likely stop size, the last signal and the last demo trade. Calculated by `watch.py` (read-only) inside the 5-minute chart task and saved as `watch` in `live.json`; it restates the frozen rules in `legacy\` and must be updated if a strategy changes. P6 / P9b and h4b have no single trigger price, and their final setup conditions are not evaluated by the panel.
- **📰 Market news panel (2026-11-27):** USD high-impact calendar, **spike alerts** (5-minute candle range **more than 3x** the average of the previous 20, GOLD and BTCUSD, forming candle included; changed from 2.5x on 2026-11-27 at the owner's request) and Economic Times headlines (public RSS, keyword filter, every 10 minutes; the site's terms of use were not checked). A red banner appears when a spike of the last 30 minutes is against an open demo trade. Collected every minute by `news_watch.py` (run from `live_prices.py`). When a demo trade (gold or BTC ledger) is open, `spike_alert.py` also sends a **Telegram** message for each spike of its market, in either direction, once per chat, only while the spike is under 10 minutes old. **Alerts only:** no stop is moved. Automatic stop tightening was tested on h4pb history and not supported: `research/spike_stop/PLAN.md`, `reports/spike_stop/REPORT.md`.
- **Next trade: BUY / SELL and charts (2026-11-27):** each strategy card has a BUY box and a SELL box (can confirm / waiting / blocked, checklist, trigger values) and one chart per timeframe it uses, with only its own indicators: h4pb D1 (50 / 200 EMA) and H4 (20 / 50 EMA); S4 / S4N / BTC H4 (80-candle channel, 50 EMA); P6 / P9b D1 and H1 (200 EMA) and M15 (entry support / resistance zones from the frozen code via `p6_levels.py`, volume 1.0x / 1.2x, waiting pattern lines); h4b M5 (session range, 1.5x volume line) and H1 (range-size check). No active strategy uses a sloped trend line. Built by `watch_charts.py` every 5 minutes; M5 candles come from `gold_m5.json` (saved by `news_watch.py`). It restates the frozen rules and must be updated if they change.
- Shadow trades have a chart too (entry and stop; the exit time is not recorded reliably, so no exit marker). If a chart is missing, the task creates it within 5 minutes; run `python charts.py --force` to redraw everything.

## GB4-C (gold H1 breakout, rule C)
Tab, card, "Next trade" item with three charts. Orders come from the separate `gb4_demo` system (ledger `data/gb4_demo_ledger.db`); see `research/h1_momentum/GB4_STRATEGY.md`. The dashboard stays read-only. Restart the server after `server.py` changes.

## Missed trades (added 30 Nov 2026)
`missed.py` runs after the trade charts (task `GOLD_UNIFIED_Trade_Charts`, every 5 minutes) and lists signals the demo bots did not act on (offline, asleep, disconnected, late, waiting for approval). It places no order, never writes a bot ledger, and writes only `data/missed_signals.db`; the "Missed trades" tab shows it. Starts at 30 Nov 2026 04:00 IST. "If taken" is an estimate of one signal alone, never part of any result. P6, P9b and S4 come from the shadow ledger (a gap of at most 24 hours). Backup of the earlier dashboard files: `work/dashboard_backup_before_missed/`.
