> **2026-11-26: the project is GOLD (XAUUSD) ONLY.** Module B (the multi-market daily strategy) and every other market were permanently removed; see `docs/GOLD_ONLY_NOTE.md`. Mentions of them below are historical.

# FINAL REPORT AND HONEST VERDICT (2026-11-24)

Written for: the owner of the project, who needs to decide what to do next with the capital and the demo accounts.

## Verdict in one paragraph
The infrastructure is built and tested. **No strategy reached Tier B.** The one new strategy that could be tested fairly, module B (a published D1 trend-following idea across 59 markets), was run once under a plan that was frozen and hashed beforehand, and **it failed 9 of its 10 pass checks**: out-of-sample 2021 to 2026-11-20 it lost 0.171 R per trade on average (-34% on a simulated $10,000 at 0.5% risk), and it had no edge even before costs (-0.05 R). The earlier strategies (P6, P9b, S4, S4N, forward_h4b) stay Tier C: they are logged in shadow mode and place no orders. Nothing in this project supports an expectation of profit. Do not trade real money on any of it.

## Update 2026-11-24 (evening): shadow forward test started
Run `FW-MB-v1.0-20261124` is open (definition in `registry/FORWARD_TEST_MODULE_B.md`). Windows Task Scheduler runs `GOLD_UNIFIED_Daily_Shadow` at 04:00 IST (update data, daily report, shadow book, dashboard, forward status) and `GOLD_UNIFIED_Algo_Watch` at logon (alerts if a terminal has algo trading off). Shadow only: no orders, because module B is tier C. First 10 signals (bar 2026-11-23) are logged and waiting for their entry bar; the US news calendar ends 2026-11-10, so they are flagged. 70 tests pass.

## What exists
- Reviewed ledger of every earlier strategy and reproduction of P6, P9b and S4 (`docs/PROJECT_REVIEW.md`, `docs/REPRODUCTION_REPORT.md`).
- A project that each day loads D1 data, evaluates module B, applies the news, cost, risk and cap filters, sizes with lot rounding down, and outputs either exact signals or "NO TRADE TODAY" with reasons (`scripts/run_daily.py`, sample in `reports/daily/`). Module B is Tier C, so signals are logged in SQLite and no orders are sent.
- Safety and engineering: demo-only guard with per-bot account number, tier gate in front of the only order function, idempotent signal ids and claim-before-send (duplicate-proof, restart-safe), algo-trading-off Telegram watchdog, single cost model (spread, slippage, commission, swap), mandatory explicit data windows, frozen-plan hashing, USD news blackout with a fail-safe (`NEWS DATA UNAVAILABLE` blocks entries), dashboard (`reports/dashboard.html`). 65 tests pass.

## Tiers
- **Tier B (demo-trade): none.**
- **Tier C (shadow only):** module_b MB-v1.0 (failed its test; kept only to collect forward evidence), P6, P9b, S4, S4N, forward_h4b.
- **Excluded:** everything on the rejected list in `registry/STRATEGY_REGISTRY.md`.
- Not available: the XAUUSD Liquidity Bot folder (not on this machine).

## Capital and returns: $500 and $10,000 (item F)
Based on real `symbol_info` of the Ultra Low demo account (minimum lot and lot step are identical to the Standard account; spreads about 30% lower). "Tradable" means the minimum lot's loss at the stop is within the risk cap.

| | $500 | $10,000 |
|---|---|---|
| Risk cap per trade | 0.5% = $2.50 (default), 1% = $5 (maximum, needs your written decision) | 0.5% = $50, 1% = $100 |
| **Module B markets tradable at minimum lot** | **0 of 59 at 0.5%; 5 of 59 at 1%** (ETHUSD, LTCUSD, NETH25Cash, NGASCash, CHN50Cash) | **all 59** at 0.5% |
| Module B trades per week | 0.36 (the 5-market subset) | 1.78 |
| Module B expected yearly return | none positive: 2021-2026 OOS years -0.2%, -3.9%, -6.4%, +6.2%, -1.8%, +3.6% (this 5-market case is the same rule; 12-month 5th/median/95th percentile -9% / -1% / +10%; average R -0.013) | none positive: OOS years -7.0%, -1.9%, -13.0%, -11.4%, -2.3%, -4.4%; 12-month 5th/median/95th percentile -20% / -7% / +10% |
| P6 / P9b (gold M15, shadow) | not tradable (stop about $10 to $15 per 0.01 lot vs cap $2.50 to $5) | tradable at 0.5% with about 0.03 to 0.05 lot; no forward evidence |
| S4 / S4N (gold H4, shadow) | not tradable (about $116 per 0.01 lot) | not tradable within the cap even at 1% (needs about $23,000 at 0.5%) |
| forward_h4b (gold M5, shadow) | not tradable at the usual stops | tradable at 0.5% only when the stop is $50 or less per 0.01 lot |
| Expected return of the Tier C strategies | unknown: in-sample numbers are not forecasts; the only untouched-sample tests are zero or negative | same |

Two honest observations for a $500 account: at the 0.5% default almost nothing is tradable, and the five markets that fit at 1% were not profitable in the test (average R -0.013, a 16% drawdown in a simulated run).

## Why module B failed (so the next idea does not repeat it)
1. **No gross edge:** daily Donchian breakouts on this universe average -0.05 R before any cost, consistent with the earlier finding that gold and short-horizon price patterns have about zero gross edge.
2. **Swap is a large drag:** about -0.11 R per trade (XM Forex swaps are big against a daily-ATR stop; trades last about 30 calendar days). Spread and slippage add about -0.04 R. Even with zero swap and zero costs the average stays negative, so cheaper trading would not rescue the rule.
3. Only the energy group was clearly positive (+0.44 R on 32 trades), plus a handful of single markets (OILCash, EURUSD, EURHKD, CADCHF, USDCHF with 5 to 12 trades each). Both crypto groups were net negative. These samples are noise-sized, and picking the winners now would be selection on seen data.

## What is still missing
- **Forward evidence:** 100 closed trades per strategy (60 if low frequency) and 6 months on a separate demo account; none of the strategies has started a valid forward run in this project.
- **A verified US news calendar after 2026-11-10** (entries are currently blocked by the fail-safe).
- **Commission verification** on Forex, index, energy and crypto symbols (verified 0 on gold only).
- **Shadow adapters** for P6, P9b, S4, S4N and forward_h4b inside this project (they still run in their own frozen projects).
- **The forward-test account number** for the guard (`GOLD_BOT_MODULE_B_ACCOUNT`), a separate demo account from the existing bots.
- A **true Micro account** is not needed to answer any question here: this Ultra Low account has the same lot sizes as Standard.

## Options for you (my recommendation first)
1. **Keep everything in shadow mode, collect forward evidence for 6 months, and do not trade real money.** Cheapest, and the only route that can turn evidence into a decision.
2. Stop building strategies on gold or short-term price rules: about 100 variants plus module B found no gross edge. If you continue, use a pre-registered plan on something structurally different (for example a carry/value or cross-sectional idea with its own cost analysis), written and hashed before any test.
3. If the real goal is steady income from $500, the maths does not support it from these strategies: a genuine Sharpe of 0.5 to 1 on $500 is worth roughly $25 to $100 a year before any fees, and none of the tested strategies has that Sharpe.

## What I did not do
No live orders; the only orders ever sent were one 0.01-lot demo round trip on the Ultra Low account to read real commission (you approved it). Old projects were not modified. No credential was printed or copied.
