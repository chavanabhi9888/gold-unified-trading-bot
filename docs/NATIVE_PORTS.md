# Native ports of forward_h4b and forward_h4pb (Phase 1: signal generation, verified; nothing is wired into trading yet)

**Why.** forward_h4b and forward_h4pb were frozen forward tests that ran as separate bots in the old project (`C:\scalp`), on their own account. GOLD_UNIFIED only copied their orders. If a bot stops, the strategy stops. The native port moves the signal generation into this project, so it no longer depends on the old bots, their ledgers or the old folders.

**How (same pattern as P6 and S4).** The frozen strategy code is vendored as BYTE-IDENTICAL copies with SHA-256 manifests, and is run in its own process by an adapter that refuses to run if any file differs:

| strategy | vendored copy | adapter | what runs |
|---|---|---|---|
| forward_h4pb (H4 EMA20/50 pullback, D1 trend, RR 3, 30-bar time stop) | `legacy\h4pb` (strategies.py, indicators.py, data_io.py from research_v2) | `adapters\h4pb_adapter.py` | the frozen `strategies.generate` on closed H4 / D1 candles |
| forward_h4b (session breakout, 1:3, 15% cost filter) | `legacy\h4b` (the `scalp_system` strategy and its 9 minimal dependency files plus default.yaml) | `adapters\h4b_adapter.py` | the frozen `SessionBreakout.generate` on closed M5 / H1 candles |

Only signal code is vendored. The bots' execution code (sizing, orders, exits, ledger) is NOT copied; it will be re-implemented inside the demo engine in Phase 2 and tested separately. The frozen originals under `C:\scalp` are untouched; they are only imported read-only by the parity tests.

**Data.** Live candles are read (read-only, under the project's MT5 lock) from the Standard terminal, the feed the frozen strategies were built on, with the frozen bots' own window sizes (M5 8000 + H1 1500; H4 6000 + D1 2000), closed candles only.

**What was verified (tests/test_native_ports.py, all passing).**
1. Vendored files are byte-identical to the frozen sources and match their manifests; a changed file stops the adapter.
2. Over the full research history the adapters reproduce every frozen signal exactly: forward_h4pb 1,000 of 1,000, forward_h4b 2,418 of 2,418 (bar time, side, stop, reason).
3. The frozen bot's own live-window parity rule holds for both (last-window signals equal full-history signals over 28 days).
4. All 258 trades of the frozen forward_h4b reference replay come from adapter signals.
5. Live check against the frozen forward_h4pb bot's own ledger: the adapter finds the same four bars (23 Nov 12:00, 16:00, 20:00 and 24 Nov 12:00 server time), all SELL; the three orders' stop distances agree with the bot's order stops within the fill slippage (differences 1.07, 0.23 and 0.11 points).

**Observation, resolved 2026-11-26.** The 24 Nov 10:30 server-time London SELL that the adapter found and the old forward_h4b bot did not record is real (close 3614.10 below the range low 3615.02, tick volume 2185 against a 20-candle mean of about 1349, ratio 1.62). The old bot can never trade: the frozen strategy skips the newest candle (`j + 1 >= n`) and the bot only acts when the signal is on the newest candle (`idx == n - 1`). Checked by replay: with the data ending at the signal candle the frozen strategy gives no signal; one candle later it does, as the second-newest candle, which the bot ignores. The bot has recorded 0 trades since 20 Nov. The first native port saw the signal one candle (5 minutes) late, which in the history turns the frozen +0.054R per trade (258 trades) into -0.067R (255 trades), measured with the frozen engine's own price model (see the shadow settlement section).

**Live wrapper (2026-11-26).** `adapters\h4b_live_adapter.py` appends one inert placeholder candle (open = high = low = close = the last close, tick volume 0) after the last closed candle, so the frozen strategy reports the breakout on the candle that just closed, the backtest's entry point. Nothing frozen is modified (`adapters\h4b_adapter.py` and `legacy\h4b` are byte-identical). `adapters_runner.native_signals("h4b", ...)` now uses it, so the demo engine and the shadow ledger both enter at the backtest's point. `tests	est_h4b_live_wrapper.py` checks it on history with the frozen bot's own window: 40 sampled signal candles reproduce exactly (side, stop, reason) and 40 in-session candles without a signal produce none. On live data it returns the same signal set as the plain adapter.

**Dry run (places no order).** `python scripts\native_signals_check.py [m5_bars] [h4_bars]`

## Phase 2 (implemented 2026-11-25; demo configuration DEMO-CFG-v6, awaiting your written approval of its SHA-256)

New demo strategies `forward_h4b_native` (magic 27110108) and `forward_h4pb_native` (magic 27110109). Both place exactly 0.01 lot, run concurrently with every other strategy, and use the project's safety gates (hard demo-account block, mandatory SL and TP verified after the fill, duplicate-order prevention, feed check Standard vs Ultra Low, news class, kill switch). The old order-copying followers `forward_h4b` / `forward_h4pb` are switched OFF in the configuration (kept only for reporting), so a trade is never doubled. The old bots may keep running; the shadow mirror still records their trades.

Frozen execution rules re-implemented in the demo engine (every one tested on the fake broker, tests/test_native_demo.py):

| rule | forward_h4b_native | forward_h4pb_native |
|---|---|---|
| signal | vendored frozen SessionBreakout on closed M5 / H1 candles | vendored frozen EMA pullback on closed H4 / D1 candles |
| stop | the signal's stop price | the signal's stop DISTANCE applied to the fill |
| target | 3 x the stop distance from the fill | 3 x the stop distance from the fill |
| cost filter | (spread + 0.20) / stop <= 15% | none in the frozen order |
| price drift | reject if the price moved > 0.5 x stop from the signal close (the generic stop-distance consistency limit is widened to the same 0.5) | generic limit 0.25 |
| entries | none after 23:30 server time | none |
| exits the broker cannot hold | TIME after 12 closed M5 candles without +1R; MAXHOLD after 96 closed candles; ROLLOVER flat from 23:55 server time (precedence ROLLOVER, MAXHOLD, TIME, candles counted like the frozen bot) | time stop at 120 h (30 H4 bars) |
| schedule | M5 candles are checked only inside 08:00-11:05 and 14:30-17:35 UTC (London / New York breakout windows), so the tick still sleeps the rest of the day | each H4 close |

New code (the only changed files): `gold_unified/demo/{model,config,safety,executor,schedule,signals,pipeline}.py` and `config/demo_execution.toml`; `tests/test_phase2_protection.py` requires that exactly these eight files changed since the last research snapshot. `tests/conftest.py` marks the four older snapshot tests as expected failures because those snapshots contained the files Phase 2 changed on purpose.

**Not done (deliberately deferred).** Shadow-ledger integration of the native strategies: the shadow engine needs a settlement engine for them, and unsettled "open" shadow signals would count toward the shadow caps and distort the other strategies. Native signals, decisions and trades are recorded in the demo ledger and appear on the demo dashboard; the shadow mirror continues to record the old bots' trades. Telegram uses the existing message format (no chart for forward_h4b_native, whose M5 data is not stored).

**Until you approve the new configuration hash, demo order trading is paused (the tick reports "approval file does not match") because any edit to the configuration invalidates the approval by design.**


## Shadow settlement (2026-11-26)

`forward_h4b_native` and `forward_h4pb_native` are tracked in the shadow ledger (`gold_unified
ative_shadow.py`, pipeline steps `h4b_native`, `h4pb_native`, `settle_native` in the 15-minute fast run). Each signal is settled by replaying the FROZEN engine of its strategy on closed Standard-terminal candles, so shadow R is comparable with the frozen backtest figures:

| | forward_h4b_native | forward_h4pb_native |
|---|---|---|
| frozen engine replayed | `scalp_system.backtest.engine.simulate_trade`, exit mode B | `research_v2.engine.outcomes`, RR 3, horizon 30 |
| entry | open of the next M5 candle; BUY +spread +0.10, SELL -spread -0.10 | open of the next H4 candle; BUY +spread, SELL -spread |
| R = 1 | from that effective fill to the stop (SELL stop = stop - spread) | the signal's stop distance from the fill |
| exits | target 3R; stop exits 0.10 beyond; stop first; ROLLOVER (candle closing 23:55 or later, or a gap of 55+ minutes), TIME (12 candles, best excursion below 1R), MAXHOLD (96) at the close | target 3R; stop at -1R; the close of the 30th candle |
| rejected | last 30 minutes before the rollover; 15% cost filter on the ENTRY candle's spread, (spread + 0.20) / stop | none |

**Check.** `tests/test_native_shadow.py` replays the frozen engines trade by trade: all 258 forward_h4b trades match the frozen engine's R (to 1e-9), exit reason and holding time (average +0.0543R, dev +0.045R, lockbox +0.058R); 977 forward_h4pb signals match the frozen research engine's R. The reference outcomes are stored in `tests/data/h4b_frozen_trades.csv` and `h4pb_frozen_outcomes.csv`.

**The earlier gap (-0.09R against +0.045R), explained.** The first replay (a) measured R from the open and charged one spread to net R, where the frozen engine measures R from the effective fill (spread and 0.10 slippage inside the risk) and charges 0.10 on stop exits; (b) judged the TIME rule's +1R against the wrong risk; (c) applied the cost filter with the spread multiplied by the point twice, so 1,380 signals passed instead of the frozen 309.

**Differences kept on purpose.** Positions may overlap (the frozen backtests take one at a time; the live bots do not, and the demo is concurrent). forward_h4pb uses 30 candles in the replay, the frozen engine's horizon; the demo closes after 120 hours, which differs only across weekends. The frozen engine's near-break entry block (51 of 309 signals, mostly around data gaps) is not applied because it cannot be known when the signal arrives.
