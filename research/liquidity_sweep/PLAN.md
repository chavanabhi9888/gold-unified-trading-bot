# Liquidity-sweep strategies from three Instagram reels (owner's transcripts, 11 Dec 2026)

Written BEFORE any result. Research only, nothing is tuned afterwards. Owner exception to the no-more-scalping note.

## The three reels
- **A. Previous-day 50%:** mark the previous daily candle's high, low and 50%. On 15 minutes: price above 50% sweeps the high and
  closes back inside the daily range -> SELL, target 1 = 50%, target 2 = previous low. Below 50% and sweeps the low -> BUY, targets 50% then previous high.
  If price keeps moving around the 50% level, no trading that day.
- **B. Daily sweep + MSS + FVG (15 minutes):** previous day high/low. Price sweeps one of them, then breaks the recent structure point (market structure shift),
  a fair value gap forms in that move; when price returns to the FVG and makes an engulfing candle, enter. Stop below the FVG, target the next liquidity level.
- **C. Local sweep + MSS + FVG (5 minutes):** the same with the recent swing low / high on 5 minutes. Target: the next liquidity above (equal highs).

## Common
- GOLD, server days (00:00 server time). Signals only from candles closing 01:00-22:00 server time; every trade is closed at the end of the server day.
- Engulfing (BUY): the candle before is red, this one green, closes at or above the previous open and opens at or below the previous close. SELL: mirror image.
- Costs: 0.26 spread plus 0.10 slippage at the entry and at a stop. 0.01 lot ($1 per $1 move). One trade at a time per version. Mirror image for the other side everywhere.
- ATR = ATR(14) of the version's timeframe.

## Exact rules
**A (M15).** PDH, PDL, MID = (PDH + PDL) / 2 of the previous server day.
SELL: a candle's high goes above PDH, it closes back below PDH and above MID. Entry at the next open (skipped if that open is at or below MID).
Stop: that candle's high + 0.1 ATR. Half the size exits at MID, the other half at PDL; the stop applies to what is still open (it is not moved).
Sideways day: if the M15 closes have crossed MID 4 or more times that day before the signal, no trade. One trade per day per side.

**B (M15).** BUY: the first candle of the day whose low goes below PDL is the sweep. Structure point = the latest swing high before the sweep
(a high above the 2 candles on each side). MSS = a candle closes above it within 16 candles of the sweep. FVG = in the candles from the sweep to the MSS candle,
the latest candle k with low[k+1] > high[k-1]; zone = high[k-1] .. low[k+1]. After the MSS, within 16 candles: a candle reaches the zone (low <= zone top),
is a bullish engulfing and closes above the zone bottom -> entry at the next open. Cancelled if a candle closes below the zone bottom first.
Stop: zone bottom - 0.1 ATR. Target: PDH (skipped if it is not above the fill). SELL: sweep of PDH, target PDL.

**C (M5).** BUY: sweep = a candle's low goes below the latest swing low (low below the 3 candles on each side, known 3 candles later).
Structure point = the latest swing high before the sweep. MSS within 24 candles; FVG and engulfing entry as in B, within 24 candles.
Stop: zone bottom - 0.1 ATR. Target: the highest high of the 48 candles before the sweep (the liquidity above); skipped if it is less than 1 x the stop distance above the fill.

## Data
1. 2015-2022: M1 history made into M5 / M15 (research/ma_learn_m1).
2. Recent: M5 GOLD from the Standard terminal, 16 Jul - 11 Dec 2026 (work/h4b_rt_m5.parquet), M15 made from it.

## Pass rule (fixed now)
A version WORKS only if ALL hold: net $ above 0 in 2015-2022 after costs; profit factor at least 1.15;
positive in at least 6 of the 8 years; at least 200 trades; net $ above 0 in the recent months.
Otherwise NOT BETTER and nothing is built.
