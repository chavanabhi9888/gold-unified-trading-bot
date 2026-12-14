"""Closed candles of the Standard terminal (read-only), for settling the native forward_h4b / forward_h4pb shadow signals.
Usage: python native_candles.py M5|H4 N --out file.json     (the caller holds work/mt5.lock; nothing is ever sent to the broker)
Output: {"tf", "point", "server_now", "candles": [[time_server_iso, open, high, low, close, spread_points, tick_volume], ...]}  closed candles only, oldest first."""
import json
import sys
from pathlib import Path

import pandas as pd

STD_TERMINAL = "C:/Program Files/XMTrading MT5/terminal64.exe"
SYMBOL = "GOLD"
MINUTES = {"M5": 5, "H4": 240}


def main():
    tf, n, out = sys.argv[1], int(sys.argv[2]), Path(sys.argv[sys.argv.index("--out") + 1])
    import MetaTrader5 as mt5
    if not mt5.initialize(path=STD_TERMINAL, timeout=30000):
        raise SystemExit(f"terminal not reachable: {mt5.last_error()}")
    try:
        mt5.symbol_select(SYMBOL, True)
        now = pd.Timestamp(mt5.symbol_info_tick(SYMBOL).time, unit="s")
        point = float(mt5.symbol_info(SYMBOL).point)
        r = mt5.copy_rates_from_pos(SYMBOL, getattr(mt5, f"TIMEFRAME_{tf}"), 0, n)       # noqa: bar-limit (settlement window, fixed by the caller)
        if r is None or len(r) == 0:
            raise SystemExit(f"no {tf} data: {mt5.last_error()}")
        d = pd.DataFrame(r)
        d["time"] = pd.to_datetime(d["time"], unit="s")
        d = d[d["time"] + pd.Timedelta(minutes=MINUTES[tf]) <= now]                          # closed candles only
        rows = [[str(t), float(o), float(h), float(low), float(c), int(s), int(v)] for t, o, h, low, c, s, v in zip(d["time"], d["open"], d["high"], d["low"], d["close"], d["spread"], d["tick_volume"])]
        out.write_text(json.dumps(dict(tf=tf, point=point, server_now=str(now), candles=rows)), encoding="utf-8")
    finally:
        mt5.shutdown()


if __name__ == "__main__":
    main()
