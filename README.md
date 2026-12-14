# GOLD_UNIFIED: an automated trading system built to be tested, not to be trusted

Python system that trades gold on an MT5 **demo** account with moving-average strategies (1-minute and 5-minute), a web dashboard, and a strict safety design. The point of the project is **engineering and honest research**, not profit.

> Demo account only. Not financial advice. In my own tests the baseline strategies lose money, and I report that.

## What it does
- Reads MT5 candles, finds EMA crossovers, places and manages demo orders (stops, trailing stops, targets).
- Web dashboard: open trades, closed trades, missed signals, charts, performance, health.
- Runs every minute as a scheduled task with locking, a ledger (SQLite) and an audit trail.

## What I am proud of
| Area | What I did |
|---|---|
| Safety | Orders only on a named demo account; changes to rule files need a hash-locked approval file; live trading is not a mode anywhere. |
| Reliability | Found and fixed bugs before deployment: delayed trailing-stop close that could close a trade at a worse price, a crash when support/resistance was missing, one failing strategy stopping another. Added per-strategy health alerts with de-duplication and recovery. |
| Testing | 670 automated tests, a fake broker, and a differential replay of 2015-2022 history that proved the new code gives the same trades as the old code (3,000 signal windows, 800 MA 1m trades, 120 MA 5m trades). |
| Research honesty | Pre-registered plans before looking at results; in-sample vs out-of-sample split; bootstrap ranges. Six sideways-market filters and six early-profit-protection families were tested. **None passed** and the reports say so. |
| Operations | Backup, rollback steps and a written pre-activation review before every deployment. |

## Example research reports
- `reports/ma_early_protection/REPORT.md` - does protecting profit earlier help? Result: no model passed.
- `reports/ma_sideways/REPORT.md` - do sideways-market filters help? Result: all failed.

## Tech
Python, pandas / numpy, MetaTrader5 API, SQLite, a small web server, Windows Task Scheduler, pytest.

## What I learned
1. A backtest is only as good as its cost and fill assumptions.
2. Failures worth reporting: a rule that "looks right" often loses after costs.
3. Most live bugs sit in the rarely used paths (missing data, delayed actions). Test those first.
