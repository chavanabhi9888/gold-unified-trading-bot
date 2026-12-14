"""The live chart of each bot tab: the strategy's MAIN timeframe, newest closed candles, read fresh on every request. READ-ONLY (never talks to MetaTrader, never writes).
Sources: gold M1 / M5 = the MA bot's own snapshot (written every minute, with its EMA lines and support / resistance); gold M15 / H1 / H4 and BTC H4 = the saved candle files.
The answer has the same shape as the "Next trade" charts, so the page draws it with the same function (tfChart)."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SNAPSHOT = ROOT / "reports" / "status" / "ma_demo_snapshot.json"
# bot id -> (market, timeframe, MA snapshot key or None)
MAIN = {"LB15": ("GOLD", "M15", None), "LIQ5": ("GOLD", "M5", "MA_M5"), "MA1": ("GOLD", "M1", "MA_M1"), "MAS1": ("GOLD", "M1", "MA_S1"), "MA5": ("GOLD", "M5", "MA_M5"), "H4B": ("GOLD", "M5", "MA_M5"),
        "P6": ("GOLD", "M15", None), "P9b": ("GOLD", "M15", None), "CARRY15": ("GOLD", "M15", None), "M15ONCE": ("GOLD", "M15", None), "M30ONCE": ("GOLD", "M30", None),
        "GB4": ("GOLD", "H1", None), "S4": ("GOLD", "H4", None), "H4PB": ("GOLD", "H4", None), "BTC": ("BTCUSD", "H4", None)}
BARS = {"M1": 90, "M5": 100, "M15": 96, "M30": 96, "H1": 90, "H4": 90}
FILES = {"M15": "M15", "M30": "M15", "H1": "H1", "H4": "H4"}
NAMES = {"M1": "1-minute", "M5": "5-minute", "M15": "15-minute", "M30": "30-minute", "H1": "1-hour", "H4": "4-hour"}


def num(x):
    return None if x is None or pd.isna(x) else round(float(x), 2)


def _saved(tf: str, market: str) -> pd.DataFrame:
    """Closed candles from the saved files, with a UTC `utc` column."""
    from gold_unified.timezone import server_to_utc
    if market == "BTCUSD":
        d = pd.read_parquet(ROOT / "data" / "btc_live" / "BTC_H4_utc.parquet")
        d["utc"] = pd.DatetimeIndex(d["time"]).tz_convert("UTC")
    else:
        d = pd.read_parquet(ROOT / "data" / "gold" / (FILES[tf] + ".parquet"))
        d["utc"] = server_to_utc(pd.DatetimeIndex(d["time"]))
    d = d.sort_values("utc").drop_duplicates("utc").reset_index(drop=True)
    if tf == "M30":
        x = d.set_index("utc").resample("30min", label="left", closed="left").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna().reset_index()
        x["tick_volume"] = d.set_index("utc").tick_volume.resample("30min").sum().reindex(x.utc).to_numpy() if "tick_volume" in d else 0
        d = x.iloc[:-1]                                                     # the last half hour may still be forming
    return d


def build(bot: str) -> dict:
    if bot not in MAIN:
        return dict(ok=False, why="This tab has no single main timeframe.")
    market, tf, key = MAIN[bot]
    n = BARS[tf]
    levels, series, source, updated = [], [], "saved candle file", None
    if tf in ("M1", "M5"):
        if market != "GOLD":
            return dict(ok=False, why="No saved 5-minute candles for this market.")
        snap = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
        x = (snap.get("strategies") or {}).get(key)
        if not x:
            return dict(ok=False, why="The MA bot has not saved candles yet.")
        bars = [[b[0], num(b[1]), num(b[2]), num(b[3]), num(b[4]), int(b[5])] for b in x["bars"][-n:]]
        source, updated = "MA bot snapshot (every minute)", snap.get("updated")
        if bot in ("MA1", "MAS1", "MA5"):                                     # the averages that bot trades on
            f, s = x["spans"]
            series = [dict(name=f"EMA {f}", color="a", dash=False, values=[num(v) for v in x["fast"][-n:]]), dict(name=f"EMA {s}", color="b", dash=False, values=[num(v) for v in x["slow"][-n:]])]
            if x.get("support") is not None:
                levels.append(dict(value=num(x["support"]), name="support", kind="buy"))
            if x.get("resistance") is not None:
                levels.append(dict(value=num(x["resistance"]), name="resistance", kind="sell"))
    else:
        d = _saved(tf, market).iloc[-n:]
        vol = d["tick_volume"] if "tick_volume" in d else pd.Series(0, index=d.index)
        bars = [[t.isoformat(), num(r.open), num(r.high), num(r.low), num(r.close), int(v)] for t, r, v in zip(d.utc, d.itertuples(), vol)]
        updated = datetime.fromtimestamp((ROOT / "data" / ("btc_live" if market == "BTCUSD" else "gold") / ("BTC_H4_utc.parquet" if market == "BTCUSD" else FILES[tf] + ".parquet")).stat().st_mtime, timezone.utc).isoformat(timespec="seconds")
    if not bars:
        return dict(ok=False, why="No candles saved yet.")
    if bot == "LIQ5":                                                          # yesterday's high / low (broker day) are what this bot trades
        try:
            from gold_unified.timezone import server_to_utc
            d = pd.read_parquet(ROOT / "data" / "gold" / "M15.parquet")
            day = pd.DatetimeIndex(d["time"]).normalize()
            days = sorted(set(day))
            y = d[day == days[-2]] if len(days) >= 2 else d.iloc[:0]
            if len(y):
                levels += [dict(value=num(y.high.max()), name="yesterday's high", kind="buy"), dict(value=num(y.low.min()), name="yesterday's low", kind="sell")]
        except Exception:
            pass
    if bot == "LB15":                                                          # the owner's own levels are what this bot trades
        import levels as mine
        now_levels = mine.current()
        if now_levels["active"]:
            levels += [dict(value=num(v), name="your level", kind="sell" if v > bars[-1][4] else "buy") for v in now_levels["levels"]]
    return dict(ok=True, bot=bot, market=market, tf=tf, title=f"{market} {NAMES[tf]} candles (live)", bars=bars, series=series, levels=levels, zones=[], forming=False, box=None,
                explain=[f"The main timeframe of this bot is {NAMES[tf]}. Candles are CLOSED candles from {source}; times are IST.",
                         "Dotted lines: the live price (grey); the entry, stop and target of each open trade of this bot; and the lines that decide the next trade (trigger lines, 200 EMA, support and resistance zones), taken from the Next trade panel."],
                source=source, updated=updated)
