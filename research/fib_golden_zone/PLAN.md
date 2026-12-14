# Fibonacci "golden zone" scalping (Instagram reel sent by the owner, 11 Dec 2026)

Written BEFORE any result. Research only, nothing is tuned afterwards. The owner asked for this test after the
no-more-scalping note: an explicit owner exception, like the other tests.

## The reel's rules (owner's transcript)
5-minute chart. Find the trend. In an uptrend, mark the recent swing high and wait for price to break it.
Draw Fibonacci from the recent swing low to the recent swing high (levels 0, 0.618, 0.705, 0.79, 1).
The 0.618-0.79 area is the "golden zone". When price comes into it and makes a good engulfing candle, enter.
Stop below the 0.79 level, target 1:2. (Downtrend: the mirror image.)

## Exact rules used
- **Candles:** M5 GOLD.
- **Swing points:** a swing high is a candle whose high is the highest of the 3 candles before and the 3 after
  (known only 3 candles later); a swing low is the same for lows.
- **Trend (main version):** EMA 50 above EMA 200 on M5 for buys, below for sells.
- **Break:** a candle CLOSES above the latest swing high (the candle before closed at or below it). Sells: below the latest swing low.
- **Fibonacci:** from the latest swing low before the break (A) to the highest high since the break (B).
  B keeps rising with new highs until price starts to come back. Golden zone = B - 0.618 x (B - A) down to B - 0.79 x (B - A).
- **Entry:** a candle touches the zone (low at or under the 0.618 level), is a bullish engulfing
  (the candle before is red, this one is green, closes at or above the previous open and opens at or below the previous close),
  and closes at or above the 0.79 level. Entry at the next candle's open.
- **Cancelled:** a candle closes below the 0.79 level first, or 48 candles (4 hours) pass, or a new break replaces it.
- **Stop:** 0.79 level minus 0.1 x ATR(14) (just below the level). **Target:** 2 x the stop distance from the fill.
- **Other exits:** flat at 23:55 server time; no entry after 23:30 server time or across a weekend gap.
- **Costs:** 0.26 spread plus 0.10 slippage at the entry and at a stop. 0.01 lot ($1 per $1 move).

## Versions
- **MAIN:** as above (with the EMA trend).
- **No trend filter:** the same, without the EMA 50/200 check.

## Data
1. 2015-2022: M5 made from the M1 history (research/ma_learn_m1).
2. Recent: M5 GOLD from the Standard terminal, 16 Jul - 11 Dec 2026 (work/h4b_rt_m5.parquet).

## Pass rule (fixed now)
A version WORKS only if ALL hold: net $ above 0 in 2015-2022 after costs; profit factor at least 1.15;
positive in at least 6 of the 8 years; at least 200 trades; net $ above 0 in the recent months.
Otherwise it is NOT BETTER and nothing is built.
