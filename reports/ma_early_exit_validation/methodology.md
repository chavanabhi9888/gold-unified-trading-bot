# MA 1m early loss exit: methodology (written 7 Dec 2026, BEFORE any result)

READ-ONLY research. No bot code, config, strategy parameter, approval file, hash, live folder or order was touched or generated; nothing is committed. Code: `research/ma_early_exit_validation/study.py`. Outputs: this folder.
Previous work reused (not changed): `research/ma_early_loss_10d/` (run.py, focus.py, PLAN.md, REPORT in `reports/ma_early_loss_10d/`), `research/ma_early_protection/core.py` (candle simulator of the bot rules).

## Owner's rules (fixed, nothing tuned)
| Rule | Wait | Not moved more than | Exit level |
|---|---|---|---|
| A | 3 min | +$1 | -$2 |
| B | 3 min | +$2 | -$2 |
| C | 3 min | +$1 | -$1.50 |
| D | 3 min | +$2 | -$1.50 |
| E | 4 min | +$1 | -$2 |
| F | 4 min | +$2 | -$2 |
| G | 5 min | +$1 | -$2 |
| H | 5 min | +$2 | -$2 |

## Execution (all datasets)
1. Timer from the actual entry tick. Executable prices: BUY exits on the bid, SELL on the ask (the spread is inside every price).
2. At entry + wait (+10 s bot delay) the best executable profit so far (MFE, ticks BEFORE that moment only) is compared with the required movement. If MFE >= required: the trade is not touched.
3. **Primary reading ("armed stop")**: otherwise, if the floating result is already at or below the exit level, the trade is closed at market at that tick; if not, a stop at the exit level is armed and the first later tick through it closes the trade at that tick's real executable price (gap = real tick price, never forced to exactly -2 / -1.50). Slippage 0.12 is subtracted from every simulated exit (sensitivity 0.30 and 0.05, bot 40 s late). Commission 0 (ledger).
4. **Secondary reading ("time exit")**, shown separately for the six wait/movement pairs: if MFE < required at the decision time, close at market at that tick whatever the floating result (the exit level is then irrelevant).
5. If the actual initial stop or any other actual exit happened first, nothing is simulated. The existing stop is never widened (a stop already closer than the exit level is left alone).
6. Hypothetical and actual results are stored separately. Costs reported: slippage assumed in total (0.12 x early exits) and the spread paid at the exit tick.

## Datasets
1. **REAL WEEK**: the 72 closed MA 1m trades of the real ledger (30 Nov - 7 Dec 2026), real fills as baseline, real ticks. (Same data as before; the rules were already looked at on it, so it is not untouched.)
2. **DEV replay**: 26 Aug - 10 Oct 2026, every EMA 9/21 cross judged alone, baseline = candle simulator of the bot's real rules (`core.sim_m1`: stop 6.00, +5 lock, LINE/TREND exit, 60 candles; real dollars, spread 0.27, slippage 0.12), early rule evaluated on the **real MT5 ticks** of the same days. Used to look, not to tune.
3. **OOS replay (untouched)**: 11 Oct - 29 Nov 2026, same method, looked at once, after the rules were fixed.
Caveats of 2 and 3: the baseline is candle-simulated (real ticks only decide the early rule); the live bot trades fewer crosses (one side at a time, 40 a day, spread gate); no 2015-2022 tick data exists.

## Metrics (every rule, every dataset)
Trades; early exits; initial-stop losses avoided (baseline loss reduced); profitable trades wrongly exited and their actual / hypothetical P&L; net improvement; average per trade; win rate; average winner / loser; profit factor; max drawdown; largest winner missed; total losses avoided; slippage and spread cost. Also: excluding the largest winner; number of large losses (<= -5); by BUY/SELL; by session (server hour: Asia 0-8, London 9-15, New York 16-23); by month.

## Verdict rule (fixed now)
Per rule A-H (primary reading). PASS = suitable for **further shadow testing only**, needs all of:
(1) gain > 0 on the real week; (2) gain > 0 on DEV; (3) gain > 0 on OOS; (4) OOS 95% day-block bootstrap range of the gain per trade above 0; (5) OOS profit factor above the baseline's; (6) OOS max drawdown not worse; (7) OOS count of losses <= -5 not higher; (8) OOS gain > 0 with slippage 0.30; (9) OOS gain > 0 with the bot 40 s late; (10) gain > 0 on the real week without its largest winner; (11) OOS gain > 0 for BUY and for SELL separately.
FAIL = OOS gain <= 0. INCONCLUSIVE = everything else.
Overall decision: PASS if at least one rule PASSES, FAIL if all FAIL, else INCONCLUSIVE. No live deployment is recommended from this study.

## Change recorded before any result (7 Dec 2026)
The plan first used 1 Mar - 30 Jun 2026 as DEV and 26 Aug - 29 Nov as OOS. MT5 keeps one-minute candles only from 26 Aug 2026 (ticks go back further, but the candle simulator of the bot rules needs candles), so the available period was split in time instead: DEV 26 Aug - 10 Oct, OOS 11 Oct - 29 Nov. Both are autumn 2026, so market-condition variety is limited; this is reported as a limit. No result had been seen when this was changed.
