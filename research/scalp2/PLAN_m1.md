# SCALP2-M1: 1-minute patterns that give $2 within two candles (written 28 Nov 2026, before any result)

Owner's request: find 1-minute candle patterns that give a fixed $2 profit within the entry candle and the next one, BUY and SELL, with a spread of $0.50 to $1.00 (so gold must move about $2.50 to $3.00). Research only.

## Data and split
GOLD M1 (Standard terminal), 21 Nov 2021 to 24 Nov 2026. Discovery: 2021-11-21 to 2024-12-31. Holdout: 2025-01-01 onwards. Same as `PLAN.md`.

## Trade
- Signal at the close of a 1-minute candle. Entry at the open of the next candle (the "entry candle").
- Target: +$2.00 after the spread. It must be reached in the entry candle or the next candle. Otherwise the trade closes at the second candle's close.
- Both candles must directly follow the signal candle (no missing minute).
- Stop: $2, $3, or none (only the two-candle time exit).
- Spread: fixed $0.50 and fixed $1.00. No extra slippage (so real results would be no better).
- If one candle holds both target and stop, the stop counts. A gap beyond the stop fills at the open.
- One trade at a time.

## Named patterns (each traded in its direction = "follow", and against it = "fade")
ATR = average true range of the 14 candles before the signal candle (Wilder). "Up" pattern shown; "down" is the mirror.
1. Big body: green, body at least 2 x ATR.
2. Volume spike: green, tick volume at least 3 x the average of the 20 before, body at least 1 x ATR.
3. Three in a row: three green candles, each close higher, together at least 2 x ATR.
4. Engulfing: green body covers the previous red body, body at least 1 x ATR.
5. Long wick (hammer): lower wick at least 2.5 x body and 60% of the range, range at least 1.5 x ATR. "Up" = lower wick.
6. Breakout: first close above the highest high of the 20 candles before, volume at least 1.5 x the average.
7. Inside-bar break: previous candle inside the one before it, this one closes above that outer candle's high.

Size filter on the signal candle's range (high - low): any, at least $2, at least $3. 7 patterns x follow/fade x 3 sizes = 42 pattern versions.

## Computer search ("any pattern")
A logistic regression (plain numpy) on facts known at the signal candle's close: body, wicks and range of the last 5 candles (in ATR and in dollars), volume against its average, distance from the 20 and 100 candle averages, position in the last 60 candles' range, ATR in dollars, and the hour. One model for BUY and one for SELL, each predicting "the $2 target (spread $0.50, stop $3) is reached in two candles". Fitted on discovery only. The signal threshold is the probability that marks the top 0.05%, 0.2% or 1% of DISCOVERY candles.

## Choice and pass rule
- Candidates: 42 pattern versions x 3 stops, plus 3 thresholds x 3 stops for the computer search. All judged at spread $0.50 (the easier case).
- A candidate is KEPT on discovery when it has at least 200 trades and an average above $0.
- A kept candidate is CONFIRMED only if on the holdout: at least 100 trades, average above $0, lower bound of the 95% month-bootstrap range above $0, AND average above $0 at spread $1.00.
- Many versions are tried, so a few can look good by luck; the holdout is the check. Holdout results of candidates that were not kept cannot be used to choose.

## Also reported (facts, not strategies)
How often gold moves $2.50 and $3.00 from an entry candle's open within two candles, per year.
