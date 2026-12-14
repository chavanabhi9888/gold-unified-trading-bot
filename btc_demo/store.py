"""BTCUSD H4 candle store for the frozen S4 (UTC frame in the layout of data/s4store). Seeded once from data/btc (research download), then extended read-only from the Standard terminal.
Only CLOSED bars are stored. The caller holds work/mt5.lock while the terminal is used."""
from __future__ import annotations

import pandas as pd

from gold_unified import atomic

from . import FEED_SYMBOL, ROOT, STORE, STORE_DIR

COLS = ["time", "time_server", "open", "high", "low", "close", "volume", "spread", "real_volume"]


def _to_frame(rates_df: pd.DataFrame) -> pd.DataFrame:
    """rates_df: columns time (server wall-clock, naive), open, high, low, close, tick_volume, spread, real_volume."""
    import sys
    sys.path.insert(0, str(ROOT))
    from gold_unified.timezone import server_to_utc
    d = rates_df.copy()
    d["time_server"] = d["time"]
    d["time"] = server_to_utc(pd.DatetimeIndex(d["time_server"]))
    return d.rename(columns={"tick_volume": "volume"})[COLS]


def seed_if_missing() -> bool:
    if STORE.exists():
        return False
    STORE_DIR.mkdir(parents=True, exist_ok=True)
    src = pd.read_parquet(ROOT / "data" / "btc" / "BTCUSD_H4.parquet")
    src = src[src["time"] >= pd.Timestamp("2017-04-01")].sort_values("time").drop_duplicates("time").reset_index(drop=True)
    atomic.to_parquet(_to_frame(src), STORE)
    return True


def update_from_terminal(mt5, count: int = 80) -> dict:
    """Append the closed H4 bars that are newer than the store's last bar. The forming bar is never stored."""
    seed_if_missing()
    mt5.symbol_select(FEED_SYMBOL, True)
    now = pd.Timestamp(mt5.symbol_info_tick(FEED_SYMBOL).time, unit="s")           # server wall-clock
    r = mt5.copy_rates_from_pos(FEED_SYMBOL, mt5.TIMEFRAME_H4, 0, count)           # noqa: bar-limit (a short live top-up, not a data window)
    if r is None or len(r) == 0:
        raise RuntimeError(f"no {FEED_SYMBOL} H4 data: {mt5.last_error()}")
    new = pd.DataFrame(r)
    new["time"] = pd.to_datetime(new["time"], unit="s")
    new = new[new["time"] + pd.Timedelta(minutes=240) <= now].reset_index(drop=True)          # closed bars only
    old = atomic.read_parquet(STORE)
    last_server = old["time_server"].iloc[-1]
    add = new[new["time"] > last_server]
    if len(add):
        atomic.to_parquet(pd.concat([old, _to_frame(add[["time", "open", "high", "low", "close", "tick_volume", "spread", "real_volume"]])], ignore_index=True), STORE)
    gap = bool(len(add) and (add["time"].iloc[0] - last_server) > pd.Timedelta(hours=4))               # a missing H4 bar between the store and the new bars (logged by the caller)
    return dict(added=len(add), gap=gap, last_server=str(atomic.read_parquet(STORE)["time_server"].iloc[-1]))
