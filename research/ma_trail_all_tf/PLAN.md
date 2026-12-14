# Best stop-trailing pattern per timeframe (owner, 4 Dec 2026). Written before running.
Data: GOLD M1 2015-2022, resampled to M5, M15, M30, H1, H4. No 2023+ data.
Entry (fixed): every EMA cross at the next candle open, one trade at a time. M1 EMA 9/21, others EMA 20/50.
M1 held up to 60 candles; others up to 240 candles and closed at the opposite cross.
Grid (272 per timeframe): first stop 1.5 / 2 / 3 / 4 ATR; target none / 1R / 2R / 3R; trailing none, or after 0.5R or 1R move the stop to +0.1R and then:
nothing, 1 / 2 / 3 ATR behind the best, 0.25 ATR beyond EMA21, beyond the 5 or 10 candle low/high, or the v1.4 LINE/TREND switching.
Stop checked before target inside a candle; stop moves only at candle close, never loosens. Cost: $0.27 spread against today's ATR (M1 $1.8, other timeframes in the historical ratio). No swap.
Choose on 2015-2019 only: (a) highest average per trade, (b) highest win %. Then report 2020-2022.
PASS: choice (a) positive in 2015-2019 AND 2020-2022, and positive in at least 6 of 8 years. Otherwise no pattern is proven.
