# VWAP-MR: session VWAP mean reversion with M1 reversal, XM Standard GOLD, 0.01 lot (written 28 Nov 2026, before any measurement)

Source: the owner's written specification. Isolated research; no existing file, setting, task or order is touched.

## Relation to existing work
No strategy in this project trades session VWAP mean reversion (P6/P9b, S4/S4N, H4b, H4pb, GB4 are different). Earlier research tested a `vwap_fade` idea on M15/H1/H4 candles (`legacy/h4pb/strategies.py`, not an active strategy) and reported that mean-reversion families lost in every market condition; it also tested a VWAP + EMA *trend* pullback (H4a, negative). This version (M5 setup, M1 reversal entry) is not a copy of either. Its history has therefore been looked at for related ideas before.

## Data and split
- **A (long run):** GOLD M1 candles of the XM Standard terminal (`work/repro_s4/src/datastore/GOLD_M1.parquet`), server time, recorded spread and tick volume per candle. **Development** 1 Jan 2015 to 31 Dec 2022; **validation** 1 Jan 2023 to the end of the data (24 Nov 2026).
- **B (real ticks):** XM Standard GOLD Bid/Ask ticks, every month the terminal supplies. Signals come from the same M1 candles as A (same account feed); only execution uses ticks. Reported separately.
- **Forward:** from 28 Nov 2026, reserved, not run.

## Definitions. Three numbers are measured on DEVELOPMENT candles only, without looking at any trade result
- Session = broker server day. VWAP = running sum(typical price x tick volume) / sum(tick volume) over completed M5 candles of the session. ATR = Wilder ATR(14) on completed M5 candles. z = (M5 close - VWAP) / ATR.
- A candle is eligible when it is at least the 13th M5 candle of its session and closes by 23:30 server time.
- **K (stretched):** the 95th percentile of |z| over eligible development candles. Setup when |z| >= K (BUY below VWAP, SELL above).
- **Expansion filter.** No entry window while the latest M5 candle shows either: (a) the 12-candle efficiency ratio |close - close 12 back| / sum of |close changes| is at or above **E** (development 80th percentile) and those 12 candles moved AWAY from VWAP; or (b) one of the last 3 candles has range >= **R** x the ATR before it (R = development 95th percentile of that ratio) with its body pointing away from VWAP.
- **Excursion:** starts at the first M5 candle with |z| >= K; ends when an M5 close is back within K/2 of VWAP (or beyond VWAP), or with the session. **One trade attempt per excursion.**
- **Entry window:** 15 minutes after the latest M5 candle that has |z| >= K and passes the filter; an expansion candle closes the window.
- **M1 reversal (BUY):** bullish M1 candle whose close is above the previous M1 candle's high, with the close still at least K/2 x ATR below VWAP. The first one uses up the excursion, whether the trade is taken or not. SELL mirrors.
- Entry at the next executable price: BUY at the Ask, SELL at the Bid (skipped if none within 2 minutes). No entry from 23:30 server time.
- **Structural stop:** BUY: $0.01 below the lowest Bid low from the start of the excursion to the trigger (tested on the Bid). SELL: the highest Bid high + the spread at entry + $0.01 (tested on the Ask; the same distance rule as BUY).
- **Target:** the VWAP of the last completed M5 candle at the trigger, fixed. BUY exits when the Bid reaches it, SELL when the Ask does. Skipped when reaching it would not make a net profit.
- **Time limit 60 minutes** (a scalp); everything is closed by 23:55 server time and at a market break of 55 minutes or more.
- No other filters (no spread filter, no news filter: the specification has none).

## Risk
0.01 lot = 1 ounce (contract 100). One position at a time, at most 5 trades per session. Planned loss = fill to stop + stop slippage; a trade is taken only if planned loss <= $10 + the session's net so far, so a stop at its planned price cannot take the day below -$10. The open trade is also closed if realised + open reaches -$10 (the structural stop is never further than that). A price gap can still break the limit: every such day is counted. No averaging, grid or martingale. No forced trades.

## Costs
Spread from the real Bid/Ask (A: the candle's recorded spread), charged once. Slippage $0.10 against the trade at entry, stop and time/flat exits; none on the target. Commission $0 (no commission on this account type in the project's settings). No swap (flat every day).

## Reporting and verdict (fixed now)
Trading days = every session with at least 600 one-minute candles, plus any session with a trade; days without trades count as $0.
- **INCONCLUSIVE** if validation has fewer than 300 completed trades.
- Otherwise **PASS** only if all are true: net per trade above $0 in development, validation and B; profit factor at least 1.20 in validation and in A overall; **average daily net at least $10 on validation**; no session below -$10.00 in A or B; every validation calendar year positive; validation net still positive without its 5 best days and without its best month. Otherwise **FAIL**.
