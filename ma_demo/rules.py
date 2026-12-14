"""Closed-candle moving-average rules.

MA_M1: every EMA 9/21 crossover on an unprocessed closed M1 candle.
        No model-score or support/resistance entry filter. ATR(14) stop distance;
        target is 2R. Cursor/freshness handling lives in tick.py.
MA_M5: EMA 20/50 crossover on the last closed M5 candle, which must close
        before 23:12 server time. Its existing S/R plan remains in tick.py.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
STOP_ATR, HOLD_CANDLES = 1.0, 60
M1_WINDOW, M5_WINDOW = 10000, 2000
M1_NEEDED, M5_NEEDED = 4000, 500
LATE_MINUTE = 23 * 60 + 12


def atr14(d: pd.DataFrame) -> pd.Series:
    pc = d.close.shift(1)
    return pd.concat([d.high - d.low, (d.high - pc).abs(), (d.low - pc).abs()], axis=1).max(axis=1).ewm(alpha=1 / 14, adjust=False).mean()


def averages(d: pd.DataFrame, fast: int, slow: int) -> tuple[pd.Series, pd.Series, np.ndarray]:
    f = d.close.ewm(span=fast, adjust=False).mean()
    s = d.close.ewm(span=slow, adjust=False).mean()
    diff = (f - s).to_numpy()
    prev = np.r_[np.nan, diff[:-1]]
    cross = np.where((diff > 0) & (prev <= 0), 1, np.where((diff < 0) & (prev >= 0), -1, 0))
    return f, s, cross


def decide_m1(d: pd.DataFrame, index: int | None = None) -> dict:
    """Return the EMA 9/21 decision at index (last candle by default)."""
    if len(d) < M1_NEEDED:
        return dict(cross=0, signal=False, why=f"only {len(d)} M1 candles, {M1_NEEDED} are needed")
    d = d.reset_index(drop=True)
    i = len(d) - 1 if index is None else int(index)
    if i < 1 or i >= len(d):
        return dict(cross=0, signal=False, why="candle index is outside the available M1 data")
    side = int(averages(d, 9, 21)[2][i])
    if not side:
        return dict(cross=0, signal=False, why="no EMA 9/21 cross on this closed candle")
    a = float(atr14(d).iat[i])
    close = float(d.close.iat[i])
    return dict(cross=side, signal=bool(a > 0), atr=a, stop_dist=a, close=close,
                sl=close - side * a, tp=close + side * 2.0 * a,
                risk_reward=2.0, why="EMA 9 crossed above EMA 21" if side > 0 else "EMA 9 crossed below EMA 21")


def decide_m5(d: pd.DataFrame) -> dict:
    if len(d) < M5_NEEDED:
        return dict(cross=0, signal=False, why=f"only {len(d)} M5 candles, {M5_NEEDED} are needed")
    d = d.reset_index(drop=True)
    side = int(averages(d, 20, 50)[2][-1])
    if not side:
        return dict(cross=0, signal=False, why="no EMA 20/50 cross on the last candle")
    closes = d.time.iat[-1] + pd.Timedelta(minutes=5)
    minute = closes.hour * 60 + closes.minute
    a = float(atr14(d).iat[-1])
    take = 0 < minute < LATE_MINUTE
    return dict(cross=side, signal=bool(take and a > 0), atr=a, stop_dist=STOP_ATR * a, close=float(d.close.iat[-1]),
                why="cross candle closes before 23:12 server time" if take else "cross candle closes at or after 23:12 server time (or at midnight): skipped")


DECIDE = {"MA_M1": decide_m1, "MA_M5": decide_m5, "MA_S1": decide_m1}
SPANS = {"MA_M1": (9, 21), "MA_M5": (20, 50), "MA_S1": (9, 21)}
