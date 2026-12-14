"""h4b TRAILING BREAKOUT on BTCUSD (owner, 4 Dec 2026, demo only): the SAME entry rules as the gold h4b demo, by calling its function (adapters/h4b_trail_live_adapter.candidates).
Weekdays only (UTC), as the gold market has no weekend. NOT proven: it lost in the 2018-2026 test on BTC (reports/btc/H4B.md).
Read-only: closed M5 candles of BTCUSD from the Standard terminal, no order. The caller holds work/mt5.lock.  Usage: python h4b_btc_adapter.py signals [--lookback N] --out y.json"""
import json
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "adapters"))
import h4b_adapter as A  # noqa: E402  (frozen glue: terminal path, window size, JSON helper)
import h4b_trail_live_adapter as H  # noqa: E402

SYMBOL, SERVER_TZ = "BTCUSD", ZoneInfo("Europe/Athens")


def weekday(bar_time: str) -> bool:
    return pd.Timestamp(bar_time).tz_localize(SERVER_TZ, ambiguous=True, nonexistent="shift_forward").tz_convert("UTC").weekday() < 5


def candidates(m5: pd.DataFrame, lookback: int = 1) -> list:
    return [c for c in H.candidates(m5, lookback) if weekday(c["bar_time"])]


def live_m5(bars: int):
    import MetaTrader5 as mt5
    if not mt5.initialize(path=A.STD_TERMINAL, timeout=30000):
        raise SystemExit(f"terminal not reachable: {mt5.last_error()}")
    try:
        mt5.symbol_select(SYMBOL, True)
        now = pd.Timestamp(mt5.symbol_info_tick(SYMBOL).time, unit="s")
        r = mt5.copy_rates_from_pos(SYMBOL, mt5.TIMEFRAME_M5, 0, bars)          # noqa: bar-limit (the same window the gold h4b uses)
        if r is None or len(r) < 500:
            raise SystemExit(f"no M5 data: {mt5.last_error()}")
    finally:
        mt5.shutdown()
    d = pd.DataFrame(r)
    d["time"] = pd.to_datetime(d["time"], unit="s")
    return d[d["time"] + pd.Timedelta(minutes=5) <= now].reset_index(drop=True), str(now)      # closed candles only


def main():
    a = sys.argv[1:]
    arg = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    if a[0] != "signals":
        raise SystemExit("unknown mode")
    lookback = int(arg("--lookback", 1))
    m5, now = live_m5(max(A.M5_BARS, lookback + 600))
    res = dict(mode="signals", server_now=now, last_closed_bar=str(m5["time"].iloc[-1]), bars=len(m5), candidates=candidates(m5, lookback))
    Path(arg("--out")).write_text(json.dumps(res, default=A.js), encoding="utf-8")


if __name__ == "__main__":
    main()
