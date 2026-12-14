"""Causal indicator library (value at bar i uses bars <= i only). numpy/pandas only (no TA-Lib dependency)."""
import numpy as np
import pandas as pd


def ema(x, n):
    return pd.Series(x).ewm(span=n, adjust=False).mean().to_numpy()


def sma(x, n):
    return pd.Series(x).rolling(n).mean().to_numpy()


def stdev(x, n):
    return pd.Series(x).rolling(n).std(ddof=0).to_numpy()


def true_range(h, l, c):
    pc = np.r_[c[0], c[:-1]]
    return np.maximum(h - l, np.maximum(abs(h - pc), abs(l - pc)))


def atr(h, l, c, n=14):
    return pd.Series(true_range(h, l, c)).ewm(alpha=1 / n, adjust=False).mean().to_numpy()


def rsi(c, n=14):
    d = np.diff(c, prepend=c[0])
    up = pd.Series(np.where(d > 0, d, 0.0)).ewm(alpha=1 / n, adjust=False).mean()
    dn = pd.Series(np.where(d < 0, -d, 0.0)).ewm(alpha=1 / n, adjust=False).mean()
    out = 100 - 100 / (1 + up / dn.replace(0, np.nan))
    return out.where(~((dn == 0) & (up > 0)), 100.0).fillna(50).to_numpy()


def adx(h, l, c, n=14):
    up, dn = np.diff(h, prepend=h[0]), -np.diff(l, prepend=l[0])
    pdm = np.where((up > dn) & (up > 0), up, 0.0); mdm = np.where((dn > up) & (dn > 0), dn, 0.0)
    a = atr(h, l, c, n)
    pdi = 100 * pd.Series(pdm).ewm(alpha=1 / n, adjust=False).mean().to_numpy() / a
    mdi = 100 * pd.Series(mdm).ewm(alpha=1 / n, adjust=False).mean().to_numpy() / a
    dx = 100 * abs(pdi - mdi) / np.maximum(pdi + mdi, 1e-9)
    return pd.Series(dx).ewm(alpha=1 / n, adjust=False).mean().to_numpy(), pdi, mdi


def bollinger(c, n=20, k=2.0):
    m, s = sma(c, n), stdev(c, n)
    return m, m + k * s, m - k * s


def vwap(h, l, c, v, day):
    """Volume-weighted average price reset every `day` key (array of dates). Uses tick volume."""
    tp = (h + l + c) / 3
    cv = pd.Series(v).groupby(day).cumsum().to_numpy()
    cpv = pd.Series(tp * v).groupby(day).cumsum().to_numpy()
    return cpv / np.maximum(cv, 1e-9)


def choppiness(h, l, c, n=14):
    """Choppiness Index 0-100: high = ranging, low = trending."""
    tr = pd.Series(true_range(h, l, c)).rolling(n).sum()
    rng = pd.Series(h).rolling(n).max() - pd.Series(l).rolling(n).min()
    return (100 * np.log10(tr / rng.replace(0, np.nan)) / np.log10(n)).to_numpy()


def pct_rank(x, w):
    """Percentile of x[i] within the previous w values (strictly causal)."""
    return pd.Series(x).rolling(w).apply(lambda a: (a[:-1] < a[-1]).mean(), raw=True).to_numpy()


def confirmed_pivots(h, l, k):
    """Latest CONFIRMED swing high/low as known at each bar. A pivot at bar j needs k bars on each side, so it only becomes
    known at bar j+k (no look-ahead). Returns (last_pivot_high, idx_of_it, last_pivot_low, idx_of_it)."""
    n = len(h)
    ph = np.where(h == pd.Series(h).rolling(2 * k + 1, center=True).max().to_numpy(), h, np.nan)
    pl = np.where(l == pd.Series(l).rolling(2 * k + 1, center=True).min().to_numpy(), l, np.nan)
    ar = np.arange(n, dtype=float)
    out = []
    for arr in (ph, pl):
        out.append(pd.Series(arr).shift(k).ffill().to_numpy())
        out.append(pd.Series(np.where(np.isnan(arr), np.nan, ar)).shift(k).ffill().to_numpy())
    return tuple(out)


def fair_value_gaps(h, l, min_size):
    """3-candle imbalance, known at the close of the 3rd candle m. bullish: low[m] > high[m-2] (gap = [high[m-2], low[m]]);
    bearish: high[m] < low[m-2] (gap = [high[m], low[m-2]]). min_size may be an array (e.g. 0.1*ATR). Returns arrays
    (bull_lo, bull_hi, bear_lo, bear_hi) indexed by m, NaN where no gap."""
    n = len(h); bl = np.full(n, np.nan); bh = np.full(n, np.nan); sl_ = np.full(n, np.nan); sh = np.full(n, np.nan)
    h2, l2 = np.r_[np.nan, np.nan, h[:-2]], np.r_[np.nan, np.nan, l[:-2]]
    bull = (l - h2) > min_size; bear = (l2 - h) > min_size
    bl[bull], bh[bull] = h2[bull], l[bull]
    sl_[bear], sh[bear] = h[bear], l2[bear]
    return bl, bh, sl_, sh


def pct_rank_fast(x, w, chunk=40_000):
    """Same as pct_rank (rolling window of w values incl. x[i]; share of the other w-1 values below x[i]) but vectorised in chunks; strictly causal."""
    x = np.asarray(x, float); n = len(x); out = np.full(n, np.nan)
    for a in range(w - 1, n, chunk):
        b = min(a + chunk, n)
        idx = np.arange(a, b)[:, None] + np.arange(-(w - 1), 0)[None, :]
        out[a:b] = (x[idx] < x[a:b, None]).mean(axis=1)
    return out
