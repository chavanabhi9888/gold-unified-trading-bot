# VWAP bounce scalping (second Instagram reel sent by the owner, 11 Dec 2026)

Written BEFORE any result. Research only, nothing is tuned afterwards. The owner asked for this scalping test (owner exception).

## The reel's rules (owner's transcript)
1. Time: scalp gold only 18:30-22:30 IST (New York open).
2. Direction: VWAP on the 5-minute chart. Price above VWAP: only buys; below: only sells.
3. Entry: wait for price to come back to VWAP. After it touches VWAP, a long-wick rejection candle on the 1-minute chart: enter at its close.
4. Stop a little beyond the wick, target 1:2.
5. If price keeps crossing VWAP back and forth, the market is sideways: no trade that day.
6. No scalping at big news (CPI, Fed).

## Exact rules used
- **VWAP:** from 1-minute candles, typical price (high+low+close)/3 weighted by tick volume, restarted at each server day (00:00 server time).
- **Time:** the signal candle closes between 18:30 and 22:30 IST (13:00-17:00 UTC, converted from server time with its daylight-saving rule).
- **Direction:** the last CLOSED 5-minute candle's close vs VWAP at that moment. Above: buys only. Below: sells only.
- **Rejection candle (1-minute), BUY:** its low is at or below VWAP and it closes above VWAP;
  the lower wick (min(open, close) - low) is at least 2 x the body and at least half of the candle's range. SELL: the mirror image.
- **Entry:** at the rejection candle's close (+ spread for buys, + slippage).
- **Stop:** the wick's end minus 0.1 x ATR(14) of M1 (just beyond the wick). **Target:** 2 x the stop distance.
- **Exit:** stop or target (stop checked first inside a candle), otherwise closed at 22:30 IST. One trade at a time.
- **Sideways day:** count the 5-minute closes that change side of VWAP since 00:00 server time, up to the signal.
  4 or more: no trade (for the rest of that day).
- **News:** no entry from 30 minutes before to 60 minutes after a CPI, NFP, FOMC statement or FOMC press conference (data/calendar).
- **Costs:** 0.26 spread plus 0.10 slippage at the entry and at a stop. 0.01 lot ($1 per $1 move).

## Versions
- **MAIN:** all rules above.
- **No sideways rule:** the same without rule 5, to see what that rule adds.

## Data
1. 2015-2022: M1 history with tick volume (research/ma_learn_m1).
2. Recent: M1 GOLD.i# from the XM terminal the MA bots use, 16 Jul - 11 Dec 2026.

## Pass rule (fixed now)
A version WORKS only if ALL hold: net $ above 0 in 2015-2022 after costs; profit factor at least 1.15;
positive in at least 6 of the 8 years; at least 200 trades; net $ above 0 in the recent months.
Otherwise NOT BETTER and nothing is built.

## Note added after the first run (no rule changed)
The XM terminal keeps only ~100,000 one-minute candles, so the recent period is 1 Sep - 11 Dec 2026, not from 16 Jul. The first run stopped with an error when a version had no recent trades; only the report code was fixed.
