"""Objective, causal market-structure primitives: pivots, BOS/CHOCH, FVG, displacement.

Anything that needs future bars to be known (a swing pivot needs `k` bars on each side) is
only *reported* at the bar where it becomes confirmable (pivot bar + k). No repainting.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from strategy.indicators import atr


def confirmed_pivots(df: pd.DataFrame, k: int = 3) -> pd.DataFrame:
    """Fractal pivots with k bars each side. Row t carries the pivot that became confirmed at t
    (pivot bar = t-k). Columns: ph_price/ph_idx/ph_time and pl_*, NaN when none confirmed at t."""
    h = df["high"].to_numpy()
    l = df["low"].to_numpy()
    n = len(df)
    ph = np.full(n, np.nan)
    pl = np.full(n, np.nan)
    ph_t = np.full(n, -1)
    pl_t = np.full(n, -1)
    win = 2 * k + 1
    if n >= win:
        hv = np.lib.stride_tricks.sliding_window_view(h, win)
        lv = np.lib.stride_tricks.sliding_window_view(l, win)
        is_h = (hv[:, k] == hv.max(axis=1)) & (hv[:, k] > hv[:, :k].max(axis=1)) & (hv[:, k] >= hv[:, k + 1:].max(axis=1))
        is_l = (lv[:, k] == lv.min(axis=1)) & (lv[:, k] < lv[:, :k].min(axis=1)) & (lv[:, k] <= lv[:, k + 1:].min(axis=1))
        idx = np.arange(win - 1, n)            # confirmation bar index
        ph[idx[is_h]] = hv[is_h, k]
        pl[idx[is_l]] = lv[is_l, k]
        ph_t[idx[is_h]] = idx[is_h] - k
        pl_t[idx[is_l]] = idx[is_l] - k
    return pd.DataFrame({"ph": ph, "ph_bar": ph_t, "pl": pl, "pl_bar": pl_t}, index=df.index)


def last_swings(df: pd.DataFrame, k: int = 3) -> pd.DataFrame:
    """Forward-filled last confirmed swing high/low price and the bar index they occurred on."""
    p = confirmed_pivots(df, k)
    out = pd.DataFrame(index=df.index)
    out["swing_high"] = p["ph"].ffill()
    out["swing_low"] = p["pl"].ffill()
    out["swing_high_bar"] = p["ph_bar"].where(p["ph"].notna()).ffill()
    out["swing_low_bar"] = p["pl_bar"].where(p["pl"].notna()).ffill()
    # previous swings (the one before the latest)
    ph_only = p["ph"].dropna()
    pl_only = p["pl"].dropna()
    out["prev_swing_high"] = ph_only.shift(1).reindex(df.index).ffill()
    out["prev_swing_low"] = pl_only.shift(1).reindex(df.index).ffill()
    return out


def structure_events(df: pd.DataFrame, k: int = 3) -> pd.DataFrame:
    """BOS / CHOCH from confirmed swings (close-based breaks).

    trend state: +1 after a close above the last swing high (while trend up -> BOS up; if
    trend was down -> CHOCH up); -1 symmetrical. Event columns are 1 on the bar where the
    close first breaks the *current* swing level.
    """
    sw = last_swings(df, k)
    c = df["close"].to_numpy()
    sh = sw["swing_high"].to_numpy()
    sl = sw["swing_low"].to_numpy()
    n = len(df)
    trend = np.zeros(n, dtype=int)
    bos_up = np.zeros(n, dtype=bool)
    bos_dn = np.zeros(n, dtype=bool)
    choch_up = np.zeros(n, dtype=bool)
    choch_dn = np.zeros(n, dtype=bool)
    cur = 0
    used_h = np.nan
    used_l = np.nan
    for i in range(n):
        if not np.isnan(sh[i]) and c[i] > sh[i] and sh[i] != used_h:
            (bos_up if cur >= 0 else choch_up)[i] = True
            cur, used_h = 1, sh[i]
        elif not np.isnan(sl[i]) and c[i] < sl[i] and sl[i] != used_l:
            (bos_dn if cur <= 0 else choch_dn)[i] = True
            cur, used_l = -1, sl[i]
        trend[i] = cur
    return pd.DataFrame({"trend": trend, "bos_up": bos_up, "bos_dn": bos_dn,
                         "choch_up": choch_up, "choch_dn": choch_dn}, index=df.index)


def fair_value_gaps(df: pd.DataFrame, atr_n: int = 14, min_gap_atr: float = 0.1,
                    min_disp_body_atr: float = 1.0) -> pd.DataFrame:
    """3-candle FVG, known at the close of the 3rd candle (row t = candle 3).

    Bullish: low[t] > high[t-2];  zone = [high[t-2], low[t]].  The middle candle must be a
    displacement candle: |body| >= min_disp_body_atr * ATR(t-1) in the gap's direction.
    """
    a = atr(df, atr_n).shift(1)
    h, l, o, c = df["high"], df["low"], df["open"], df["close"]
    mid_body = (c.shift(1) - o.shift(1))
    gap_up = l - h.shift(2)
    gap_dn = l.shift(2) - h
    bull = (gap_up > min_gap_atr * a) & (mid_body >= min_disp_body_atr * a)
    bear = (gap_dn > min_gap_atr * a) & (-mid_body >= min_disp_body_atr * a)
    out = pd.DataFrame(index=df.index)
    out["fvg_bull"] = bull.fillna(False)
    out["fvg_bear"] = bear.fillna(False)
    out["fvg_lo"] = np.where(bull, h.shift(2), np.where(bear, h, np.nan))
    out["fvg_hi"] = np.where(bull, l, np.where(bear, l.shift(2), np.nan))
    out["fvg_origin"] = np.where(bull, l.shift(1), np.where(bear, h.shift(1), np.nan))  # displacement-candle extreme
    out["fvg_atr"] = a
    return out
