"""Causal indicators. Every value at row t uses only rows <= t."""
from __future__ import annotations

import numpy as np
import pandas as pd


def ema(s: pd.Series, n: int) -> pd.Series:
    return s.ewm(span=n, adjust=False, min_periods=n).mean()


def true_range(df: pd.DataFrame) -> pd.Series:
    pc = df["close"].shift(1)
    return pd.concat([df["high"] - df["low"], (df["high"] - pc).abs(), (df["low"] - pc).abs()], axis=1).max(axis=1)


def atr(df: pd.DataFrame, n: int = 14) -> pd.Series:
    """Wilder ATR."""
    return true_range(df).ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()


def rolling_high(s: pd.Series, n: int) -> pd.Series:
    return s.rolling(n, min_periods=n).max()


def rolling_low(s: pd.Series, n: int) -> pd.Series:
    return s.rolling(n, min_periods=n).min()


def percentile_rank(s: pd.Series, window: int) -> pd.Series:
    """Rank of the latest value inside the trailing window (0..1), causal."""
    return s.rolling(window, min_periods=window // 2).apply(lambda x: (x[:-1] < x[-1]).mean(), raw=True)


def bar_close_time(df: pd.DataFrame, minutes: int) -> pd.Series:
    return df["time"] + pd.Timedelta(minutes=minutes)


def asof_htf(base_close_times: pd.Series | pd.DatetimeIndex, htf: pd.DataFrame, htf_minutes: int,
             cols: list[str]) -> pd.DataFrame:
    """For each base timestamp T (the moment information is used), return the latest HTF row
    whose bar had CLOSED at or before T. This is the central anti-lookahead primitive.

    `htf` needs a 'time' column (bar OPEN time, UTC) plus the requested columns.
    """
    h = htf[["time"] + cols].copy()
    h["avail"] = h["time"] + pd.Timedelta(minutes=htf_minutes)
    h = h.sort_values("avail")
    left = pd.DataFrame({"T": pd.DatetimeIndex(base_close_times)})
    left["_ord"] = np.arange(len(left))
    left = left.sort_values("T")
    m = pd.merge_asof(left, h.drop(columns=["time"]), left_on="T", right_on="avail", direction="backward")
    m = m.sort_values("_ord")
    return m[cols].reset_index(drop=True)
