"""Two dashboard extras, run after the trade charts (owner's request, 4 Dec 2026). READ-ONLY toward the bots: no order, no ledger write.

1. reports/trade_charts/highest.json : for every demo trade, the highest profit it showed while open (from 1-minute candles of the trading account; the first and last candle can include
   prices from just before the entry / after the exit, so it is approximate).
2. reports/trade_charts/MISSED/*.png : one chart per missed signal, on that strategy's own timeframe."""
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(ROOT), str(HERE)]
import server as S  # noqa: E402

HIGHEST = S.IMAGE_ROOT / "highest.json"
MISSED_DIR = S.IMAGE_ROOT / "MISSED"
SERVER_TZ = ZoneInfo("Europe/Athens")
STD_TERMINAL = "C:/Program Files/XMTrading MT5/terminal64.exe"            # price data (missed signals)
DEMO_TERMINAL = "C:/Program Files/XM Global MT5/terminal64.exe"           # the account the demo trades are on
DEMO_SYMBOL = {"GOLD": "GOLD.i#", "BTCUSD": "BTCUSD#"}
UNIT = {"GOLD": 100.0, "BTCUSD": 1.0}                                     # USD per 1.00 price move per lot, when the record has none
TF = {"MA 1m": 1, "MA 5m": 5, "P6": 15, "P9b": 15, "GB4-C": 60, "S4": 240, "S4 BTC": 240, "h4b BTC": 5, "h4b": 5, "h4pb": 240}


def as_server(iso: str) -> datetime:
    """An ISO time with offset -> the broker's wall clock, labelled UTC (how the MT5 range functions want it)."""
    return datetime.fromisoformat(iso).astimezone(SERVER_TZ).replace(tzinfo=timezone.utc)


def best_move(side: int, entry: float, exit_: float | None, candles: pd.DataFrame, point: float) -> float:
    """Largest move in the trade's favour (price units, never below 0). A SELL leaves at the Ask: low + that candle's spread."""
    best = 0.0
    if len(candles):
        best = float((candles.high - entry).max()) if side > 0 else float((entry - (candles.low + candles.spread * point)).max())
    if exit_ is not None:
        best = max(best, side * (exit_ - entry))
    return max(best, 0.0)


def safe_name(key: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]", "_", key)


def update_highest(mt5, trades: list, saved: dict) -> int:
    n = 0
    point = {}
    for t in trades:
        done = saved.get(t["id"])
        if (done and done.get("final")) or t.get("entry") is None or not t.get("open"):
            continue
        symbol = DEMO_SYMBOL.get(t["market"])
        if not symbol:
            continue
        if symbol not in point:
            mt5.symbol_select(symbol, True)
            info = mt5.symbol_info(symbol)
            point[symbol] = info.point if info else 0.01
        start = as_server(t["open"]).replace(second=0, microsecond=0)
        end = as_server(t["close"]) if t.get("close") else as_server(datetime.now(timezone.utc).isoformat())
        rates = mt5.copy_rates_range(symbol, mt5.TIMEFRAME_M1, start, end)
        if rates is None or len(rates) == 0:
            continue
        side = 1 if t["side"] == "BUY" else -1
        move = best_move(side, t["entry"], t.get("exit"), pd.DataFrame(rates), point[symbol])
        ex = t.get("extra") or {}
        usd = move * (ex.get("usd_per_unit") or UNIT[t["market"]]) * (t.get("lots") or 0.01)
        saved[t["id"]] = dict(usd=round(usd, 2), price=round(t["entry"] + side * move, 2), final=t["status"] == "closed")
        n += 1
    return n


def draw_missed(mt5, rows: list, charts) -> int:
    codes = {1: mt5.TIMEFRAME_M1, 5: mt5.TIMEFRAME_M5, 15: mt5.TIMEFRAME_M15, 60: mt5.TIMEFRAME_H1, 240: mt5.TIMEFRAME_H4}
    n = 0
    for r in rows:
        tf = TF.get(r["strategy"])
        png = MISSED_DIR / f"{safe_name(r['key'])}.png"
        if not tf or not r.get("at") or (png.exists() and r["state"] not in ("open", "waiting")):
            continue
        at = as_server(r["at"])
        step = pd.Timedelta(minutes=tf)
        end = (as_server(r["exit"]) + 25 * step) if r.get("exit") else at + 90 * step
        symbol = "BTCUSD" if r["market"] == "BTCUSD" else "GOLD"
        mt5.symbol_select(symbol, True)
        rates = mt5.copy_rates_range(symbol, codes[tf], at - 60 * step, end)
        if rates is None or len(rates) < 5:
            continue
        d = pd.DataFrame(rates)
        server_t = pd.to_datetime(d["time"], unit="s")
        d["t"] = server_t.dt.tz_localize(SERVER_TZ, ambiguous="NaT", nonexistent="NaT").dt.tz_convert("UTC").dt.tz_localize(None)
        d = d.dropna(subset=["t"]).reset_index(drop=True)
        trade = dict(side=r["side"], entry=r["entry"], sl=r["sl"], tp=r["tp"], exit=None, open=r["at"], close=r.get("exit"), src="demo", status=r["state"] if r["state"] != "none" else "missed",
                     strategy=f"MISSED {r['strategy']}", market=r["market"], r=None, pnl=r["pnl"])
        MISSED_DIR.mkdir(parents=True, exist_ok=True)
        png.write_bytes(charts.render(trade, d, tf, None))
        n += 1
    return n


def main() -> dict:
    import MetaTrader5 as mt5
    import charts
    from gold_unified.lock import FileLock
    try:
        saved = json.loads(HIGHEST.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        saved = {}
    trades, rows = S.demo_trades("ALL") + S.demo_trades("CRYPTO"), S.missed()["rows"]
    out = dict(highest=0, missed_charts=0)
    with FileLock(ROOT / "work" / "mt5.lock", wait_s=20, ttl_s=200):
        if mt5.initialize(path=DEMO_TERMINAL, timeout=15000):
            try:
                out["highest"] = update_highest(mt5, trades, saved)
            finally:
                mt5.shutdown()
        if mt5.initialize(path=STD_TERMINAL, timeout=15000):
            try:
                out["missed_charts"] = draw_missed(mt5, rows, charts)
            finally:
                mt5.shutdown()
    HIGHEST.parent.mkdir(parents=True, exist_ok=True)
    HIGHEST.write_text(json.dumps(saved), encoding="utf-8")
    return out


if __name__ == "__main__":
    print(main())
