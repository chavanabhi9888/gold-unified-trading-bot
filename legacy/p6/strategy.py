"""
Support / Resistance + Volume strategy.

LEVELS
    1. Swing highs and swing lows on several timeframes (config.SR_TIMEFRAMES, lowest
       first: M15 -> H1 -> H4 -> D1), used once touched at least MIN_TOUCHES times.
    2. IMPULSE levels: the extreme of a big candle (range >= IMPULSE_ATR x ATR) - the low
       of a big red candle, the high of a big green candle. Valid immediately.
    Roles (config.ROLE_BY_BREAK): a level starts as support (swing low, red base candle) or
    resistance (swing high, green top candle) and KEEPS that role until a CONFIRMED break -
    BREAK_CLOSES consecutive M15 closes beyond its zone. Only then does it flip (a broken
    support becomes resistance and the reverse). Until then it is never the "next" level of
    the opposite kind. With ROLE_BY_BREAK False the role is simply position vs price.

CASCADE
    For every closed entry candle (config.ENTRY_TF) the timeframes are checked from the
    lowest up (M15, then H1, H4, D1). The first one that gives a confirmed setup is used.

TREND FILTER (config.TREND_FILTER; version B on, version A off)
    Last CLOSED H1 candle above its EMA 200 -> only BUY setups; below -> only SELL setups.
    Closed candles only, aligned so an unfinished H1 candle is never seen (trend_direction).

SETUPS (closed entry candle)
    BOUNCE    (BUY)  : candle tests support and closes back above it, STRONG volume
                       (>= VOL_MULT x average), any candle colour.
    REJECTION (SELL) : candle tests resistance and closes back below it, WEAK volume
                       (< VOL_WEAK x average), any candle colour.
    BREAKOUT  (BUY)  : a candle closed above resistance with HIGH volume (>= VOL_MULT), the
                       next candle is green, closes above the level and never trades back below it.
    BREAKDOWN (SELL) : mirror of breakout through support (red confirmation candle).

LEVELS OF THE TRADE
    Entry = signal candle close (+ spread for buys, since buys fill at ask)
    SL    = beyond the support/resistance zone and the signal candle's extreme (+ SL_BUFFER)
    TP    = the NEXT opposite level (resistance for buys, support for sells).
            Skipped if that level is closer than MIN_RR x risk.
            If it is further than MAX_TARGET_R x risk, TP is capped there (0 = no cap).
            If no level exists at all, falls back to RISK_REWARD x risk.
    Stop-size filter: risk must be >= MIN_SL_ATR x ATR of the entry timeframe (0 = off),
            so stops are never inside normal candle noise (scale-free, unlike the $ limits).
"""
import numpy as np
import pandas as pd

import config
import patterns

TF_MINUTES = {"M1": 1, "M5": 5, "M15": 15, "M30": 30, "H1": 60, "H4": 240, "D1": 1440}


# ---------------- levels ----------------
def swing_levels(df, tf):
    """All confirmed swing highs/lows of one timeframe as arrays (no look-ahead:
    a swing is only 'available' after SWING_BARS candles have closed after it)."""
    n = config.SWING_BARS
    w = 2 * n + 1
    h, l, c = df["high"], df["low"], df["close"]
    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1 / 14, adjust=False).mean().to_numpy()
    hi_flag = (h == h.rolling(w, center=True).max()).to_numpy()
    lo_flag = (l == l.rolling(w, center=True).min()).to_numpy()
    hv, lv, times = h.to_numpy(), l.to_numpy(), df["time"].to_numpy()

    price, born, conf, impulse, side0 = [], [], [], [], []      # side0: +1 resistance, -1 support (role at birth)
    for j in range(n, len(df) - n):
        if hi_flag[j]:
            price.append(hv[j]); born.append(times[j]); conf.append(j + n); impulse.append(False); side0.append(1)
        if lo_flag[j]:
            price.append(lv[j]); born.append(times[j]); conf.append(j + n); impulse.append(False); side0.append(-1)

    # impulse candles: base of a big red candle (its low) / top of a big green one (its high)
    o, cl = df["open"].to_numpy(), c.to_numpy()
    atr_prev = pd.Series(atr).shift(1).to_numpy()
    for j in range(15, len(df)):
        rng = hv[j] - lv[j]
        if rng >= config.IMPULSE_ATR * atr_prev[j] and abs(cl[j] - o[j]) >= 0.6 * rng:
            price.append(lv[j] if cl[j] < o[j] else hv[j])
            born.append(times[j]); conf.append(j); impulse.append(True)
            side0.append(-1 if cl[j] < o[j] else 1)            # red base = support, green top = resistance
    if not price:
        return None

    order = np.argsort(np.array(conf), kind="stable")          # oldest confirmation first
    price = np.array(price)[order]
    conf = np.array(conf)[order]
    born = np.array(born)[order]
    impulse = np.array(impulse)[order]
    side0 = np.array(side0)[order]
    tf_min = TF_MINUTES[tf]
    tol = np.clip(atr[conf] * config.ZONE_ATR, config.ZONE_MIN, config.ZONE_MAX)
    touches = np.array([1 + int((np.abs(price[:k] - price[k]) <= tol[k]).sum())
                        for k in range(len(price))])
    touches = np.where(impulse, np.maximum(touches, config.MIN_TOUCHES), touches)
    return {
        "tf": tf, "price": price, "lo": price - tol, "hi": price + tol, "touches": touches,
        "born": born, "side0": side0,
        "avail": times[conf] + np.timedelta64(tf_min, "m"),
        "max_age": np.timedelta64(config.LEVEL_MAX_AGE * tf_min, "m"),
    }


BIG = 10 ** 9


def _attach_flips(lv, entry_df):
    """Role changes of every level. A level keeps its role (support / resistance) until a
    CONFIRMED break: config.BREAK_CLOSES consecutive entry-timeframe closes beyond its zone
    (above the zone for a resistance, below it for a support). Then it flips (support ->
    resistance, resistance -> support) and the same rule applies again.
    lv["flips"][k] = the entry-candle indexes at which level k flipped (BIG = never).
    A flip is stamped on the candle that completes the confirmation, so using only flips
    with index < i for candle i never looks ahead."""
    t, c = entry_df["time"].to_numpy(), entry_df["close"].to_numpy()
    N, F = config.BREAK_CLOSES, 6
    K = len(lv["price"])
    flips = np.full((K, F), BIG, dtype=np.int64)
    start = np.searchsorted(t, lv["avail"], side="left")
    max_bars = int(lv["max_age"] / np.timedelta64(TF_MINUTES[config.ENTRY_TF], "m")) + 2
    for k in np.flatnonzero(lv["touches"] >= config.MIN_TOUCHES):      # only levels that can be used
        s, end, role = int(start[k]), min(len(c), int(start[k]) + max_bars), int(lv["side0"][k])
        for f in range(F):
            if s > end - N:
                break
            seg = c[s:end]
            beyond = (seg > lv["hi"][k]) if role > 0 else (seg < lv["lo"][k])
            m = len(seg) - N + 1
            both = beyond[:m].copy()
            for d in range(1, N):
                both &= beyond[d:m + d]
            if not both.any():
                break
            idx = s + int(np.argmax(both)) + N - 1                    # candle that confirms the break
            flips[k, f] = idx
            role, s = -role, idx + 1
    lv["flips"] = flips


def build_levels(candles):
    """candles = {tf: closed-candle DataFrame}. Returns level sets, lowest timeframe first."""
    out = []
    for tf in config.SR_TIMEFRAMES:
        if tf in candles:
            lv = swing_levels(candles[tf], tf)
            if lv is not None:
                _attach_flips(lv, candles[config.ENTRY_TF])
                out.append(lv)
    return out


def _role(lv, idx, i):
    """Role (+1 resistance / -1 support) of levels `idx` just before entry candle i closes."""
    return lv["side0"][idx] * np.where((lv["flips"][idx] < i).sum(axis=1) % 2 == 0, 1, -1)


def _valid(lv, t):
    return ((lv["avail"] <= t) & (t - lv["born"] <= lv["max_age"])
            & (lv["touches"] >= config.MIN_TOUCHES))


def describe_levels(df, levels):
    """Nearest support below and resistance above price, lowest timeframe first."""
    price = df["close"].iloc[-1]
    t = df["time"].iloc[-1].to_datetime64() + np.timedelta64(TF_MINUTES[config.ENTRY_TF], "m")
    sup = res = None
    for lv in levels:
        ok = _valid(lv, t)
        if config.ROLE_BY_BREAK:      # a level keeps its role until a confirmed break
            idx = np.flatnonzero(ok)
            role = _role(lv, idx, len(df))
            below = lv["price"][idx[(role < 0) & (lv["price"][idx] < price)]]
            above = lv["price"][idx[(role > 0) & (lv["price"][idx] > price)]]
        else:
            below = lv["price"][ok & (lv["price"] < price)]
            above = lv["price"][ok & (lv["price"] > price)]
        if sup is None and len(below):
            sup = f"{below.max():.2f} ({lv['tf']})"
        if res is None and len(above):
            res = f"{above.min():.2f} ({lv['tf']})"
    return f"S {sup or '-'} | R {res or '-'}"


# ---------------- signals ----------------
def _next_level(levels, t, side, entry, gap, i):
    """Nearest valid level beyond the entry in the trade direction (all timeframes).
    BUY -> nearest RESISTANCE zone above (its lower edge); SELL -> nearest SUPPORT below
    (its upper edge). With ROLE_BY_BREAK a level only counts as resistance / support while
    it holds that role (not flipped by a confirmed break). Levels closer than `gap` are the
    entry zone itself and are ignored."""
    best = None
    for lv in levels:
        ok = _valid(lv, t)
        if side == "BUY":
            idx = np.flatnonzero(ok & (lv["lo"] > entry + gap))
            if config.ROLE_BY_BREAK and len(idx):
                idx = idx[_role(lv, idx, i) > 0]
            if len(idx):
                k = idx[np.argmin(lv["lo"][idx])]
                if best is None or lv["lo"][k] < best[0]:
                    best = (lv["lo"][k], lv["price"][k], lv["tf"])
        else:
            idx = np.flatnonzero(ok & (lv["hi"] < entry - gap))
            if config.ROLE_BY_BREAK and len(idx):
                idx = idx[_role(lv, idx, i) < 0]
            if len(idx):
                k = idx[np.argmax(lv["hi"][idx])]
                if best is None or lv["hi"][k] > best[0]:
                    best = (lv["hi"][k], lv["price"][k], lv["tf"])
    return best


def trend_direction(entry_df, trend_df):
    """+1 / -1 / 0 for every entry candle: is the last CLOSED trend-timeframe candle above /
    below its EMA (config.TREND_TF, config.TREND_EMA)?  0 = not enough history.

    No look-ahead: a trend candle only counts once it has fully closed
    (close_time = open time + its length) at or before the moment the entry candle closes
    (the moment the order would be sent). An unfinished H1 candle is never used."""
    t = trend_df[["time", "close"]].copy().reset_index(drop=True)
    t["ema"] = ema(t["close"], config.TREND_EMA)
    t["dir"] = np.select([t["close"] > t["ema"], t["close"] < t["ema"]], [1, -1], default=0)
    t.loc[t.index[:config.TREND_EMA], "dir"] = 0             # EMA not warmed up yet
    t["close_time"] = t["time"] + pd.Timedelta(minutes=TF_MINUTES[config.TREND_TF])
    e = pd.DataFrame({"close_time": entry_df["time"] + pd.Timedelta(minutes=TF_MINUTES[config.ENTRY_TF])})
    merged = pd.merge_asof(e, t[["close_time", "dir"]], on="close_time", direction="backward")
    return merged["dir"].fillna(0).to_numpy().astype(int)


def htf_direction(entry_df, htf_df):
    """+1 / -1 / 0 per entry candle: last CLOSED higher-timeframe candle (config.HTF_TF) above / below its
    EMA (config.HTF_EMA). Same no-look-ahead alignment as trend_direction()."""
    t = htf_df[["time", "close"]].copy().reset_index(drop=True)
    t["ema"] = ema(t["close"], config.HTF_EMA)
    t["dir"] = np.select([t["close"] > t["ema"], t["close"] < t["ema"]], [1, -1], default=0)
    t.loc[t.index[:config.HTF_EMA], "dir"] = 0
    t["close_time"] = t["time"] + pd.Timedelta(minutes=TF_MINUTES[config.HTF_TF])
    e = pd.DataFrame({"close_time": entry_df["time"] + pd.Timedelta(minutes=TF_MINUTES[config.ENTRY_TF])})
    merged = pd.merge_asof(e, t[["close_time", "dir"]], on="close_time", direction="backward")
    return merged["dir"].fillna(0).to_numpy().astype(int)


def ema(series, period):
    return series.ewm(span=period, adjust=False).mean()


_SR_INFO = {
    "BOUNCE": ("Support bounce", "candle tested support {lvl:.2f} and closed back above it on STRONG volume"),
    "REJECTION": ("Resistance rejection", "candle tested resistance {lvl:.2f} and closed back below it on WEAK volume"),
    "BREAKOUT": ("Resistance breakout", "high-volume close above resistance {lvl:.2f}, confirmed by the next green candle"),
    "BREAKDOWN": ("Support breakdown", "high-volume close below support {lvl:.2f}, confirmed by the next red candle"),
    "BULL_ENGULFING": ("Bullish Engulfing at support", "bullish engulfing completed at support {lvl:.2f}, closed back above the zone"),
    "BEAR_ENGULFING": ("Bearish Engulfing at resistance", "bearish engulfing completed at resistance {lvl:.2f}, closed back below the zone"),
    "HAMMER": ("Hammer at support", "hammer (small body, long lower wick) at support {lvl:.2f}, closed back above the zone"),
    "SHOOTING_STAR": ("Shooting Star at resistance", "shooting star (small body, long upper wick) at resistance {lvl:.2f}, closed back below the zone"),
    "MORNING_STAR": ("Morning Star at support", "morning star (3 candles) completed at support {lvl:.2f}, closed back above the zone"),
}


def _setup(lv, levels, i, t, o, h, l, c, v, vol_ma, spread, trend, atr):
    """Best valid setup on candle i for one timeframe's levels, or None.
    trend = +1 only BUY allowed, -1 only SELL allowed, 0 nothing (H1 EMA filter);
    pass None to switch the filter off."""
    ok = _valid(lv, t[i])
    if not ok.any():
        return None
    P, lo, hi, tc = lv["price"], lv["lo"], lv["hi"], lv["touches"]
    vol_now = v[i] >= config.VOL_MULT * vol_ma[i]
    vol_prev = v[i - 1] >= config.VOL_MULT * vol_ma[i - 1]
    # Confirmation: bounce / rejection accept any candle colour (the volume rule decides);
    # a breakout needs a green confirmation candle, a breakdown a red one.
    buy_trend = trend is None or trend > 0          # H1 EMA filter (None = filter off)
    sell_trend = trend is None or trend < 0
    reject_vol = v[i] < config.VOL_WEAK * vol_ma[i]

    # Volume rules: BOUNCE needs STRONG volume; REJECTION needs WEAK volume;
    # BREAKOUT/BREAKDOWN need HIGH volume on the candle that broke the level.
    # `want` = the role the level must hold BEFORE this candle (ROLE_BY_BREAK): a bounce needs a
    # support, a rejection a resistance; a breakout needs a resistance that is about to break,
    # a breakdown a support about to break. (The break completes on candle i, so the flip is
    # not yet counted.)
    setups = []
    if buy_trend and vol_now:
        setups.append(("BOUNCE", "BUY", ok & (l[i] <= hi) & (c[i] > hi) & (c[i - 1] > P), -1, 1))
    if sell_trend and reject_vol:
        setups.append(("REJECTION", "SELL", ok & (h[i] >= lo) & (c[i] < lo) & (c[i - 1] < P), 1, 1))
    if c[i] > o[i] and buy_trend and vol_prev:
        setups.append(("BREAKOUT", "BUY",
                       ok & (c[i - 1] > hi) & (c[i - 2] <= hi) & (c[i] > hi) & (l[i] > P), 1, 1))
    if c[i] < o[i] and sell_trend and vol_prev:
        setups.append(("BREAKDOWN", "SELL",
                       ok & (c[i - 1] < lo) & (c[i - 2] >= lo) & (c[i] < lo) & (h[i] < P), -1, 1))

    # Candlestick patterns AT a level (Groww definitions, see patterns.candle_pattern): the pattern
    # must complete at a support (buy) or resistance (sell); no volume condition.
    if config.CANDLE_PATTERNS_ENABLED:
        for side_, tr_ok, want_ in (("BUY", buy_trend, -1), ("SELL", sell_trend, 1)):
            if not tr_ok:
                continue
            nm, span = patterns.candle_pattern(side_, o, h, l, c, i)
            if nm is None or (config.CANDLE_ACTIVE != "ALL" and nm not in config.CANDLE_ACTIVE):
                continue
            if side_ == "BUY":
                m = ok & (l[i - span + 1:i + 1].min() <= hi) & (c[i] > hi)
            else:
                m = ok & (h[i - span + 1:i + 1].max() >= lo) & (c[i] < lo)
            setups.append((nm, side_, m, want_, span))

    for name, side, mask, want, span in setups:
        idx = np.flatnonzero(mask)
        if config.ROLE_BY_BREAK and len(idx):
            idx = idx[_role(lv, idx, i) == want]
        for k in idx[np.argsort(-tc[idx], kind="stable")]:      # strongest level first
            if side == "BUY":
                entry = c[i] + spread
                sl = min(l[i - span + 1:i + 1].min(), lo[k]) - config.SL_BUFFER   # below the zone / pattern low
                risk = entry - sl
            else:
                entry = c[i]
                sl = max(h[i - span + 1:i + 1].max(), hi[k]) + config.SL_BUFFER   # above the zone / pattern high
                risk = sl - entry
            if not (config.MIN_SL <= risk <= config.MAX_SL):
                continue
            if config.MIN_SL_ATR and not risk >= config.MIN_SL_ATR * atr[i]:
                continue                                       # stop inside normal noise (and spread is large vs risk)
            nxt = _next_level(levels, t[i], side, entry, (hi[k] - lo[k]) + 0.5, i)
            if nxt:                                            # target = next opposite level
                tp, target, target_tf = nxt
                reward = tp - entry if side == "BUY" else entry - tp
                if reward < config.MIN_RR * risk:
                    continue                                   # wall too close: bad R:R
                if config.MAX_TARGET_R and reward > config.MAX_TARGET_R * risk:
                    reward = config.MAX_TARGET_R * risk        # next level too far: take profit sooner
                    tp = entry + reward if side == "BUY" else entry - reward
                    target_tf = "cap"
            else:
                reward = config.RISK_REWARD * risk
                tp = entry + reward if side == "BUY" else entry - reward
                target, target_tf = tp, "fixed"
            label, trig = _SR_INFO.get(name, (name.replace("_", " ").title() + " at level", "pattern completed at the level"))
            return dict(side=side, mode=name, entry=entry, sl=sl, tp=tp, risk=risk,
                        rr=reward / risk, target=target, target_tf=target_tf,
                        level=P[k], tf=lv["tf"], touches=int(tc[k]),
                        vol_x=v[i] / vol_ma[i] if vol_ma[i] else 0.0,
                        pattern=label, kind="S/R", why=f"{lv['tf']} level {P[k]:.2f}, {int(tc[k])} touches",
                        trigger_text=trig.format(lvl=P[k]),
                        sl_text=f"beyond the zone / pattern extreme (+${config.SL_BUFFER})",
                        tp_text=("next opposite support/resistance level" if target_tf != "cap"
                                 else f"next level, capped at {config.MAX_TARGET_R:g}R"))
    return None


def find_signals(df, levels, spread, trend_df=None, htf_df=None):
    """df = CLOSED entry candles (needs open/high/low/close/tick_volume).
    levels = build_levels(...). trend_df = CLOSED candles of config.TREND_TF (used when
    config.TREND_FILTER is True). htf_df = CLOSED candles of config.HTF_TF (used when config.HTF_FILTER is True).
    One signal per candle at most."""
    trend = trend_direction(df, trend_df) if (config.TREND_FILTER and trend_df is not None) else None
    t = df["time"].to_numpy()
    o, h, l, c = (df[k].to_numpy() for k in ("open", "high", "low", "close"))
    v = df["tick_volume"].to_numpy().astype(float)
    vol_ma = pd.Series(v).rolling(config.VOL_WINDOW).mean().shift(1).to_numpy()
    prev_c = pd.Series(c).shift()
    tr = pd.concat([pd.Series(h - l), (pd.Series(h) - prev_c).abs(), (pd.Series(l) - prev_c).abs()], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1 / config.ATR_PERIOD, adjust=False).mean().to_numpy()   # ATR of the entry timeframe
    signals, last_fired = [], {}

    for i in range(config.VOL_WINDOW + 2, len(df)):
        for lv in levels:                       # M15 -> H1 -> H4 -> D1
            sig = _setup(lv, levels, i, t, o, h, l, c, v, vol_ma, spread,
                         None if trend is None else trend[i], atr)
            if not sig:
                continue
            key = (sig["tf"], round(sig["level"], 1))
            if i - last_fired.get(key, -10**9) < config.SIGNAL_COOLDOWN:
                continue                        # this level already fired a moment ago
            last_fired[key] = i
            if sig["tf"] in config.BLOCK_ENTRY_TFS:
                break                           # entry blocked: levels of this timeframe still serve as TP targets
            for k in ("entry", "sl", "tp", "risk", "level", "vol_x", "rr", "target"):
                sig[k] = round(float(sig[k]), 2)
            sig.update(index=i, time=df["time"].iloc[i])
            signals.append(sig)
            break                               # lowest timeframe with a setup wins

    if config.PATTERNS_ENABLED:                 # chart patterns (W/M, H&S, triangles, flags ...) - see patterns.py
        taken = {s["index"] for s in signals}
        for ps in patterns.find_pattern_signals(df, atr, spread, trend, vol_ma):
            if ps["index"] not in taken:
                signals.append(ps)
                taken.add(ps["index"])
        signals.sort(key=lambda s: s["index"])

    if config.HTF_FILTER and htf_df is not None:    # trade only with the daily trend (BUY above / SELL below its EMA)
        d = htf_direction(df, htf_df)
        signals = [s for s in signals if (s["side"] == "BUY" and d[s["index"]] > 0) or (s["side"] == "SELL" and d[s["index"]] < 0)]
    if getattr(config, "MIN_CLOSE_POS", 0) > 0:    # version P9b: the signal candle must CLOSE in the trade's favourable part of its range
        hh, ll, cc = (df[k].to_numpy() for k in ("high", "low", "close"))

        def _pos(s):
            j = s["index"]
            rng = max(hh[j] - ll[j], 1e-9)
            return (cc[j] - ll[j]) / rng if s["side"] == "BUY" else (hh[j] - cc[j]) / rng
        signals = [s for s in signals if _pos(s) >= config.MIN_CLOSE_POS]
    return signals
