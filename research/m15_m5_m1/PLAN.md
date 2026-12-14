# M15 trend + M5 breakout-retest + M1 momentum, XAUUSD 0.01 lot (frozen 28 Nov 2026, before any result)

Source: the owner's written specification. One strategy, one run, no parameter search. Isolated research: no existing strategy, setting, task or approval is touched; no orders.

## Strategy (from the specification)
M15 filter, M5 breakout and retest (2-left/2-right pivot), M1 trigger, net target +$2.50, maximum net loss $3.00, spread filter $0.40, maximum hold 5 minutes, structural stop, skip when the structural stop loses more than $3.00, one trade per setup, one position at a time.

## Definitions fixed here where the specification leaves a choice (SELL mirrors BUY)
1. EMAs: exponential, `adjust=False`, on completed candles. "EMA50 slope is positive": EMA50 of the last completed M15 candle is above EMA50 of the one before.
2. The M15 filter is judged at the entry decision (the close of the M1 trigger candle), on the last M15 candle completed by then.
3. Swing high: an M5 high strictly above the 2 highs before and the 2 highs after. Usable from the close of the second candle after it.
4. Breakout: the first M5 close above the MOST RECENT confirmed swing high (previous close at or below it). One breakout per swing.
5. Retest: the first later M5 candle whose low reaches the level (low <= level) and closes at or above it. Any completed M5 close below the level cancels the setup, before or after the retest.
6. A setup also ends when a newer breakout in the same direction appears, or at a market break of 55 minutes or more (the project's forward_h4b break rule). No other time limit.
7. M1 trigger: the first M1 candle opening at or after the retest candle's close that is bullish and closes above the previous M1 high. **This first trigger uses up the setup**, whether the trade is taken or rejected. A trigger closing at the same moment as a cancelling M5 candle does not count.
8. Retest swing low: the lowest bid low from the start of the M5 retest candle to the end of the M1 trigger candle. Stop = $0.01 below it (SELL: $0.01 above the retest swing high, tested against the Ask).
   No project-wide execution buffer exists. P6's `SL_BUFFER` $0.50 belongs to P6's zone rule and is not used.
9. Costs: slippage $0.10 against the trade at entry, stop exit and time exit (the project's forward_h4b / S4 assumption); none on the target (limit order; no better fill is assumed). Commission $0 (no commission is set in the project's demo configuration). No swap (5-minute trades).
10. Net target: the exit price that gives exactly +$2.50 from the real fill. Planned loss = (fill to stop) + stop slippage; the trade is skipped when it is above $3.00, or when the stop is already reached at entry. Price gaps can make a real loss larger than $3.00; such trades are counted.
11. Entry: the first executable price at or after the trigger close (skipped if none within 2 minutes). Spread filter: spread of that price <= $0.40.
12. 0.01 lot = 1 ounce (contract 100, read from the broker), so $1 of price = $1.

## Two data sets
- **A, the long run (decides the verdict):** GOLD M1 candles of the Standard terminal (`work/repro_s4/src/datastore/GOLD_M1.parquet`, the data on which S4 was reproduced trade by trade), recorded spread per candle (points x 0.01; zero = last real one). Bid candles; Ask = Bid + that candle's spread. Entry at the next candle's open. Both stop and target in one candle: stop first. A gap past the stop fills at the open. Time exit at the close of the 5th candle (the entry candle is the 1st).
  **Development:** 1 Jan 2015 to 31 Dec 2022 (implementation and debugging). **Validation:** 1 Jan 2023 to the end of the data (24 Nov 2026), frozen rules, no changes.
- **B, the real Bid/Ask check:** every GOLD.i# tick of the Ultra Low demo account that the terminal can supply (from about mid-2025 to 27 Nov 2026). Candles are built from these Bid ticks; entries and exits happen on the actual Bid/Ask ticks (stop fills at the tick that reached it; time exit at the first tick 300 seconds after entry). It lies inside the validation dates, so it is a check of realism, not new evidence about time.
- **Forward period:** from 28 Nov 2026. Reserved for a later shadow test. Nothing is run on it.

## Verdict (applied to A: development + validation)
- Sample: at least 300 completed trades, at least 100 BUY and 100 SELL. If not met: **INCONCLUSIVE**.
- Otherwise **PASS** only if all are true: average net per trade above $0; profit factor at least 1.20; net above $0 in development AND in validation; no heavy dependence (net still above $0 without the best month and without the 10 best trades); and data set B's average net is above $0. Else **FAIL**.
