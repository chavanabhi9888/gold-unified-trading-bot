# SHADOW OPERATIONS (forward test, no orders)

**Demo order trading is disabled and stays disabled until the owner authorises it in writing.** Every strategy is Tier C (shadow only). The execution gateway refuses anything that is not Tier B, and the ledger's `orders` table must stay empty (the dashboard shows its count). Nothing is promoted automatically.

## What runs and when (Windows Task Scheduler, all allowed on battery)
| task | schedule | steps |
|---|---|---|
| `GOLD_UNIFIED_Fast` | every 15 min | `gold_store` (standard-feed gold candles), `s4_update` (H4 + M1), `s4` (S4 and S4N signals), `h4b` (read-only mirror of forward_h4b), `settle_legacy` (P6/P9b/S4/S4N outcomes) |
| `GOLD_UNIFIED_P6_Hourly` | hourly | `gold_store`, `p6` (P6 and P9b signals), `settle_legacy` |
| `GOLD_UNIFIED_Daily_Shadow` | 04:00 IST | `calendar`, `health`, `status`, `dashboard` (the 04:00 Telegram message was dropped 2026-11-26; the 3-hourly digest replaces it) |
| `GOLD_UNIFIED_Algo_Watch` | at logon, restarts | watchdog: alert when a terminal has algo trading off or is disconnected; writes a heartbeat |

Run any of them by hand: `python scripts\run_pipeline.py --preset fast|p6|daily` (or `--steps a,b,c`). Every step is isolated: a failure is recorded as an ERROR event and the next step still runs. Logs: `reports\pipeline.log`, `reports\algo_watch.log`. Both MT5 terminals must be open and logged in.

## Signal classes (kept separate everywhere)
- **VALID**: the news data is complete for the signal's real entry instant. Either every event family is covered for that date, or a family's dates are unpublished but its verified historical release time of day cannot contain this entry time. Only VALID signals count as evidence.
- **NEWS_PARTIAL**: only ISM (T2) is unknown and the entry time could fall in its release window.
- **NEWS_UNVERIFIED**: a T1 family (NFP, CPI, FOMC) has no coverage for that date and the entry time could matter. Tracked, but not valid evidence.
- **BLOCKED_NEWS**: the entry falls inside a blackout window. Not tracked as a trade; shown under blocked signals.
- **REJECTED_BY_BOT**: forward_h4b's own gate refused the signal (shown under blocked, never traded).
- **Portfolio status:** ACCEPTED, CAP_BLOCKED or NOT_TRADABLE. CAP_BLOCKED (a group/total cap would be exceeded) and NOT_TRADABLE (even the minimum lot risks more than the cap at the hypothetical $10,000 and 0.5%; this is the case for S4 and S4N, about $82 against $50) are still TRACKED standalone, because an R multiple does not depend on lot size and the strategy's own evidence must not be distorted by the others. Both are excluded from the combined book and never count toward the caps.

## Risk caps across reruns and restarts
Caps (1.5% per correlation group, 5% total, 12 positions) are evaluated against every ACCEPTED shadow position of every strategy, read from the ledger (`Ledger.held_positions`). Nothing is kept in memory, so reruns, crashes and restarts cannot forget a position. Strategies may hold the same market (all five gold strategies are in group METALS and share its 1.5% cap), but a single strategy holds at most one position per market. Tests: `tests/test_shadow_engine.py`.

## News calendar coverage (never invented)
Files in `data/calendar`: `us_news_calendar_base.csv` (the original verified calendar, byte-identical copy), `us_news_calendar_extension.csv` (official schedule rows fetched 2026-11-24), `COVERAGE.json` (what is verified, per event family, with sources).
- NFP and CPI: official BLS schedule through 2027-12 (08:30 ET as printed).
- FOMC: official Federal Reserve meeting dates (2026-12-09 confirmed; 2027 marked tentative by the Fed). The statement time and press conference are not printed on that page, so those days are blocked for the whole Eastern day.
- ISM: **no future release dates are published on any readable official page** (ISM's own site requires a login). No ISM rows were created. Entries are judged by time of day instead (see VALID above).
- The health check warns when fewer than 30 days of NFP, CPI or FOMC coverage remain. To extend: re-read the official pages and run `scripts\build_calendar_extension.py` after updating its date lists. Do this at least weekly; BLS and the Fed can change dates.

## Adapters (frozen strategy code, unmodified)
Each runs in its own process (the old projects use clashing module names) from a byte-identical copy in `legacy/` whose SHA-256 manifest is verified on every run; a changed file stops the adapter (tested).
- **P6 and P9b** (`adapters/p6_adapter.py`, `legacy/p6`): frozen `load_candles_until`, `build_levels`, `run_version` and `simulate` on the gold candle store (`data/gold`, standard feed). **Window caveat:** the frozen level builder counts touches over the whole history it is given, so signals depend on the window; the legacy live bot's 600-candle window does not reproduce its own backtest (only 77% of P6 signals and 67% of P9b signals matched). The backtest's full window (from 2018-06-01) takes more than 25 minutes per run on this PC. The window start used here is explicit and set in `adapters/p6_adapter.py` (`GOLD_P6_START`); Measured with the default window (start 2025-01-01, about 45,000 M15 bars, 2 min 20 s per run): **8 of 8 stored P6 and 8 of 8 stored P9b signals reproduced** (2025-09 to 2026-11). P6/P9b shadow results use the legacy cost convention and a shorter window, so they are **not** comparable with the 718-trade backtest.
- **S4 and S4N** (`adapters/s4_adapter.py`, `legacy/s4`): frozen `DonchianTSMOM` (N=80, trail 3.0) and `NewsAwareS4` with its frozen NewsGuard fed the timed events of the extended calendar; outcomes from the frozen `run_backtest` on M1 bars. Equivalence with the stored backtest signals is tested (`tests/test_adapter_s4.py`).
- **forward_h4b** (`gold_unified/mirror_h4b.py`): a read-only mirror of the bot's own ledger and state (its ORDER, REJECT and CLOSED rows). No logic is duplicated and no file of the bot is touched. It has produced no events yet.

## Telegram
Put `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_IDS` (comma separated) in `C:\GOLD_UNIFIED\.env` yourself (blank placeholders are already there). Until both are filled the daily message and the watchdog alerts only print to the console and the log files. No token is read from any other project.

## Where to look
`reports\status\STATUS_latest.md` (daily status: new signals, blocked signals and reasons, open shadow positions, closed trades, net R and expectancy, data and broker errors, forward-test progress), `reports\dashboard.html`, `reports\status\health_latest.json`, `data\ledger.db`.

## Verification performed (2026-11-25)
- **P6 end to end:** 3 real stored trades (two winners +1.54 R and +2.00 R, one stop) replayed through the adapter, the shared engine, the ledger and the frozen `simulate()`: settled R and exit times match the stored backtest exactly (`scripts/p6_end_to_end.py`).
- **S4 end to end:** 4 real stored trades (-1.001, -0.368, -0.638, +2.515 R) through adapter, engine, ledger and the frozen `run_backtest`: exact match (`scripts/s4_end_to_end.py`). 6 random stored S4 signals reproduced at their own instants (`tests/test_adapter_s4.py`).
- **Frozen-code guard:** modifying any legacy file stops the adapter (tested).
- **Order safety:** a test fails if any script, adapter or legacy copy contains an order call; the ledger's `orders` table is empty; the one-off demo-order probe script was disabled (`scripts/disabled/`).
- **Scheduler:** all four tasks registered and allowed on battery (the default blocks tasks on battery, which had left the watchdog task queued and would have skipped the 04:00 run). The watchdog writes a heartbeat that the health check reads, so a dead watchdog is detected even if Task Scheduler's state looks fine.
- **Health findings fixed on the way:** a dead watchdog launch, an H4 freshness check that flagged current data, a server-time versus UTC mix-up in the gold store check, and a quoting bug in the pipeline log line. 95 tests pass.
