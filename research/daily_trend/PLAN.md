# Daily trend-following and buy-and-hold on gold (owner, 11 Dec 2026). Written BEFORE any result. Research only.

## Data and timing
- data/gold/D1.parquet: Standard GOLD daily candles, 4 Jun 2001 to 10 Dec 2026 (broker days).
- Every rule decides on a daily CLOSE and acts at the NEXT day's open. No look-ahead.
- Return of a day = position x (close / previous close - 1); on a change day the open price is used for the part before / after the switch.
- Size: always 1x the gold price (no leverage), shown as % growth and also as $ at 0.01 lot (1 oz).

## Costs
- Every entry or exit: $0.36 (spread 0.26 + slippage 0.10) at any price level, as a % of the price that day (bigger % in early years: conservative).
- Overnight swap, two cases (reported side by side, both shown everywhere):
  - A: no swap (what the XM demo account charged on 7 overnight trades: $0).
  - B: today's listed XM swap applied all the way back: BUY held -$0.7475 per oz-lot-unit per day at 3650 = -7.5% a year of the price; SELL held +1.65% a year.
    Applied as a % of price per calendar day (weekends included, like the broker's triple Wednesday).

## Versions (fixed now)
- BH: buy and hold from the first day.
- T200: long when the close is above its 200-day simple average, otherwise flat (long-only).
- X50: long when the 50-day average is above the 200-day average, otherwise flat (long-only).
- D55: Donchian, long AND short: BUY on a close above the highest high of the previous 55 days, exit on a close below the lowest low of the previous 20 days;
       SELL mirror (close below the 55-day low, exit on a close above the 20-day high). Flat otherwise.
- M12: 12-month momentum, long-only: at each month's last close, long for the next month if the close is above the close 252 trading days earlier, else flat.

## Reported
CAGR, max drawdown (peak to trough), CAGR / max drawdown, % of calendar years positive, worst year, time in the market, number of trades,
for: whole 2001-2026, 2001-2012, 2013-2026, and 2025-2026 alone. Plus $ at 0.01 lot since 1 Jan 2015 (to compare with the bots).

## Pass rule for a trend version ("worth a demo test")
With swap case B: CAGR > 0 in 2001-2012 AND in 2013-2026, AND max drawdown at most 60% of buy-and-hold's max drawdown (2001-2026),
AND CAGR / max drawdown at least as high as buy-and-hold's (2001-2026). All needed. Case A is reported, not used for the verdict.
Buy-and-hold is reported as the benchmark, not judged.

Note after the first run: the swap constant in run.py was 10x too small (-0.75%/yr instead of the planned -7.5%/yr). Fixed to match this plan; no rule changed.
