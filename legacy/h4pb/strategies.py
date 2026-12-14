"""
Strategy families. Each function(ctx, **params) -> (idx, side, sl_raw): signal bar index (decision at bar CLOSE),
+1 BUY / -1 SELL, and the structural stop distance in price units. Stops are later clipped to
[SL_MIN_ATR, SL_MAX_ATR] x ATR (constants declared here, never tuned). Nothing uses bars after `idx`.
"""
import numpy as np
import pandas as pd
import data_io
import indicators as ind

SL_MIN_ATR, SL_MAX_ATR, WARMUP = 0.8, 3.0, 400


class Ctx:
    def __init__(self, tf, limit=None, frames=None):
        """frames: optional {tf: DataFrame} of CLOSED candles (live use); otherwise the research CSVs are used."""
        self.tf = tf
        self.frames = frames
        d = frames[tf] if frames else data_io.load(tf)
        if limit:
            d = d.iloc[:limit].reset_index(drop=True)
        self.cut = (d["time"].iloc[-1] + pd.Timedelta(minutes=data_io.TFMIN[tf])) if limit else None
        self.df = d
        self.t = d["time"]
        self.o, self.h, self.l, self.c = (d[k].to_numpy(float) for k in ("open", "high", "low", "close"))
        self.v = d["tick_volume"].to_numpy(float)
        self.n = len(d)
        self.hour = (self.t.dt.hour + self.t.dt.minute / 60).to_numpy()
        self.day = self.t.dt.floor("D").to_numpy()
        self.year = self.t.dt.year.to_numpy()
        self.atr = ind.atr(self.h, self.l, self.c, 14)
        self._cache = {}
        self._htf = {}

    def memo(self, key, fn):
        if key not in self._cache:
            self._cache[key] = fn()
        return self._cache[key]

    def ema(self, n):
        return self.memo(("ema", n), lambda: ind.ema(self.c, n))

    def adx(self):
        return self.memo("adx", lambda: ind.adx(self.h, self.l, self.c, 14))

    def htf_trend(self, tf):
        """+1/-1/0: EMA50 vs EMA200 and close vs EMA200 on the last CLOSED higher-TF bar."""
        if tf in (None, "none"):
            return np.ones(self.n)
        if tf not in self._htf:
            d = self.frames[tf] if self.frames and tf in self.frames else data_io.load(tf)
            if self.cut is not None:
                d = d[d["time"] + pd.Timedelta(minutes=data_io.TFMIN[tf]) <= self.cut].reset_index(drop=True)
            c = d["close"].to_numpy(float)
            e50, e200 = ind.ema(c, 50), ind.ema(c, 200)
            tr = np.where((e50 > e200) & (c > e200), 1.0, np.where((e50 < e200) & (c < e200), -1.0, 0.0))
            self._htf[tf] = data_io.align_htf(self.df, d, tf, self.tf, {"tr": tr})["tr"]
        return np.nan_to_num(self._htf[tf])

    def swing(self, k):
        return self.memo(("sw", k), lambda: ind.last_pivots(self.h, self.l, k))


def _out(ctx, mask, side, sl):
    idx = np.flatnonzero(mask)
    idx = idx[idx >= WARMUP]
    s = side if np.isscalar(side) else side[idx]
    s = np.full(len(idx), s, float) if np.isscalar(s) else s.astype(float)
    r = sl if np.isscalar(sl) else sl[idx]
    return idx, s, np.broadcast_to(r, len(idx)).astype(float).copy() if np.isscalar(r) else r


def _merge(*parts):
    idx = np.concatenate([p[0] for p in parts]); side = np.concatenate([p[1] for p in parts])
    sl = np.concatenate([p[2] for p in parts]); o = np.argsort(idx, kind="stable")
    return idx[o], side[o], sl[o]


def _struct_sl(ctx, side_mask_buy, lookback=3, pad=0.25):
    """Structural stop: beyond the extreme of the last `lookback` bars (+pad*ATR)."""
    lo = pd.Series(ctx.l).rolling(lookback).min().to_numpy()
    hi = pd.Series(ctx.h).rolling(lookback).max().to_numpy()
    return (ctx.c - lo) + pad * ctx.atr, (hi - ctx.c) + pad * ctx.atr


def _two_sided(ctx, buy, sell, lookback=3):
    sb, ss = _struct_sl(ctx, None, lookback)
    return _merge(_out(ctx, buy, 1.0, sb), _out(ctx, sell, -1.0, ss))


def _cross(a, b):
    up = (a > b) & (np.r_[False, a[:-1] <= b[:-1]])
    dn = (a < b) & (np.r_[False, a[:-1] >= b[:-1]])
    return up, dn


# ---------------- A. trend following ----------------
def ema_pullback(ctx, fast=20, slow=50):
    ef, es, c, l, h = ctx.ema(fast), ctx.ema(slow), ctx.c, ctx.l, ctx.h
    up = (ef > es) & (c > es); dn = (ef < es) & (c < es)
    buy = up & (l <= ef) & (c > ef) & (np.r_[c[0], c[:-1]] > np.r_[ef[0], ef[:-1]])
    sell = dn & (h >= ef) & (c < ef) & (np.r_[c[0], c[:-1]] < np.r_[ef[0], ef[:-1]])
    return _two_sided(ctx, buy, sell)


def ema_cross(ctx, fast=20, slow=50):
    u, d = _cross(ctx.ema(fast), ctx.ema(slow))
    return _two_sided(ctx, u, d, 5)


def macd_trend(ctx, trend_ema=200):
    m, s, hist = ind.macd(ctx.c)
    u, d = _cross(m, s)
    e = ctx.ema(trend_ema)
    return _two_sided(ctx, u & (ctx.c > e) & (m < 0), d & (ctx.c < e) & (m > 0), 5)


def adx_di(ctx, thr=25):
    a, p, m = ctx.adx()
    u, d = _cross(p, m)
    return _two_sided(ctx, u & (a > thr), d & (a > thr), 5)


def supertrend(ctx, n=10, mult=3.0):
    dirn, line = ctx.memo(("st", n, mult), lambda: ind.supertrend(ctx.h, ctx.l, ctx.c, n, mult))
    flip_up = (dirn == 1) & (np.r_[0, dirn[:-1]] == -1)
    flip_dn = (dirn == -1) & (np.r_[0, dirn[:-1]] == 1)
    dist = abs(ctx.c - line) + 0.1 * ctx.atr
    return _merge(_out(ctx, flip_up, 1.0, dist), _out(ctx, flip_dn, -1.0, dist))


def donchian_breakout(ctx, n=20):
    hh = pd.Series(ctx.h).rolling(n).max().shift(1).to_numpy(); ll = pd.Series(ctx.l).rolling(n).min().shift(1).to_numpy()
    prev_c = np.r_[ctx.c[0], ctx.c[:-1]]
    buy = (ctx.c > hh) & (prev_c <= hh); sell = (ctx.c < ll) & (prev_c >= ll)
    return _two_sided(ctx, buy, sell, 5)


# ---------------- B. breakout / session ----------------
def _first_per_day(mask, day):
    s = pd.Series(mask).groupby(day).cumsum().to_numpy()
    return mask & (s == 1)


def asian_breakout(ctx, hour_from=10.0, hour_to=15.0):
    day, hr = ctx.day, ctx.hour
    asian = (hr >= 1) & (hr < 9)
    hi = pd.Series(np.where(asian, ctx.h, np.nan)).groupby(day).transform("max").to_numpy()
    lo = pd.Series(np.where(asian, ctx.l, np.nan)).groupby(day).transform("min").to_numpy()
    win = (hr >= hour_from) & (hr < hour_to)
    buy = _first_per_day(win & (ctx.c > hi), day); sell = _first_per_day(win & (ctx.c < lo), day)
    mid = (hi + lo) / 2
    return _merge(_out(ctx, buy, 1.0, ctx.c - mid), _out(ctx, sell, -1.0, mid - ctx.c))


def prev_day_breakout(ctx, hour_from=10.0):
    d = pd.DataFrame({"day": ctx.day, "h": ctx.h, "l": ctx.l}).groupby("day").agg(h=("h", "max"), l=("l", "min"))
    pdh = pd.Series(ctx.day).map(d["h"].shift(1)).to_numpy(); pdl = pd.Series(ctx.day).map(d["l"].shift(1)).to_numpy()
    win = ctx.hour >= hour_from
    buy = _first_per_day(win & (ctx.c > pdh), ctx.day); sell = _first_per_day(win & (ctx.c < pdl), ctx.day)
    return _merge(_out(ctx, buy, 1.0, ctx.c - pdl), _out(ctx, sell, -1.0, pdh - ctx.c))


def opening_range_breakout(ctx, or_from=16.5, or_to=17.0, until=20.0):
    day, hr = ctx.day, ctx.hour
    orr = (hr >= or_from) & (hr < or_to)
    hi = pd.Series(np.where(orr, ctx.h, np.nan)).groupby(day).transform("max").to_numpy()
    lo = pd.Series(np.where(orr, ctx.l, np.nan)).groupby(day).transform("min").to_numpy()
    win = (hr >= or_to) & (hr < until)
    buy = _first_per_day(win & (ctx.c > hi), day); sell = _first_per_day(win & (ctx.c < lo), day)
    mid = (hi + lo) / 2
    return _merge(_out(ctx, buy, 1.0, ctx.c - mid), _out(ctx, sell, -1.0, mid - ctx.c))


def squeeze_breakout(ctx, n=20, pct=0.2, look=100):
    c = ctx.c; m = ind.sma(c, n); s = ind.std(c, n); w = (4 * s) / m
    wp = pd.Series(w).rolling(look).apply(lambda a: (a[:-1] < a[-1]).mean(), raw=True).to_numpy()
    sq = np.r_[False, wp[:-1] <= pct]
    buy = sq & (c > m + 2 * s); sell = sq & (c < m - 2 * s)
    return _two_sided(ctx, buy, sell, 5)


def atr_expansion(ctx, mult=1.5):
    rng = ctx.h - ctx.l; big = rng > mult * np.r_[ctx.atr[0], ctx.atr[:-1]]
    body = ctx.c - ctx.o
    buy = big & (body > 0.6 * rng) & (ctx.c > ctx.h - 0.2 * rng); sell = big & (body < -0.6 * rng) & (ctx.c < ctx.l + 0.2 * rng)
    return _two_sided(ctx, buy, sell, 1)


# ---------------- C. mean reversion ----------------
def rsi_reversal(ctx, n=14, lo=25, adx_max=25):
    r = ind.rsi(ctx.c, n); a = ctx.adx()[0]; pr = np.r_[50, r[:-1]]
    return _two_sided(ctx, (pr < lo) & (r >= lo) & (a < adx_max), (pr > 100 - lo) & (r <= 100 - lo) & (a < adx_max), 4)


def bb_reversal(ctx, n=20, k=2.0, adx_max=25):
    c = ctx.c; m = ind.sma(c, n); s = ind.std(c, n); a = ctx.adx()[0]
    pc = np.r_[c[0], c[:-1]]; pm = np.r_[m[0], m[:-1]]; ps = np.r_[s[0], s[:-1]]
    buy = (pc < pm - k * ps) & (c > pm - k * s) & (a < adx_max); sell = (pc > pm + k * ps) & (c < pm + k * s) & (a < adx_max)
    return _two_sided(ctx, buy, sell, 4)


def zscore_reversion(ctx, n=50, z=2.5, adx_max=30):
    m, s = ind.sma(ctx.c, n), ind.std(ctx.c, n); zz = (ctx.c - m) / s; a = ctx.adx()[0]
    pz = np.r_[0, zz[:-1]]
    return _two_sided(ctx, (pz < -z) & (zz > pz) & (a < adx_max), (pz > z) & (zz < pz) & (a < adx_max), 4)


def vwap_fade(ctx, k=2.0, adx_max=25):
    tp = (ctx.h + ctx.l + ctx.c) / 3; pv = tp * ctx.v
    cv = pd.Series(ctx.v).groupby(ctx.day).cumsum().to_numpy(); cpv = pd.Series(pv).groupby(ctx.day).cumsum().to_numpy()
    vw = cpv / np.maximum(cv, 1); dev = (ctx.c - vw) / ctx.atr; a = ctx.adx()[0]
    pd_ = np.r_[0, dev[:-1]]; ok = a < adx_max
    return _two_sided(ctx, (pd_ < -k) & (dev > pd_) & ok, (pd_ > k) & (dev < pd_) & ok, 4)


# ---------------- D/E. price action & liquidity ----------------
def liquidity_sweep(ctx, n=20):
    pl = pd.Series(ctx.l).rolling(n).min().shift(1).to_numpy(); ph = pd.Series(ctx.h).rolling(n).max().shift(1).to_numpy()
    rng = np.maximum(ctx.h - ctx.l, 1e-9)
    buy = (ctx.l < pl) & (ctx.c > pl) & ((ctx.c - ctx.l) / rng > 0.5)
    sell = (ctx.h > ph) & (ctx.c < ph) & ((ctx.h - ctx.c) / rng > 0.5)
    sb = ctx.c - ctx.l + 0.25 * ctx.atr; ss = ctx.h - ctx.c + 0.25 * ctx.atr
    return _merge(_out(ctx, buy, 1.0, sb), _out(ctx, sell, -1.0, ss))


def pin_bar(ctx, wick=0.6, near=0.5, n=20):
    rng = np.maximum(ctx.h - ctx.l, 1e-9)
    lw = (np.minimum(ctx.o, ctx.c) - ctx.l) / rng; uw = (ctx.h - np.maximum(ctx.o, ctx.c)) / rng
    pl = pd.Series(ctx.l).rolling(n).min().shift(1).to_numpy(); ph = pd.Series(ctx.h).rolling(n).max().shift(1).to_numpy()
    buy = (lw >= wick) & (ctx.l <= pl + near * ctx.atr); sell = (uw >= wick) & (ctx.h >= ph - near * ctx.atr)
    sb = ctx.c - ctx.l + 0.2 * ctx.atr; ss = ctx.h - ctx.c + 0.2 * ctx.atr
    return _merge(_out(ctx, buy, 1.0, sb), _out(ctx, sell, -1.0, ss))


def engulfing(ctx, n=20, near=0.7):
    po, pc = np.r_[ctx.o[0], ctx.o[:-1]], np.r_[ctx.c[0], ctx.c[:-1]]
    pl = pd.Series(ctx.l).rolling(n).min().shift(1).to_numpy(); ph = pd.Series(ctx.h).rolling(n).max().shift(1).to_numpy()
    bull = (pc < po) & (ctx.c > ctx.o) & (ctx.c >= po) & (ctx.o <= pc) & (ctx.l <= pl + near * ctx.atr)
    bear = (pc > po) & (ctx.c < ctx.o) & (ctx.c <= po) & (ctx.o >= pc) & (ctx.h >= ph - near * ctx.atr)
    return _two_sided(ctx, bull, bear, 2)


def inside_bar(ctx):
    ph, pl = np.r_[np.nan, ctx.h[:-1]], np.r_[np.nan, ctx.l[:-1]]
    pph, ppl = np.r_[np.nan, np.nan, ctx.h[:-2]], np.r_[np.nan, np.nan, ctx.l[:-2]]
    inside_prev = (ph < pph) & (pl > ppl)                  # bar i-1 was inside bar i-2
    buy = inside_prev & (ctx.c > pph); sell = inside_prev & (ctx.c < ppl)
    return _merge(_out(ctx, buy, 1.0, ctx.c - ppl), _out(ctx, sell, -1.0, pph - ctx.c))


def bos_pullback(ctx, k=4, window=12):
    """Break of structure (close beyond last confirmed swing) then first close back above/below the broken level."""
    ph, _, pl, _ = ctx.swing(k)
    c, l, h, n = ctx.c, ctx.l, ctx.h, ctx.n
    buy = np.zeros(n, bool); sell = np.zeros(n, bool)
    lvl_b, age_b, lvl_s, age_s = np.nan, 99, np.nan, 99
    prev_ph = np.nan
    for i in range(1, n):
        if not np.isnan(ph[i]) and ph[i] != prev_ph and c[i] <= ph[i]:
            pass
        if not np.isnan(ph[i]) and c[i] > ph[i] and c[i - 1] <= ph[i]:
            lvl_b, age_b = ph[i], 0
        if not np.isnan(pl[i]) and c[i] < pl[i] and c[i - 1] >= pl[i]:
            lvl_s, age_s = pl[i], 0
        if age_b < window:
            age_b += 1
            if age_b > 1 and l[i] <= lvl_b and c[i] > lvl_b:
                buy[i] = True; age_b = 99
        if age_s < window:
            age_s += 1
            if age_s > 1 and h[i] >= lvl_s and c[i] < lvl_s:
                sell[i] = True; age_s = 99
    return _two_sided(ctx, buy, sell, 4)


def fvg_retrace(ctx, min_gap=0.5, window=20):
    c, o, l, h, a, n = ctx.c, ctx.o, ctx.l, ctx.h, ctx.atr, ctx.n
    buy = np.zeros(n, bool); sell = np.zeros(n, bool); sl_b = np.zeros(n); sl_s = np.zeros(n)
    zb = None; zs = None
    for i in range(2, n):
        if l[i] - h[i - 2] > min_gap * a[i] and c[i - 1] > o[i - 1]:
            zb = (h[i - 2], l[i], i)                          # (gap bottom, gap top, formed bar)
        if l[i - 2] - h[i] > min_gap * a[i] and c[i - 1] < o[i - 1]:
            zs = (l[i - 2], h[i], i)                          # (gap top, gap bottom...) bearish gap: top=l[i-2], bottom=h[i]
        if zb and i > zb[2]:
            if i - zb[2] > window: zb = None
            elif l[i] <= zb[1] and c[i] > zb[0] and c[i] > o[i]:
                buy[i] = True; sl_b[i] = c[i] - zb[0] + 0.2 * a[i]; zb = None
        if zs and i > zs[2]:
            if i - zs[2] > window: zs = None
            elif h[i] >= zs[1] and c[i] < zs[0] and c[i] < o[i]:
                sell[i] = True; sl_s[i] = zs[0] - c[i] + 0.2 * a[i]; zs = None
    return _merge(_out(ctx, buy, 1.0, sl_b), _out(ctx, sell, -1.0, sl_s))


def double_top_bottom(ctx, k=5, tol=0.3, min_sep=8, max_sep=60):
    """Two confirmed pivots within tol*ATR of each other (min_sep..max_sep bars apart); signal when a close breaks
    the neckline (extreme between them). Pivot confirmation lag k respected."""
    ph, phi, pl, pli = ctx.swing(k)
    c, h, l, a, n = ctx.c, ctx.h, ctx.l, ctx.atr, ctx.n
    buy = np.zeros(n, bool); sell = np.zeros(n, bool); sl_b = np.zeros(n); sl_s = np.zeros(n)
    seen_lo = {}; seen_hi = {}
    prev_pl_i = prev_ph_i = -1
    pl_hist, ph_hist = [], []
    for i in range(WARMUP, n):
        if not np.isnan(pli[i]) and int(pli[i]) != prev_pl_i:
            prev_pl_i = int(pli[i]); pl_hist.append((prev_pl_i, l[prev_pl_i]))
        if not np.isnan(phi[i]) and int(phi[i]) != prev_ph_i:
            prev_ph_i = int(phi[i]); ph_hist.append((prev_ph_i, h[prev_ph_i]))
        if len(pl_hist) >= 2:
            (i1, v1), (i2, v2) = pl_hist[-2], pl_hist[-1]
            if min_sep <= i2 - i1 <= max_sep and abs(v1 - v2) <= tol * a[i] and (i1, i2) not in seen_lo:
                neck = h[i1:i2 + 1].max()
                if c[i] > neck and i - i2 <= max_sep:
                    buy[i] = True; sl_b[i] = c[i] - min(v1, v2) + 0.25 * a[i]; seen_lo[(i1, i2)] = 1
        if len(ph_hist) >= 2:
            (i1, v1), (i2, v2) = ph_hist[-2], ph_hist[-1]
            if min_sep <= i2 - i1 <= max_sep and abs(v1 - v2) <= tol * a[i] and (i1, i2) not in seen_hi:
                neck = l[i1:i2 + 1].min()
                if c[i] < neck and i - i2 <= max_sep:
                    sell[i] = True; sl_s[i] = max(v1, v2) - c[i] + 0.25 * a[i]; seen_hi[(i1, i2)] = 1
    return _merge(_out(ctx, buy, 1.0, sl_b), _out(ctx, sell, -1.0, sl_s))


def flag(ctx, impulse=2.5, pole=8, flag_len=6):
    """Bull/bear flag: strong pole (>= impulse*ATR in `pole` bars), then a shallow counter-trend consolidation of
    `flag_len` bars (retrace <= 50% of the pole), signal on a close beyond the flag's range."""
    c, h, l, a, _n = ctx.c, ctx.h, ctx.l, ctx.atr, ctx.n
    np.r_[np.full(pole, np.nan), c[pole:] - c[:-pole]]
    fh = pd.Series(h).rolling(flag_len).max().shift(1).to_numpy(); fl = pd.Series(l).rolling(flag_len).min().shift(1).to_numpy()
    p0 = np.r_[np.full(flag_len + pole, np.nan), c[:-(flag_len + pole)]]
    p1 = np.r_[np.full(flag_len, np.nan), c[:-flag_len]]
    move = p1 - p0; a_ = np.r_[np.full(flag_len, np.nan), a[:-flag_len]]
    bull = (move > impulse * a_) & ((p1 - fl) <= 0.5 * move) & (c > fh)
    bear = (-move > impulse * a_) & ((fh - p1) <= 0.5 * -move) & (c < fl)
    return _merge(_out(ctx, bull, 1.0, c - fl), _out(ctx, bear, -1.0, fh - c))


# registry: name -> (function, [param dicts], category)
FAMILIES = {
    "ema_pullback": (ema_pullback, [dict(fast=20, slow=50), dict(fast=10, slow=30), dict(fast=50, slow=100)], "trend"),
    "ema_cross": (ema_cross, [dict(fast=20, slow=50), dict(fast=9, slow=21), dict(fast=50, slow=200)], "trend"),
    "macd_trend": (macd_trend, [dict(trend_ema=200), dict(trend_ema=100)], "trend"),
    "adx_di": (adx_di, [dict(thr=20), dict(thr=25), dict(thr=30)], "trend"),
    "supertrend": (supertrend, [dict(n=10, mult=3.0), dict(n=14, mult=2.0), dict(n=20, mult=4.0)], "trend"),
    "donchian": (donchian_breakout, [dict(n=20), dict(n=40), dict(n=80)], "breakout"),
    "asian_breakout": (asian_breakout, [dict(hour_from=10.0, hour_to=15.0), dict(hour_from=10.0, hour_to=13.0)], "breakout"),
    "prev_day_breakout": (prev_day_breakout, [dict(hour_from=10.0), dict(hour_from=1.0)], "breakout"),
    "opening_range": (opening_range_breakout, [dict(or_from=16.5, or_to=17.0, until=20.0), dict(or_from=16.5, or_to=17.5, until=21.0)], "breakout"),
    "squeeze_breakout": (squeeze_breakout, [dict(pct=0.2), dict(pct=0.1)], "volatility"),
    "atr_expansion": (atr_expansion, [dict(mult=1.5), dict(mult=2.0)], "volatility"),
    "rsi_reversal": (rsi_reversal, [dict(lo=25), dict(lo=30), dict(lo=20)], "meanrev"),
    "bb_reversal": (bb_reversal, [dict(k=2.0), dict(k=2.5)], "meanrev"),
    "zscore": (zscore_reversion, [dict(z=2.5), dict(z=3.0)], "meanrev"),
    "vwap_fade": (vwap_fade, [dict(k=2.0), dict(k=3.0)], "meanrev"),
    "liquidity_sweep": (liquidity_sweep, [dict(n=20), dict(n=50)], "liquidity"),
    "pin_bar": (pin_bar, [dict(wick=0.6), dict(wick=0.7)], "priceaction"),
    "engulfing": (engulfing, [dict(near=0.7), dict(near=0.4)], "priceaction"),
    "inside_bar": (inside_bar, [dict()], "priceaction"),
    "bos_pullback": (bos_pullback, [dict(k=4), dict(k=8)], "priceaction"),
    "fvg_retrace": (fvg_retrace, [dict(min_gap=0.5), dict(min_gap=0.8)], "liquidity"),
    "double_top_bottom": (double_top_bottom, [dict(k=5), dict(k=8)], "pattern"),
    "flag": (flag, [dict(impulse=2.5), dict(impulse=3.5)], "pattern"),
}


def generate(ctx, fam, params, align=None):
    """Signals for one family/params, optional higher-TF trend alignment (with-trend only), stops clipped."""
    fn = FAMILIES[fam][0]
    idx, side, sl = fn(ctx, **params)
    if len(idx):
        keep = np.isfinite(sl) & (sl > 0)
        idx, side, sl = idx[keep], side[keep], sl[keep]
        if align:
            tr = ctx.htf_trend(align)[idx]
            keep = tr == side
            idx, side, sl = idx[keep], side[keep], sl[keep]
        a = ctx.atr[idx]
        sl = np.clip(sl, SL_MIN_ATR * a, SL_MAX_ATR * a)
    return idx, side, sl
