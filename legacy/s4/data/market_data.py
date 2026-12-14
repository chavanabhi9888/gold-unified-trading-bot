"""Local historical datastore (parquet) + helpers to load/resample."""
from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

from data.mt5_connector import MT5Connector, TF_MINUTES

log = logging.getLogger(__name__)

STORE = Path(__file__).resolve().parents[1] / "datastore"


def store_path(tf: str, symbol: str = "GOLD") -> Path:
    return STORE / f"{symbol}_{tf}.parquet"


def download_history(conn: MT5Connector, tfs=("D1", "H4", "H1", "M15", "M5", "M1"), max_bars: int = 40_000_000) -> dict:
    """Pull as much history as the terminal will give for each timeframe."""
    STORE.mkdir(exist_ok=True, parents=True)
    out = {}
    for tf in tfs:
        n = 50_000
        df = None
        while n <= max_bars:
            df = conn.get_rates(tf, n)
            if len(df) < n:          # terminal returned everything it has
                break
            n *= 2
        # drop the still-forming last bar - never persist an incomplete candle
        df = df.iloc[:-1].reset_index(drop=True)
        df.to_parquet(store_path(tf, conn.symbol or "GOLD"))
        out[tf] = (len(df), df.time.iloc[0], df.time.iloc[-1])
        log.info("%s: %d bars %s -> %s", tf, *out[tf])
    return out


def load(tf: str, symbol: str = "GOLD") -> pd.DataFrame:
    df = pd.read_parquet(store_path(tf, symbol))
    return df.set_index("time", drop=False)


def resample_ohlc(df: pd.DataFrame, minutes: int, offset_server: bool = True) -> pd.DataFrame:
    """Resample using SERVER-time boundaries (matches broker H4/D1 bars), keep UTC label."""
    d = df.set_index("time_server")
    r = d.resample(f"{minutes}min", label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum", "spread": "max"})
    r = r.dropna(subset=["open"])
    return r


def bar_close_time(df: pd.DataFrame, tf: str) -> pd.Series:
    """UTC timestamp at which each bar is COMPLETE (open time + tf). Core anti-lookahead helper."""
    return df["time"] + pd.Timedelta(minutes=TF_MINUTES[tf])


def load_market_data(since: str = "2013-06-01", until: str | None = None, symbol: str = "GOLD"):
    """Load H1/H4/D1/M15 (+M5) from the local store as a MarketData container (completed bars only)."""
    from strategy.base_strategy import MarketData
    def ld(tf):
        d = load(tf, symbol).reset_index(drop=True)
        d = d[d["time"] >= pd.Timestamp(since, tz="UTC")]
        if until:
            d = d[d["time"] <= pd.Timestamp(until, tz="UTC")]
        return d.reset_index(drop=True)
    # H4/D1 need extra warm-up before `since`
    warm = (pd.Timestamp(since) - pd.Timedelta(days=400)).strftime("%Y-%m-%d")
    def ld_w(tf):
        d = load(tf, symbol).reset_index(drop=True)
        d = d[d["time"] >= pd.Timestamp(warm, tz="UTC")]
        if until:
            d = d[d["time"] <= pd.Timestamp(until, tz="UTC")]
        return d.reset_index(drop=True)
    return MarketData(m15=ld("M15"), h1=ld_w("H1"), h4=ld_w("H4"), d1=ld_w("D1"), m5=None)
