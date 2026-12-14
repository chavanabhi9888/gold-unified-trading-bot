# SCALP2: a gold scalp with a $2 net target at 0.01 lot (written 28 Nov 2026, before any result)

Owner's request: study a new $2 scalping method as a separate strategy, then test it on demo with costs included.
Research only at this stage. No existing bot, setting, record or approval is touched.

## Data
GOLD 1-minute candles from the Standard terminal (`work/repro_s4/src/datastore/GOLD_M1.parquet`), with the recorded spread of each candle (points x 0.01). Signals use 5-minute (and 1-hour) candles built from them.
- **Development:** signals 21 Nov 2021 to 31 Dec 2024. All 12 variants are compared here.
- **Holdout:** signals 1 Jan 2025 to the end of the data (24 Nov 2026). Only the ONE variant chosen on development is judged here. Other holdout figures are information only and cannot be used to choose.
- These candles were used before to test other strategies, but never these rules.

## Four ideas (BUY shown; SELL is the exact mirror)
Signals are checked at the close of a 5-minute candle that closes from 07:00 to 20:00 UTC. ATR = Wilder ATR(14) of the PREVIOUS 5-minute candle.
- **A, burst:** first close above the highest high of the 12 candles before; green body at least 1.0 x ATR; tick volume above 1.5 x the average of the 20 candles before.
- **B, trend pullback:** last finished 1-hour candle closes above its EMA50 and EMA20 is above EMA50. The 5-minute low touches the 5-minute EMA20, the candle is green and closes above it, and the previous candle's low was above its EMA20 (first touch).
- **C, snap-back:** the previous close was below SMA20 - 2 standard deviations (20 closes); this candle is green and closes back above that line.
- **D, opening range:** range of 07:00-07:15 UTC and of 13:30-13:45 UTC. First 5-minute close above the range within the next 60 minutes (once per side per session).

## Trade (the same for all)
- Entry: open of the next 1-minute candle. Skipped when the recorded spread is above $0.60. One trade at a time per variant.
- **Target: +$2.00 NET** (measured from the real fill, so spread and entry slippage are already paid).
- **Stop: $2, $4 or $6** from the fill (4 ideas x 3 stops = 12 variants).
- Time limit: 60 minutes, then close at market.
- When one 1-minute candle holds both target and stop, the stop counts. A gap beyond the stop fills at the candle's open.

## Costs
- **Primary:** recorded spread + $0.10 slippage at entry + $0.10 slippage on stop and time exits (none on the target, a limit order).
- **Stress:** recorded spread + $0.20 slippage at each of those fills.
- **Demo-like (information only, cannot pass the rule):** fixed $0.27 spread (the 3 demo entries so far had $0.26-0.27), no slippage.
- Commission and swap: none (no commission on this account type; no trade is held for more than 60 minutes).

## Choice and pass rule
Chosen variant: highest average net dollars per trade on development (primary costs) among variants with at least 300 development trades.
It is SUPPORTED only if ALL are true:
1. Development average above $0.
2. Holdout: at least 200 trades and average above $0.
3. Holdout: lower bound of the 95% month-bootstrap range of the average above $0.
4. Holdout average above $0 under stress costs.
5. Holdout average above the 95th percentile of random entries (same side, year and hour, same target, stop, time limit and primary costs).

## After the test
- SUPPORTED: build a separate demo system (own settings, approval file written only by the owner, ledger, magic number, kill switch), 0.01 lot.
- NOT SUPPORTED: report it. A demo or paper test of it would be for observation only, and only if the owner still asks after reading the result.
