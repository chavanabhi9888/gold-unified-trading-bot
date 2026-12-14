import numpy as np
import pandas as pd


def ema(x, n):
    return pd.Series(x).ewm(span=n, adjust=False).mean().to_numpy()


def sma(x, n):
    return pd.Series(x).rolling(n).mean().to_numpy()


def std(x, n):
    return pd.Series(x).rolling(n).std(ddof=0).to_numpy()


def atr(h, l, c, n=14):
    pc = np.r_[c[0], c[:-1]]
    tr = np.maximum(h - l, np.maximum(abs(h - pc), abs(l - pc)))
    return pd.Series(tr).ewm(alpha=1 / n, adjust=False).mean().to_numpy()


def rsi(c, n=14):
    d = np.diff(c, prepend=c[0])
    up = pd.Series(np.where(d > 0, d, 0.0)).ewm(alpha=1 / n, adjust=False).mean()
    dn = pd.Series(np.where(d < 0, -d, 0.0)).ewm(alpha=1 / n, adjust=False).mean()
    rs = up / dn.replace(0, np.nan)
    out = 100 - 100 / (1 + rs)
    out = out.where(~((dn == 0) & (up > 0)), 100.0).fillna(50)
    return out.to_numpy()


def adx(h, l, c, n=14):
    up, dn = np.diff(h, prepend=h[0]), -np.diff(l, prepend=l[0])
    pdm, mdm = np.where((up > dn) & (up > 0), up, 0.0), np.where((dn > up) & (dn > 0), dn, 0.0)
    a = atr(h, l, c, n)
    pdi = 100 * pd.Series(pdm).ewm(alpha=1 / n, adjust=False).mean().to_numpy() / a
    mdi = 100 * pd.Series(mdm).ewm(alpha=1 / n, adjust=False).mean().to_numpy() / a
    dx = 100 * abs(pdi - mdi) / np.maximum(pdi + mdi, 1e-9)
    return pd.Series(dx).ewm(alpha=1 / n, adjust=False).mean().to_numpy(), pdi, mdi


def macd(c, f=12, s=26, g=9):
    m = ema(c, f) - ema(c, s)
    sig = ema(m, g)
    return m, sig, m - sig


def supertrend(h, l, c, n=10, mult=3.0):
    a = atr(h, l, c, n)
    hl2 = (h + l) / 2
    ub, lb = hl2 + mult * a, hl2 - mult * a
    fu, fl = ub.copy(), lb.copy()
    dirn = np.ones(len(c), dtype=np.int8)
    for i in range(1, len(c)):
        fu[i] = ub[i] if (ub[i] < fu[i - 1] or c[i - 1] > fu[i - 1]) else fu[i - 1]
        fl[i] = lb[i] if (lb[i] > fl[i - 1] or c[i - 1] < fl[i - 1]) else fl[i - 1]
        if dirn[i - 1] == 1:
            dirn[i] = -1 if c[i] < fl[i] else 1
        else:
            dirn[i] = 1 if c[i] > fu[i] else -1
    line = np.where(dirn == 1, fl, fu)
    return dirn, line


def last_pivots(h, l, k):
    """Most recent CONFIRMED pivot high/low value as known at each bar (confirmation lag k bars), plus its bar index."""
    n = len(h)
    sh = pd.Series(h).rolling(2 * k + 1, center=True).max().to_numpy()
    sl = pd.Series(l).rolling(2 * k + 1, center=True).min().to_numpy()
    ph = np.where(h == sh, h, np.nan)
    pl = np.where(l == sl, l, np.nan)
    pidx = np.arange(n, dtype=float)
    out = []
    for arr in (ph, pl):
        known = pd.Series(arr).shift(k)
        ki = pd.Series(np.where(np.isnan(arr), np.nan, pidx)).shift(k)
        out += [known.ffill().to_numpy(), ki.ffill().to_numpy()]
    return out  # last_ph, last_ph_idx, last_pl, last_pl_idx


def rolling_pct_rank(x, w):
    s = pd.Series(x)
    return s.rolling(w).apply(lambda a: (a[:-1] < a[-1]).mean(), raw=True).to_numpy()
