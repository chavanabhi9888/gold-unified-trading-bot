# Daily range breakout with volume and room check (owner's idea, 11 Dec 2026)

Written BEFORE the first run. Nothing is tuned after seeing results. Research only: no order, no change to any bot.

## Data
- 2015-2022: GOLD M1 history (research/ma_learn_m1, server time, tick volume, recorded spread), made into M15 candles.
- Recent: the last ~12,000 M15 candles of GOLD from the Standard terminal (about 6 months), with tick volume. Spread fixed at 0.26.

## Daily levels (from the previous SERVER day: high H, low L, close C)
P = (H+L+C)/3, R1 = 2P-L, S1 = 2P-H, R2 = P+(H-L), S2 = P-(H-L). PDH = H, PDL = L.
The level set used for "room" and targets: P, R1, R2, S1, S2, PDH, PDL.

## Two ranges (the owner asked for both)
- **PIVOT**: BUY trigger R1, SELL trigger S1.
- **PDHL**: BUY trigger PDH, SELL trigger PDL.

## Entry
- An M15 candle CLOSES beyond the trigger while the candle before closed on the other side. The first one per day and direction only.
- The candle closes between 01:00 and 22:00 server time. Entry at the next candle's open.
- **Volume (V versions):** the breakout candle's tick volume is above 1.5 x the average of the 20 candles before it.
- **Room:** the nearest level beyond the fill in the trade's direction must be at least 2 x the stop distance away. If there is no level beyond, room is fine.

## Stop, target, exit
- Stop distance = the smaller of (fill to the far side of the breakout candle) and 1.5 x ATR(14) of M15, but never less than 0.5 x ATR (a safety floor so a tiny candle cannot give a stop smaller than the spread).
- Target = the nearest level beyond the fill (at least 2R away because of the room rule); if there is none, 3R.
- Stop checked before target inside a candle. Flat at the close of the 23:45 server candle (before the daily rollover). No trailing.
- Costs: spread (recorded in 2015-2022, 0.26 in the recent months) plus 0.10 slippage at entry and at a stop. 0.01 lot ($1 per $1 move).

## Versions
| Version | Range | Volume | Room |
|---|---|---|---|
| PIVOT + volume + room (owner's idea) | R1/S1 | yes | yes |
| PIVOT + room | R1/S1 | no | yes |
| PDHL + volume + room (owner's idea) | PDH/PDL | yes | yes |
| PDHL + room | PDH/PDL | no | yes |
| Reference: PIVOT plain | R1/S1 | no | no |
| Reference: PDHL plain | PDH/PDL | no | no |

## Pass rule (fixed now)
A version WORKS only if all of these hold:
1. Net $ above 0 over 2015-2022 after costs.
2. Profit factor at least 1.15 over 2015-2022.
3. Positive in at least 6 of the 8 years.
4. At least 200 trades in 2015-2022.
5. Net $ above 0 in the recent months too.

**Volume HELPS** only if the volume version beats its twin without volume on both net $ and profit factor, in 2015-2022 AND in the recent months.
If nothing works, the idea is NOT BETTER and nothing is built.
