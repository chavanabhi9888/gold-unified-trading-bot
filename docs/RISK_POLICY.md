# RISK POLICY (GOLD_UNIFIED)

Demo only until the owner authorises live trading in writing. These rules are enforced in code (`gold_unified/risk.py`, `groups.py`, `guard.py`, `execution/gateway.py`) and covered by tests.

## Per trade
- Risk per trade: **0.5% of real (realised) equity by default; never above 1%.** The 1% maximum is used only when the owner decides so in writing for a small account.
- Lot size is rounded **down** to the broker's lot step and the real risk of the rounded lot is recomputed and stored.
- **If the minimum lot already risks more than the cap, the trade is refused and reported as "not tradable on this account".** Nothing is rounded up.
- A signal is skipped when the round-trip cost (spread + slippage + commission) is above **15% of the stop distance**.
- Every position has a stop at entry. No martingale, no grid, no averaging down, no recovery sizing, no pyramiding.

## Portfolio
- Open-risk caps (sum of initial risk of open positions, % of equity): **1.5% per correlation group, 5% in total, at most 12 open positions, one position per market.**
- Correlation groups are assigned by a fixed rule (`groups.py`): FX_USD_MAJOR, FX_JPY, FX_COMMODITY, FX_EUROPE_CROSS, FX_EXOTIC, IDX_US, IDX_EU, IDX_APAC, ENERGY, METALS, CRYPTO_MAJOR, CRYPTO_ALT, THEMATIC.
- Daily loss cap 1.5% and weekly loss cap 3.0% of equity: no new entries until the next period.
- Equity kill-switch: no new entries when equity is 15% below its peak, or after 8 consecutive losing trades, until the owner reviews (the backtest uses a 30-day pause as a stand-in).
- Same-direction and same-group exposure is limited by the group cap above. Strategies in shadow mode (tier C) never count toward real risk because they place no orders.

## Accounts and safety
- Each bot is bound to ONE demo account number (`GOLD_BOT_<ID>_ACCOUNT`); the guard checks demo mode and the account number at startup and before every order (exit codes 78, 79, 80).
- Only tier B strategies can reach the execution gateway; tier C strategies log shadow signals only.
- One magic number per strategy; signal ids are deterministic and an order is claimed in the ledger before it is sent (no duplicate orders, restart-safe, never re-sends after a crash).
- Algo trading off, terminal disconnected, or account not allowed to trade raises a Telegram alert (`monitor.py`, `scripts/algo_watch.py`).
- Secrets (Telegram token, MT5 login and password) live only in `.env`; they are never printed, logged or committed.
- News: new entries are blocked inside USD high-impact event windows; if the calendar is unavailable the status is "NEWS DATA UNAVAILABLE" and entries are blocked. Non-USD events are not covered (known limit).

## Capital requirement
Gold only: the fixed 0.01-lot demo risk per trade is listed in `reports/demo/RISK_TABLE.md` (rebuilt with `python scripts\demo_risk_table.py`).

## Live trading
Never automatic. It needs the owner's written approval, a separate account decision, a positive forward-test record (at least 100 closed trades per strategy and 6 months, average R above 0 net of real costs, bootstrap lower bound above -0.05 R), and the capital table showing the risk cap is respected.
