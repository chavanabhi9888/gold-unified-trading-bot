# h4b: room check and break-and-retest (owner's request, 11 Dec 2026)

Written BEFORE the first run. Nothing is tuned after seeing results.

## Why
On 10 Dec 2026 both h4b trades hit their stop. The SELL (13:40 IST, 3759.41) was $6 above the owner's 3753 support.
The BUY (17:05 IST, 3786.27) was under the owner's 3800 resistance, with a fresh rejection at 3790.
The owner asked whether h4b should wait for a break and a confirmation.

## Data
- M5 candles of GOLD from the Standard terminal (the feed h4b reads live): the most recent ~30,000 candles, about 5 months.
  The first 3 days are warm-up only.
- The owner's own levels cover only about 10 days, so stand-in levels are used. Each server day has:
  the previous day's high, the previous day's low, and the classic daily pivots P, R1, S1, R2, S2 from the previous day.

## Base = A (today's live rules)
- Ranges: London 07:00-08:00 UTC and New York 13:30-14:30 UTC.
- Long hours: London breakouts until 13:30 UTC, New York until 16:00 New York time.
- Signal: the first M5 close outside the range, once per session and direction. Entry at the next candle's open.
- Stop: 2 x ATR(14) of M5 (R). Target: 3R from the fill.
- Trail: after a candle closes with the best price at least +1R, the stop goes to best - 0.35R (never back) and the target to best + 2R (never nearer).
- Exits: stop or target (stop checked first inside a candle). Flat at 23:55 server time. Out after 96 candles. No entry after 23:30 server time.
- Costs: 0.26 spread plus 0.10 slippage at the entry and at a stop. 0.01 lot ($1 per $1 move).

## Versions
- **B. Room check.** A, but skip the trade when any stand-in level lies between the fill and $10 in the trade's direction.
- **C. Retest.** After the breakout candle, wait up to 24 candles (2 hours) and only inside the same breakout hours.
  Enter at the next open after a candle that touches the range edge (BUY: low <= range high; SELL: high >= range low),
  then closes beyond it in the breakout direction with a body in that direction.
  Cancelled if a candle closes on the opposite side of the range first. Stop is 2 x ATR at the retest candle. Same trail and exits.
- **D. B + C.** The retest entry, plus the room check at that fill.

## Pass rule (fixed now)
A version is BETTER than A only if all of these hold:
1. Its net $ is higher than A's over the whole period.
2. Its net $ is higher than A's in BOTH halves of the period (split by trade date at the middle day).
3. Its profit factor is higher than A's.
4. It has at least 30 trades.

Otherwise it is NOT BETTER. If several pass, the one with the higher whole-period net wins.
Results are a backtest with stand-in levels, not the owner's levels. Nothing goes live without the owner's approval.
