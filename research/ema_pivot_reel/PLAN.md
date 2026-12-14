# Reel strategy: M5 EMA 22/55 crossover, London box, pivot targets. XAUUSD 0.01 lot (written 29 Nov 2026, before any result)

## Permission
29 Nov 2026: offered "test on 2015-2022" or "allow one test of this EMA 22/55 strategy on 2023-2026 too", the owner wrote **"test on both 2015-2026"**. One test of this strategy. The earlier stop on other scalping versions on 2023-2026 stays.

## Source
The reel's speech (given by the owner in Marathi) and two screenshots (TradingView, OANDA XAUUSD M5, Friday 14 Feb 2025). The owner: the pencil lines are entry, the line above is the stop, the next line is the target (a SELL).

## What was checked on that ONE day, to define rules only (no trade result computed)
- Daily Traditional pivots from XM data (previous server day): R1 2938.31, P 2919.38, S1 2909.28. Their gaps (18.93 : 10.10 = 1.87) match the screenshot's three orange lines (294 : 156 pixels = 1.88).
- The London box matches 07:00-16:00 UTC.
- The EMA 22/55 SELL cross candle closes at 11:55-12:00 UTC (the candle opening 11:55) at 2930.96; the averages are about 2934.4. Both pencil lines sit near 2933.8-2934.3, about $0.50 apart, above the price at which the cross was confirmed.

## Rules (BUY shown by mirroring SELL)
- M5 candles. EMA 22 and EMA 55, `adjust=False`. SELL: EMA22 closes below EMA55 having been at or above it on the previous candle; BUY mirrors.
- **Time:** the cross candle must close after 07:00 and no later than 16:00 UTC.
- **Entry:** open of the next M1 candle (SELL at Bid, BUY at Ask).
- **Pivots:** Traditional, from the previous trading day of the broker server (at least 600 one-minute candles): P, R1-R3, S1-S3.
- **Target:** the next pivot level beyond the entry's chart (Bid) price in the trade direction. No minimum distance is added. No level beyond: no trade. A SELL target is reached when the Ask touches it, a BUY target when the Bid does.
- **Stop, three versions, all reported:**
  - **S-cross (MAIN, matches where the upper pencil line sits):** at the crossover level = the far EMA at the cross candle's close (SELL: the higher of the two). On the chart (Bid) price; a SELL stop is tested on the Ask at level + that candle's spread.
  - **S-pencil (the drawn gap taken literally):** $0.50 against the entry's Bid price (SELL tested on the Ask at that level + spread).
  - **S-swing:** the highest high (SELL) of the last 10 M5 candles up to the cross candle.
  A trade whose stop is already reached at entry is skipped.
- **Second target version (information):** S-cross with the SECOND pivot level beyond entry (the screenshot also marks the line below the first target).
- **Other exits:** the opposite crossover (next M1 open after it closes), or the end of the London window (16:00 UTC). Stop first when one M1 candle holds both. A gap past the stop fills at the open.
- One trade at a time. 0.01 lot = 1 ounce. No news filter.

## Costs
Main: recorded spread of each candle + $0.10 slippage at entry, stop and timed or cross exits (none at the target). Cheaper: fixed $0.26 spread, no slippage. No costs: information only. Commission $0; no swap (flat by 16:00 UTC).

## Data
XM Standard GOLD M1, 1 Jan 2015 to 24 Nov 2026 (2014 warms up). Reported for 2015-2022, 2023-2026 and all years together. The owner's screenshot day lies inside the data. Both periods were used by many earlier studies; this is not forward proof.

## Pass rule (MAIN version, main costs, fixed now)
PASS only if all: net above $0 in 2015-2022 AND in 2023-2026; profit factor at least 1.20 over all years; at least 9 of 12 calendar years positive; net over all years above $0 without the 10 best trades; at least 300 trades. Otherwise FAIL (INCONCLUSIVE if under 300 trades). The other versions are information and cannot replace the main one after seeing results.
