# Bollinger Bands reel (owner, 11 Dec 2026): written BEFORE any result. Research only, nothing live changes.

The reel's claims:
1. A squeeze (very narrow bands) means a big move is coming, but not its direction.
2. Breakout direction = the side where a candle CLOSES outside the band with RISING volume.
3. In a strong trend price walks along the outer band; do not sell the upper band. The MIDDLE line is support: buy the pullback there.
4. In a sideways market the upper band is a sell zone, the lower band a buy zone.

The reel gives no timeframe, stop or target. Fixed here (not tuned later):

## Common
- Bollinger(20, 2) on closes: MID = 20-candle simple average, UP/LO = MID +/- 2 standard deviations (population).
- Bandwidth BW = (UP - LO) / MID. ATR = 14-candle Wilder ATR.
- Main timeframe M15; M5 reported as a check (same rules, same candle counts).
- Volume = tick volume. "Rising volume" = the candle's volume > its 20-candle average.
- Squeeze = BW at its lowest of the last 120 candles (the classic "bandwidth at a long low").
- Entry at the open of the next candle. Costs: spread 0.26 per trade + 0.10 slippage on entry and on stop exits. 0.01 lot ($1 per $1).
- Signals only from candles opening 01:00-22:00 server; anything open is closed at the last candle of the server day. One trade at a time per version.

## Part 1 (fact check of claim 1, no trading)
For every M15 candle: the range of the NEXT 16 candles (4 hours: highest high - lowest low) divided by the median ATR of the previous 100 candles.
Compare: candles in a squeeze vs all candles. Claim 1 holds if the squeeze average is clearly higher (ratio squeeze / all >= 1.10 in 2015-19 AND 2020-22).
Also reported: share of squeezes followed by a move of at least 2 x median ATR from the squeeze close within 16 candles, up vs down (is it 50/50?).

## Part 2: three trading versions
- S (squeeze breakout, claims 1+2): a squeeze happened within the last 10 candles; this candle CLOSES above UP with volume above average -> BUY (below LO -> SELL).
  Stop = MID of the signal candle - 0.1 ATR (BUY; mirror for SELL). No fixed target. Exit when a candle CLOSES below MID (BUY; mirror), at the next open; or at the stop; or day end.
- T (trend pullback to the middle line, claim 3): uptrend = at least 2 closes above UP in the last 10 candles AND MID higher than 5 candles ago.
  Signal: this candle's low touched MID (low <= MID) and it closed above MID -> BUY. Stop = LO of the signal candle. Target = UP of the signal candle + (UP - MID), i.e. the upper band plus one band half-width.
  Exits: stop, target or day end only. Mirror for SELL (2 closes below LO, MID lower than 5 candles ago, high touched MID and closed below it).
- R (sideways fade, claim 4): sideways = |MID - MID 10 candles ago| < 0.5 ATR AND no squeeze in the last 10 candles.
  Signal: the candle's high reached UP and it closed back below UP -> SELL. Stop = candle high + 0.5 ATR. Target = MID of the signal candle. Mirror for BUY at LO.

## Data
- 2015-2022: XM M1 (research/ma_learn_m1 learn.load(), has tick volume) -> M15 and M5. 2015-19 and 2020-22 reported separately.
- Recent: work/vwap_recent_m1.parquet (XM Global M1 with tick volume, 1 Sep - 11 Dec 2026) -> M15 and M5.

## Pass rule (each version, M15)
Net > 0 in 2015-22, profit factor >= 1.15, at least 6 of 8 years positive, at least 200 trades, and recent net > 0. All five needed. M5 does not decide.

Note after the first run: a crash fix only (a column called "squeeze" clashed with a pandas name; renamed "sq"). No rule changed.
