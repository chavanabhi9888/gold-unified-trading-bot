# Why module B and every non-gold market were removed (2026-11-26)

**Decision (owner):** this project exists for gold (XAUUSD) only. Module B and everything that served other markets were permanently deleted on 2026-11-26.

**What module B was:** a daily Donchian breakout strategy run over 59 markets (FX, indices, energy, crypto). It was always experimental. Its frozen historical test failed (1 of 10 pass rules passed; walk-forward out-of-sample 2021 to 2026-11-20: 546 trades, -0.171 R average, Sharpe -0.62, positive in none of 6 years). It was never promoted above Tier C and never placed a demo trade (0 orders, 12 demo decisions all rejected for staleness, price drift or unapproved markets).

**What was removed:** the module B strategy code, its daily report and multi-market backtest engine, the market universe and eligibility tooling, the 59-market D1 data and symbol specifications, the frozen plan and its result and forward-test documents, the matching tests, and the module B entries in the demo configuration (now DEMO-CFG-v7), registry, pipelines and both dashboards. A list of every removed file with its SHA-256 is in `docs/REMOVED_FILES_MANIFEST_20261126.txt`.

**What was kept:** all gold strategies (P6, P9b, S4, S4N, forward_h4b, forward_h4pb and the native ports), the shadow and demo engines (their behaviour is unchanged), the frozen vendored copies in `legacy/`, every earlier gold research result, and the ledgers. Module B's 15 old shadow signals stay in the shadow ledger with status `removed_module_b` (so they no longer count toward the position caps) and are not shown anywhere.

**BTCUSD:** being evaluated in research only (data in `data/btc/`); it is not part of the demo or shadow pipelines and needs a separate approval to be added.

**Recovery:** a full copy of the project as it was before the removal (without `.env` and the live ledgers) was saved outside the project as `GOLD_UNIFIED_before_removal_20261126.zip` in the owner's Documents folder, plus backup copies of both ledgers.
