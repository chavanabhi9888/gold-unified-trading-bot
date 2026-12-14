"""
Strategy versions kept in this project (config switches, so each can be re-run exactly):
    python compare_versions.py --until "2026-11-20 13:15" --spread 0.55 --versions P6,P9b --out results/<folder>

P6   S/R + volume engine with: H1 EMA200 trend filter, stop >= 1.5 x ATR(14), take profit = next level capped at 3R, level roles by
     confirmed break, pruned pattern set (bull / bear flag, triple bottom, hammer), entries from H1 levels blocked, and every trade
     agreeing with the daily trend (BUY above / SELL below the D1 EMA200).  This is the LIVE DEFAULT in config.py.
P9b  P6 with two changes: stop >= 2.5 x ATR(14) (MIN_SL_ATR) and the signal candle must close in the favourable half of its range
     (MIN_CLOSE_POS 0.5). Backtest only; the live default stays P6. Note: with MAX_SL = $15 a 2.5 ATR stop blocks trades when
     M15 ATR(14) exceeds about $6.
Earlier versions (A ... P5, P7, P8, P9a, P9c, M5 and multi-timeframe research versions) were removed from this project on request.
"""
_P6 = dict(TREND_FILTER=True, MIN_SL_ATR=1.5, MAX_TARGET_R=3.0, ROLE_BY_BREAK=True,
           PATTERNS_ENABLED=True, CANDLE_PATTERNS_ENABLED=True,
           PATTERNS_ACTIVE=["BULL_FLAG", "BEAR_FLAG", "TRIPLE_BOTTOM"],
           CANDLE_ACTIVE=["HAMMER"], BLOCK_ENTRY_TFS=["H1"], HTF_FILTER=True)
VERSIONS = {
    "P6": dict(_P6),
    "P9b": {**_P6, "MIN_SL_ATR": 2.5, "MIN_CLOSE_POS": 0.5},
}
VERSIONS = {k: {"MIN_CLOSE_POS": 0, **cfg} for k, cfg in VERSIONS.items()}
NAMES = {
    "P6": "S/R + volume, H1 trend, 1.5 ATR stop, 3R cap, H1 entries blocked, daily-trend agreement (live default)",
    "P9b": "P6 + stop >= 2.5 ATR + signal candle closes in its favourable half",
}
