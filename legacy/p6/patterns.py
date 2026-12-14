"""
Chart-pattern signals (triple bottom, head & shoulders, ascending / symmetrical triangle, rectangle,
flags) and candlestick patterns, all on the entry timeframe (M15).
Removed on request: double top / bottom (W / M), triple top, wedges, descending triangle, evening star.

SOURCES AND HONESTY
    Formation rules, "a pattern is only complete on a breakout" and the measured-move targets
    follow the Fidelity guide "Identifying Chart Patterns" (Kirkpatrick & Dahlquist). That guide
    gives NO numeric thresholds and only general advice on stops ("outside the breakout bar /
    beyond the trend line or S/R with a filter"). So the thresholds (config.PATTERN_*) and the
    exact stop placement below are my fixed, standard-convention choices, not the source's.
    The Groww candlestick page defines candlestick patterns qualitatively only (no numbers, no
    entry / stop / target rules); CANDLE_* are my numeric reading of "small body" / "long wick".

HOW A PATTERN BECOMES A SIGNAL (no look-ahead)
    1. Swings: fractal highs/lows (PATTERN_SWING_BARS each side), forced to alternate H/L, and
       only known after the confirming candles have closed.
    2. When a new swing is confirmed the last swings are tested against each template.
    3. A pattern is "activated" only when a candle CLOSES beyond its trigger line within
       PATTERN_WAIT candles, before the pattern is invalidated. The signal is on that candle's
       close (entry = next candle's open, as with the S/R setups).
    4. Risk gates: stop >= MIN_SL_ATR x ATR, stop <= PATTERN_MAX_SL_ATR x ATR, target >= MIN_RR x risk;
       target capped at MAX_TARGET_R x risk (PATTERN_CAP_TARGET).
    5. Reversal patterns (triple bottom, head & shoulders) are NOT filtered by the
       H1 trend (they are counter-trend by nature); continuation patterns (flags, triangles, rectangle)
       follow the H1 EMA200 filter when it is on.
"""
import numpy as np
import pandas as pd

import config

REVERSAL = {"TRIPLE_BOTTOM", "HEAD_SHOULDERS", "INV_HEAD_SHOULDERS"}
LABEL = {
    "TRIPLE_BOTTOM": "Triple Bottom",
    "HEAD_SHOULDERS": "Head & Shoulders (top)", "INV_HEAD_SHOULDERS": "Inverse Head & Shoulders",
    "RECTANGLE": "Rectangle", "ASC_TRIANGLE": "Ascending Triangle", "SYM_TRIANGLE": "Symmetrical Triangle",
    "BULL_FLAG": "Bull Flag", "BEAR_FLAG": "Bear Flag",
}


# ---------------- swings ----------------
def _swing_events(df):
    n = config.PATTERN_SWING_BARS
    w = 2 * n + 1
    hi = (df.high == df.high.rolling(w, center=True).max()).to_numpy()
    lo = (df.low == df.low.rolling(w, center=True).min()).to_numpy()
    h, l = df.high.to_numpy(), df.low.to_numpy()
    ev = []
    for j in range(n, len(df) - n):
        if hi[j]:
            ev.append((j + n, j, 1, h[j]))          # (confirmed at candle, swing candle, type, price)
        if lo[j]:
            ev.append((j + n, j, -1, l[j]))
    ev.sort(key=lambda e: (e[0], e[1]))
    return ev


# ---------------- templates (each returns a list of candidate dicts) ----------------
def _cand(name, side, conf, trig, inval, sl, tp, touches, group=None, **text):
    return dict(name=name, side=side, conf=conf, trig=trig, inval=inval, sl=sl, tp=tp,
                touches=touches, group=group, **text)


def det_triple(S, a, conf):
    """Triple bottom only (L H L H L): three roughly equal lows, breakout above the higher intermediate peak."""
    out = []
    if len(S) < 5:
        return out
    tol, minh = config.PATTERN_TOL_ATR * a, config.PATTERN_MIN_H_ATR * a
    s = S[-5:]
    if not (10 <= s[-1][0] - s[0][0] <= config.PATTERN_MAX_BARS * 1.5):
        return out
    pr = [x[2] for x in s]
    if s[-1][1] == -1:                         # L H L H L (a triple top is not used)
        lows, highs = [pr[0], pr[2], pr[4]], [pr[1], pr[3]]
        if max(lows) - min(lows) <= tol and min(highs) - max(lows) >= minh:
            neck, low = max(highs), min(lows)
            out.append(_cand("TRIPLE_BOTTOM", "BUY", conf, ("h", neck), ("below", low - tol), max(neck - config.PATTERN_NECK_STOP_ATR * a, low - config.SL_BUFFER),
                             ("abs", neck + (neck - low)), 3,
                             why=f"three lows within {tol:.2f} ({min(lows):.2f}-{max(lows):.2f}), peaks {highs[0]:.2f}/{highs[1]:.2f}",
                             trig_txt="close ABOVE the higher intermediate peak {lvl:.2f}",
                             sl_txt=f"{config.PATTERN_NECK_STOP_ATR:g} ATR below the neckline {neck:.2f}, not below the lows {low:.2f}",
                             tp_txt=f"measured move: highest peak + pattern height ${neck - low:.2f}"))
    return out


def det_hs(S, a, conf):
    """Head & shoulders (top) / inverse: head stands out, shoulders about equal, sloped neckline."""
    out = []
    if len(S) < 5:
        return out
    s = S[-5:]
    (i0, t0, p0), (i1, _, p1), (i2, _, p2), (i3, _, p3), (i4, t4, p4) = s
    if i4 - i0 > config.PATTERN_MAX_BARS * 1.5 or i3 - i1 < 4:
        return out
    hd, sh = config.PATTERN_HEAD_ATR * a, config.PATTERN_SHOULDER_ATR * a
    b = (p3 - p1) / (i3 - i1)                  # neckline through the two troughs (peaks for inverse)
    a0 = p1 - b * i1
    if t4 == 1 and p2 - max(p0, p4) >= hd and abs(p0 - p4) <= sh:
        depth = p2 - (a0 + b * i2)
        if depth >= config.PATTERN_MIN_H_ATR * a:
            out.append(_cand("HEAD_SHOULDERS", "SELL", conf, ("line", a0, b), ("above", p2), p4 + config.SL_BUFFER,
                             ("hs-", a0, b, depth), 3,
                             why=f"shoulders {p0:.2f}/{p4:.2f}, head {p2:.2f}, neckline through troughs {p1:.2f}/{p3:.2f}",
                             trig_txt="close BELOW the neckline (now {lvl:.2f})",
                             sl_txt=f"above the right shoulder {p4:.2f} (+${config.SL_BUFFER})",
                             tp_txt=f"measured move: neckline - head-to-neckline distance ${depth:.2f}"))
    if t4 == -1 and min(p0, p4) - p2 >= hd and abs(p0 - p4) <= sh:
        depth = (a0 + b * i2) - p2
        if depth >= config.PATTERN_MIN_H_ATR * a:
            out.append(_cand("INV_HEAD_SHOULDERS", "BUY", conf, ("line", a0, b), ("below", p2), p4 - config.SL_BUFFER,
                             ("hs+", a0, b, depth), 3,
                             why=f"shoulders {p0:.2f}/{p4:.2f}, head {p2:.2f}, neckline through peaks {p1:.2f}/{p3:.2f}",
                             trig_txt="close ABOVE the neckline (now {lvl:.2f})",
                             sl_txt=f"below the right shoulder {p4:.2f} (-${config.SL_BUFFER})",
                             tp_txt=f"measured move: neckline + head-to-neckline distance ${depth:.2f}"))
    return out


def det_lines(S, a, conf):
    """Rectangle, ascending and symmetrical triangle from the last 4-6 swings."""
    out = []
    tol, minh = config.PATTERN_TOL_ATR * a, config.PATTERN_MIN_H_ATR * a
    F = config.PATTERN_FLAT_ATR * a
    for k in (6, 5, 4):
        if len(S) < k:
            continue
        s = S[-k:]
        H = [(i, p) for i, t, p in s if t == 1]
        L = [(i, p) for i, t, p in s if t == -1]
        if len(H) < 2 or len(L) < 2:
            continue
        t0, t1 = s[0][0], s[-1][0]
        if not (8 <= t1 - t0 <= config.PATTERN_MAX_BARS):
            continue
        bu = (H[-1][1] - H[0][1]) / max(H[-1][0] - H[0][0], 1)
        bl = (L[-1][1] - L[0][1]) / max(L[-1][0] - L[0][0], 1)
        au, al = H[0][1] - bu * H[0][0], L[0][1] - bl * L[0][0]
        U = lambda x: au + bu * x
        Lw = lambda x: al + bl * x
        if any(abs(p - U(i)) > tol for i, p in H) or any(abs(p - Lw(i)) > tol for i, p in L):
            continue                                    # the middle swings must touch the lines
        w0, w1 = U(t0) - Lw(t0), U(t1) - Lw(t1)
        if w0 < minh or w1 <= 0:
            continue
        du, dl = U(t1) - U(t0), Lw(t1) - Lw(t0)
        hi_all, lo_all = max(p for _, p in H), min(p for _, p in L)
        height = hi_all - lo_all
        conv = w1 < 0.75 * w0
        uf, lf = abs(du) <= F, abs(dl) <= F
        name = None
        if uf and lf:
            name = "RECTANGLE"
        elif uf and dl >= F and conv:
            name = "ASC_TRIANGLE"
        elif du <= -F and dl >= F:
            name = "SYM_TRIANGLE"
        if name is None:
            continue
        last_low, last_high = L[-1][1], H[-1][1]
        n_touch = len(H) + len(L)
        g = ("lines", conf, name)
        if name == "RECTANGLE":
            up, dn = U(t1), Lw(t1)
            mid, h_rect = (up + dn) / 2, up - dn
            out.append(_cand(name, "BUY", conf, ("line", au, bu), None, mid - config.SL_BUFFER, ("abs", up + h_rect), n_touch, g,
                             why=f"{n_touch} touches between support ~{dn:.2f} and resistance ~{up:.2f}",
                             trig_txt="close ABOVE the resistance line (now {lvl:.2f})",
                             sl_txt=f"middle of the range {mid:.2f} (-${config.SL_BUFFER})",
                             tp_txt=f"measured move: resistance + range height ${h_rect:.2f}"))
            out.append(_cand(name, "SELL", conf, ("line", al, bl), None, mid + config.SL_BUFFER, ("abs", dn - h_rect), n_touch, g,
                             why=f"{n_touch} touches between support ~{dn:.2f} and resistance ~{up:.2f}",
                             trig_txt="close BELOW the support line (now {lvl:.2f})",
                             sl_txt=f"middle of the range {mid:.2f} (+${config.SL_BUFFER})",
                             tp_txt=f"measured move: support - range height ${h_rect:.2f}"))
        else:                                           # ASC_TRIANGLE / SYM_TRIANGLE
            out.append(_cand(name, "BUY", conf, ("line", au, bu), None, last_low - config.SL_BUFFER, ("entry+", height), n_touch, g,
                             why=f"{n_touch} touches, highs {'flat' if uf else 'falling'}, lows {'flat' if lf else 'rising'}, converging",
                             trig_txt="close ABOVE the upper trend line (now {lvl:.2f})",
                             sl_txt=f"below the last swing low {last_low:.2f} (-${config.SL_BUFFER})",
                             tp_txt=f"measured move: entry + pattern height ${height:.2f}"))
            out.append(_cand(name, "SELL", conf, ("line", al, bl), None, last_high + config.SL_BUFFER, ("entry-", height), n_touch, g,
                             why=f"{n_touch} touches, highs {'flat' if uf else 'falling'}, lows {'flat' if lf else 'rising'}, converging",
                             trig_txt="close BELOW the lower trend line (now {lvl:.2f})",
                             sl_txt=f"above the last swing high {last_high:.2f} (+${config.SL_BUFFER})",
                             tp_txt=f"measured move: entry - pattern height ${height:.2f}"))
        break                                           # one classification per swing event
    return out


def det_flag(S, a, conf):
    """Flag / pennant: sharp pole, then a shallow counter-move; breakout continues the pole."""
    out = []
    if len(S) < 3:
        return out
    (i0, t0, p0), (i1, t1, p1), (i2, t2, p2) = S[-3], S[-2], S[-1]
    pole = abs(p1 - p0)
    if pole < config.PATTERN_POLE_ATR * a or not (2 <= i1 - i0 <= config.PATTERN_POLE_BARS) or not (3 <= i2 - i1 <= 30):
        return out
    tol = config.PATTERN_TOL_ATR * a
    if t2 == -1 and p1 > p0 and p2 > p0 and (p1 - p2) / pole <= 0.5:
        out.append(_cand("BULL_FLAG", "BUY", conf, ("h", p1), ("below", p2 - tol), p2 - config.SL_BUFFER, ("abs", p2 + pole), 3,
                         why=f"pole {p0:.2f}->{p1:.2f} (${pole:.2f}), pullback to {p2:.2f} ({100 * (p1 - p2) / pole:.0f}% of the pole)",
                         trig_txt="close ABOVE the pole top {lvl:.2f}",
                         sl_txt=f"below the flag low {p2:.2f} (-${config.SL_BUFFER})",
                         tp_txt=f"flag low + pole height ${pole:.2f}"))
    if t2 == 1 and p1 < p0 and p2 < p0 and (p2 - p1) / pole <= 0.5:
        out.append(_cand("BEAR_FLAG", "SELL", conf, ("h", p1), ("above", p2 + tol), p2 + config.SL_BUFFER, ("abs", p2 - pole), 3,
                         why=f"pole {p0:.2f}->{p1:.2f} (${pole:.2f}), bounce to {p2:.2f} ({100 * (p2 - p1) / pole:.0f}% of the pole)",
                         trig_txt="close BELOW the pole bottom {lvl:.2f}",
                         sl_txt=f"above the flag high {p2:.2f} (+${config.SL_BUFFER})",
                         tp_txt=f"flag high - pole height ${pole:.2f}"))
    return out


DETECTORS = [det_hs, det_triple, det_lines, det_flag]       # priority order


# ---------------- trigger / resolve ----------------
def _trigger(c, l, h, cand, n):
    s, e = cand["conf"] + 1, min(n - 1, cand["conf"] + config.PATTERN_WAIT)
    if s > e:
        return None
    kind = cand["trig"][0]
    idx = np.arange(s, e + 1)
    y = cand["trig"][1] if kind == "h" else cand["trig"][1] + cand["trig"][2] * idx
    m = cand["margin"]
    hit = (c[s:e + 1] > y + m) if cand["side"] == "BUY" else (c[s:e + 1] < y - m)
    if not hit.any():
        return None
    th = int(np.argmax(hit))
    if cand["inval"] is not None:
        d, lvl = cand["inval"]
        bad = (l[s:e + 1] < lvl) if d == "below" else (h[s:e + 1] > lvl)
        if bad.any() and int(np.argmax(bad)) <= th:
            return None
    return s + th


def _target(cand, entry, tj):
    m = cand["tp"]
    if m[0] == "entry+":
        return entry + m[1]
    if m[0] == "entry-":
        return entry - m[1]
    if m[0] == "abs":
        return m[1]
    a0, b, depth = m[1], m[2], m[3]                      # head & shoulders: neckline at breakout -/+ depth
    return a0 + b * tj - depth if m[0] == "hs-" else a0 + b * tj + depth


def find_pattern_signals(df, atr, spread, trend=None, vol_ma=None):
    n = len(df)
    c, l, h = df.close.to_numpy(), df.low.to_numpy(), df.high.to_numpy()
    v = df.tick_volume.to_numpy().astype(float)
    S, cands = [], []
    for conf, idx, typ, price in _swing_events(df):
        if S and S[-1][1] == typ:
            if (typ == 1 and price <= S[-1][2]) or (typ == -1 and price >= S[-1][2]):
                continue
            S[-1] = (idx, typ, price)
        else:
            S.append((idx, typ, price))
        S = S[-12:]
        a = atr[conf]
        if not a > 0:
            continue
        for order, det in enumerate(DETECTORS):
            for cd in det(S, a, conf):
                if config.PATTERNS_ACTIVE != "ALL" and cd["name"] not in config.PATTERNS_ACTIVE:
                    continue                                   # implemented but switched off in config.py
                cd["order"] = order
                cd["margin"] = config.PATTERN_BREAK_ATR * a
                cands.append(cd)

    # resolve triggers; for groups (rectangle / triangles) the first direction to break wins
    resolved = []
    for cd in cands:
        tj = _trigger(c, l, h, cd, n)
        if tj is not None:
            resolved.append((tj, cd))
    first = {}
    for tj, cd in resolved:
        if cd["group"] is not None:
            first[cd["group"]] = min(first.get(cd["group"], 10 ** 9), tj)
    resolved = [(tj, cd) for tj, cd in resolved if cd["group"] is None or first[cd["group"]] == tj]
    resolved.sort(key=lambda x: (x[0], x[1]["order"]))

    signals, last_fired, used_bar = [], {}, set()
    for tj, cd in resolved:
        if tj in used_bar:
            continue
        name, side = cd["name"], cd["side"]
        if (tj - last_fired.get((name, side), -10 ** 9)) < config.PATTERN_COOLDOWN:
            continue
        if trend is not None and name not in REVERSAL:
            if (side == "BUY" and trend[tj] <= 0) or (side == "SELL" and trend[tj] >= 0):
                continue                                   # continuation patterns follow the H1 trend
        a = atr[tj]
        entry = c[tj] + spread if side == "BUY" else c[tj]
        sl = cd["sl"]
        risk = entry - sl if side == "BUY" else sl - entry
        if risk <= 0 or risk < config.MIN_SL or (config.MIN_SL_ATR and risk < config.MIN_SL_ATR * a) \
                or risk > config.PATTERN_MAX_SL_ATR * a:
            continue
        tp = _target(cd, entry, tj)
        reward = tp - entry if side == "BUY" else entry - tp
        if reward < config.MIN_RR * risk:
            continue
        target, ttf = tp, "measured"
        if config.PATTERN_CAP_TARGET and config.MAX_TARGET_R and reward > config.MAX_TARGET_R * risk:
            reward = config.MAX_TARGET_R * risk
            tp = entry + reward if side == "BUY" else entry - reward
            ttf = "cap"
        kind, lv = cd["trig"], None
        lvl = kind[1] if kind[0] == "h" else kind[1] + kind[2] * tj
        last_fired[(name, side)] = tj
        used_bar.add(tj)
        signals.append(dict(
            side=side, mode=name, entry=round(float(entry), 2), sl=round(float(sl), 2), tp=round(float(tp), 2),
            risk=round(float(risk), 2), rr=round(float(reward / risk), 2), target=round(float(target), 2),
            target_tf=ttf, level=round(float(lvl), 2), tf=config.ENTRY_TF, touches=int(cd["touches"]),
            vol_x=round(float(v[tj] / vol_ma[tj]), 2) if vol_ma is not None and vol_ma[tj] > 0 else 0.0,
            index=tj, time=df["time"].iloc[tj], pattern=LABEL[name],
            kind="reversal" if name in REVERSAL else "continuation", risk_max=round(float(config.PATTERN_MAX_SL_ATR * a), 2),
            why=cd["why"], trigger_text=cd["trig_txt"].format(lvl=lvl),
            sl_text=cd["sl_txt"], tp_text=cd["tp_txt"] + (f" (capped at {config.MAX_TARGET_R:g}R)" if ttf == "cap" else "")))
    return signals


# ---------------- candlestick patterns (used AT support / resistance, see strategy._setup) ----------------
def candle_pattern(side, o, h, l, c, i):
    """Name of a bullish (BUY) or bearish (SELL) candlestick pattern ending at candle i, or None.
    Returns (name, number_of_candles). Definitions follow the Groww page qualitatively; the
    numeric thresholds (config.CANDLE_*) are my fixed reading of 'small body' / 'long wick'."""
    rng = h[i] - l[i]
    body = abs(c[i] - o[i])
    sb, lw = config.CANDLE_SMALL_BODY, config.CANDLE_LONG_WICK
    # three-candle morning star (BUY only; the evening star was removed): long bearish, small body, long bullish back past the midpoint
    if i >= 2:
        r0, b0 = h[i - 2] - l[i - 2], abs(c[i - 2] - o[i - 2])
        b1 = abs(c[i - 1] - o[i - 1])
        if r0 > 0 and b0 >= 0.5 * r0 and b1 <= 0.5 * b0 and rng > 0 and body >= 0.5 * rng:
            mid = (o[i - 2] + c[i - 2]) / 2
            if side == "BUY" and c[i - 2] < o[i - 2] and c[i] > o[i] and c[i] > mid:
                return "MORNING_STAR", 3
    # two-candle engulfing: the second body completely engulfs the first body
    if i >= 1:
        if side == "BUY" and c[i - 1] < o[i - 1] and c[i] > o[i] and o[i] <= c[i - 1] and c[i] >= o[i - 1]:
            return "BULL_ENGULFING", 2
        if side == "SELL" and c[i - 1] > o[i - 1] and c[i] < o[i] and o[i] >= c[i - 1] and c[i] <= o[i - 1]:
            return "BEAR_ENGULFING", 2
    # one-candle hammer / shooting star: small body, long wick on one side, little on the other
    if rng > 0 and body <= sb * rng:
        low_w, up_w = min(o[i], c[i]) - l[i], h[i] - max(o[i], c[i])
        if side == "BUY" and low_w >= lw * rng and up_w <= 0.15 * rng:
            return "HAMMER", 1
        if side == "SELL" and up_w >= lw * rng and low_w <= 0.15 * rng:
            return "SHOOTING_STAR", 1
    return None, 1
