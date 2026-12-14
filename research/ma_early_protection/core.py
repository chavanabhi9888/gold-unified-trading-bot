"""Data, entries and the two fast simulators of the early-protection study (PLAN.md). Research only: reads the bot's rule files, changes nothing."""
import ctypes
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "research" / "ma_learn_m1")]
from learn import load  # noqa: E402
from ma_demo import rules, sr  # noqa: E402

ATR_TODAY, HOLD1, CAP5, TOL = 1.8, 60, 4000, 1e-9
START = np.datetime64("2015-01-01")
COSTS = dict(low=dict(spread=0.20, slip=0.05, slip_in=0.02, comm=0.0),
             base=dict(spread=0.27, slip=0.12, slip_in=0.03, comm=0.0),
             high=dict(spread=0.40, slip=0.30, slip_in=0.08, comm=0.20))
# how a trade ended (the stop's source +10 = closed at market because the price was already through that stop)
INITIAL, EARLY, BASE, ATRSTOP, TARGET, MARKET, FORCED, THROUGH = 0, 1, 2, 3, 4, 5, 7, 10
EARLY_HOW = (EARLY, ATRSTOP, THROUGH + EARLY, THROUGH + ATRSTOP)


def lower_priority() -> None:
    try:
        ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)      # below normal: the live bot ticks every minute
    except Exception:
        pass


# ------------------------------------------------------------------ data
def prepare() -> dict:
    d = load()
    c = d.close.astype(float)
    e9, e21, cross = rules.averages(d, 9, 21)
    atr = sr.m1_atr(d)
    path = c.diff().abs().rolling(20).sum()
    vol = d.volume.astype(float)
    cross = cross.copy()
    cross[:3000] = 0
    m1 = dict(time=d.time.to_numpy(), o=d.open.to_numpy(float), h=d.high.to_numpy(float), l=d.low.to_numpy(float), c=c.to_numpy(float), e9=e9.to_numpy(), e21=e21.to_numpy(), atr=atr.to_numpy(),
              er=np.nan_to_num(((c - c.shift(20)) / path.where(path > sr.TOL)).to_numpy()), atrmed=np.nan_to_num(atr.rolling(240).median().to_numpy(), nan=np.inf),
              loud=(vol >= vol.rolling(20, min_periods=1).mean()).to_numpy(), cross=cross)
    x = d.set_index("time")
    m5 = x.resample("5min", label="left", closed="left").agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna().reset_index()
    cross5 = rules.averages(m5, 20, 50)[2]
    five = dict(frame=m5, time=m5.time.to_numpy(), end=(m5.time + pd.Timedelta(minutes=5)).to_numpy(), c=m5.close.to_numpy(float), cross=cross5, atr=rules.atr14(m5).to_numpy())
    n1 = len(d)
    # the M1 candle at whose open each M5 candle is complete, and the cross the bot would see there
    k_end = np.searchsorted(m1["time"], five["end"], side="left")
    cross_at = np.zeros(n1, np.int8)
    ok = k_end < n1
    cross_at[k_end[ok]] = cross5[ok]
    last_closed = np.searchsorted(five["end"], m1["time"], side="right") - 1
    atr5_at = np.where(last_closed >= 0, np.nan_to_num(five["atr"][np.maximum(last_closed, 0)]), 0.0)
    return dict(d=d, m1=m1, m5=five, cross_at=cross_at, atr5_at=atr5_at, k_end=k_end)


def entries_m1(P) -> dict:
    a = P["m1"]
    k = np.flatnonzero(a["cross"])
    k = k[(k + HOLD1 + 2 < len(a["c"])) & (a["time"][k] >= START)]
    unit = np.maximum(a["atr"][k], 0.01) / ATR_TODAY
    return dict(i=k, s=a["cross"][k].astype(float), unit=unit, t=a["time"][k + 1])


def swing_arrays(frame: pd.DataFrame, minutes: int) -> dict:
    out = {}
    end = (frame.time + pd.Timedelta(minutes=minutes)).to_numpy()
    for column, pick in (("low", "min"), ("high", "max")):
        roll = getattr(frame[column].rolling(2 * sr.WING + 1, center=True, min_periods=2 * sr.WING + 1), pick)()
        at = np.flatnonzero((frame[column] == roll).to_numpy())
        at = at[at + sr.WING < len(frame)]
        known, born, price = end[at + sr.WING], frame.time.to_numpy()[at].astype("datetime64[D]"), frame[column].to_numpy(float)[at]
        order = np.argsort(known, kind="stable")
        out[column] = (known[order], born[order], price[order])
    return out


def levels_at(P, i5: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Nearest support and resistance (NaN = none) of each M5 signal candle, as `sr.levels` + `sr.nearest` give them at its close."""
    f = P["m5"]
    m15 = f["frame"].set_index("time").resample("15min", label="left", closed="left").agg({"high": "max", "low": "min"}).dropna().reset_index()
    src = [swing_arrays(f["frame"], 5), swing_arrays(m15, 15)]
    dates = f["time"].astype("datetime64[D]")
    ud = np.unique(dates)
    support, resistance = np.full(len(i5), np.nan), np.full(len(i5), np.nan)
    for n, i in enumerate(i5):
        as_of, price = f["end"][i], f["c"][i]
        first = ud[max(np.searchsorted(ud, dates[i]) - 2, 0)]
        lows, highs = [], []
        for arrays in src:
            for column, bucket in (("low", lows), ("high", highs)):
                known, born, p = arrays[column]
                hi = np.searchsorted(known, as_of, side="right")
                lo = np.searchsorted(known, first.astype("datetime64[ns]"), side="left")
                bucket.append(p[lo:hi][born[lo:hi] >= first])
        lows, highs = np.concatenate(lows), np.concatenate(highs)
        below, above = lows[lows < price], highs[highs > price]
        support[n] = below.max() if len(below) else np.nan
        resistance[n] = above.min() if len(above) else np.nan
    return support, resistance


def plan_scaled(side, bid, spread, support, resistance, atr5, unit):
    """`sr.plan` for arrays, every dollar constant multiplied by `unit` (unit = 1 gives the bot's own numbers). Returns (risk, reward) in price units."""
    entry = np.where(side > 0, bid + spread, bid)
    extra = np.where(side < 0, spread, 0.0)
    behind, ahead = np.where(side > 0, support, resistance), np.where(side > 0, resistance, support)
    floor = sr.MIN_STOP * unit
    limit = np.maximum(sr.MAX_STOP_ATR * atr5, floor)
    risk = floor.copy() if isinstance(floor, np.ndarray) else np.full(len(side), floor)
    dist = side * (entry - (behind - side * sr.BUFFER * unit + extra))
    has = ~np.isnan(behind)
    risk = np.where(has & (dist > limit), limit, np.where(has & (dist >= floor), dist, risk))
    reward = np.where(np.isnan(ahead), np.nan, side * (ahead - side * sr.BUFFER * unit + extra - entry))
    reward = np.where(np.isnan(reward) | (reward < sr.MIN_TARGET * unit - TOL), sr.FALLBACK_R * risk, reward)
    return risk, reward


def entries_m5(P) -> dict:
    f, a = P["m5"], P["m1"]
    i5 = np.flatnonzero(f["cross"])
    minute = pd.DatetimeIndex(f["end"][i5]).hour * 60 + pd.DatetimeIndex(f["end"][i5]).minute
    keep = (i5 >= rules.M5_NEEDED) & (f["time"][i5] >= START) & (minute > 0) & (minute < rules.LATE_MINUTE) & (f["atr"][i5] > 0)
    i5 = i5[keep]
    j = P["k_end"][i5]
    fresh = (j < len(a["c"]) - CAP5 - 2) & (a["time"][np.minimum(j, len(a["c"]) - 1)] - f["end"][i5] <= np.timedelta64(2, "m"))
    i5, j = i5[fresh], j[fresh]
    s = f["cross"][i5].astype(float)
    unit = np.maximum(a["atr"][j - 1], 0.01) / ATR_TODAY
    support, resistance = levels_at(P, i5)
    spread = COSTS["base"]["spread"] * unit
    risk, reward = plan_scaled(s, a["o"][j], spread, support, resistance, f["atr"][i5], unit)
    return dict(i5=i5, j=j, s=s, unit=unit, risk=risk, reward=reward, support=support, resistance=resistance, t=a["time"][j])


# ------------------------------------------------------------------ models
def models(strategy: str) -> list:
    """(family, label, parameters). 'base' is the bot today."""
    out = [("baseline", "baseline", dict(kind="base"))]
    triggers = (2.0, 2.5, 3.0, 3.5, 4.0, 4.5) if strategy == "m1" else (2.0, 2.5, 3.0, 3.5)
    be_t = (2.0, 3.0, 4.0) if strategy == "m1" else (2.0, 3.0, 3.5)
    out += [("staged", f"staged +{t:g} -> +{lock:g}", dict(kind="early", T=t, L=lock)) for t in triggers for lock in (0.5, 1.0)]
    out += [("break-even", f"break-even +{t:g} -> +{b:g}", dict(kind="early", T=t, L=b)) for t in be_t for b in (0.15, 0.30, 0.50)]
    out += [("ATR", f"ATR +{t:g}, {k:g} x ATR", dict(kind="atr", T=t, k=k)) for t in ((2.0, 3.0, 4.0) if strategy == "m1" else (2.0, 3.0, 3.5)) for k in (1.0, 1.5, 2.0, 3.0)]
    return out


def _combine(stop, comps):
    """Highest candidate over the (value, source) list; returns (value, source)."""
    best, src = np.full(len(stop), -np.inf), np.zeros(len(stop), np.int8)
    for value, code in comps:
        better = value > best
        best, src = np.where(better, value, best), np.where(better, code, src)
    return best, src


# ------------------------------------------------------------------ MA 1m
def sim_m1(P, ent, model, cost, mode):
    """Every cross at once, one candle per step. Gains are measured on the side that closes the trade. mode: 'delayed' or 'instant' (see PLAN.md)."""
    a, i, s, unit = P["m1"], ent["i"], ent["s"], ent["unit"]
    n, j = len(i), i + 1
    sp, slip, slip_in, comm = (cost[x] * unit for x in ("spread", "slip", "slip_in", "comm"))
    ask = np.where(s < 0, sp, 0.0)
    entry = a["o"][j] + np.where(s > 0, sp, 0.0) + s * slip_in
    stop, target = (-ent["stop0"] if "stop0" in ent else np.full(n, -6.0) * unit), np.full(n, 60.0) * unit            # stop0 = own first stop distance (price units), used by research/ma_atr_stop_10d
    best, armed = np.full(n, -np.inf), np.zeros(n, bool)
    src = np.zeros(n, np.int8)
    alive = np.ones(n, bool)
    exit_k, net, mfe, how = j.copy(), np.zeros(n), np.zeros(n), np.zeros(n, np.int8)

    def finish(mask, value, k, code):
        mask = mask & alive
        net[mask], exit_k[mask] = value[mask], k[mask]
        how[mask] = np.broadcast_to(code, n)[mask] if np.ndim(code) else code
        alive[mask] = False

    for step in range(HOLD1):
        if not alive.any():
            break
        k = j + step
        g = lambda price: s * (price + ask - entry)
        adverse, favour = g(np.where(s > 0, a["l"][k], a["h"][k])), g(np.where(s > 0, a["h"][k], a["l"][k]))
        opened, close = g(a["o"][k]), g(a["c"][k])
        finish(adverse <= stop, np.minimum(opened, stop) - slip - comm, k, src)
        hit = alive & (favour >= target)
        mfe[hit] = np.maximum(mfe[hit], target[hit])
        finish(hit, target - comm, k, TARGET)
        best = np.where(alive, np.maximum(best, favour), best)
        mfe = np.where(alive, np.maximum(mfe, favour), mfe)
        armed |= alive & (best >= 5.0 * unit - TOL)
        if step == HOLD1 - 1:
            finish(alive, close - slip - comm, k, MARKET)
            break
        line = (s * a["er"][k] >= sr.M1_STRONG_EFFICIENCY) & (a["atr"][k] >= a["atrmed"][k] - sr.TOL)
        trend = (s * (a["e9"][k] - a["e21"][k]) > 0) & (s * (a["c"][k] - a["e21"][k]) > 0)
        leave = armed & alive & ~line & ~trend
        finish(leave, g(a["o"][k + 1]) - slip - comm, k + 1, MARKET)
        line_level = np.where(s > 0, a["e9"][k], a["e21"][k]) - s * sr.M1_LINE_GAP * unit
        loud_level = a["e21"][k] - s * sr.M1_LOOSE_ATR * a["atr"][k]
        step_stop = np.where(line, g(line_level), np.where(a["loud"][k], g(loud_level), best - sr.M1_WEAK_BEHIND * unit))
        comps = [(np.where(armed, sr.M1_FIRST_LOCK * unit, -np.inf), BASE), (np.where(armed & (close > step_stop), step_stop, -np.inf), BASE)]
        if model["kind"] == "early":
            comps.append((np.where(best >= model["T"] * unit - TOL, model["L"] * unit, -np.inf), EARLY))
        elif model["kind"] == "atr":
            comps.append((np.where(best >= model["T"] * unit - TOL, best - model["k"] * a["atr"][k], -np.inf), ATRSTOP))
        cand, code = _combine(stop, comps)
        upd = alive & (cand > stop + 1e-12)
        through = upd & (close <= cand)
        finish(through, (cand if mode == "instant" else close) - slip - comm, k, np.where(mode == "instant", code, THROUGH + code))
        move = upd & alive
        stop, src = np.where(move, cand, stop), np.where(move, code, src)
    return dict(j=j, exit_k=exit_k, net=net / unit, mfe=mfe / unit, how=how, hold=exit_k - j + 1, unit=unit)


# ------------------------------------------------------------------ MA 5m (M1 candles, bot rules of 3 Dec 2026)
def sim_m5(P, ent, model, cost, mode):
    a, j, s, unit = P["m1"], ent["j"], ent["s"], ent["unit"]
    risk, reward = ent["risk"], ent["reward"]
    n, nm = len(j), len(a["c"])
    sp, slip, slip_in, comm = (cost[x] * unit for x in ("spread", "slip", "slip_in", "comm"))
    ask = np.where(s < 0, sp, 0.0)
    entry = a["o"][j] + np.where(s > 0, sp, 0.0) + s * slip_in
    stop, target = -risk.copy(), reward.copy()
    best, prev_gap = np.full(n, -np.inf), np.full(n, np.inf)
    src = np.zeros(n, np.int8)
    alive = np.ones(n, bool)
    exit_k, net, mfe, how = j.copy(), np.zeros(n), np.zeros(n), np.zeros(n, np.int8)
    for step in range(CAP5):
        u = np.flatnonzero(alive)
        if not len(u):
            break
        k = np.minimum(j[u] + step, nm - 1)
        su, un, ak, en = s[u], unit[u], ask[u], entry[u]
        g = lambda price: su * (price + ak - en)
        adverse, favour = g(np.where(su > 0, a["l"][k], a["h"][k])), g(np.where(su > 0, a["h"][k], a["l"][k]))
        opened, close = g(a["o"][k]), g(a["c"][k])
        sl_u, cm_u = slip[u], comm[u]
        done = np.zeros(len(u), bool)

        def finish(mask, value, code, at=None):
            mask = mask & ~done
            t = u[mask]
            net[t], exit_k[t] = value[mask], (k if at is None else at)[mask]
            how[t] = np.broadcast_to(code, len(u))[mask] if np.ndim(code) else code
            alive[t] = False
            done[mask] = True

        opp = (P["cross_at"][k] == -su) & (k > j[u])
        finish(opp, opened - sl_u - cm_u, MARKET)
        finish(adverse <= stop[u], np.minimum(opened, stop[u]) - sl_u - cm_u, src[u])
        hit = ~done & (favour >= target[u])
        mfe[u[hit]] = np.maximum(mfe[u[hit]], target[u][hit])
        finish(hit, target[u] - cm_u, TARGET)
        live = ~done
        t = u[live]
        best[t] = np.maximum(best[t], favour[live])
        mfe[t] = np.maximum(mfe[t], favour[live])
        if step == CAP5 - 1 or (k == nm - 1).any():
            finish((step == CAP5 - 1) | (k == nm - 1), close - sl_u - cm_u, FORCED)
            if step == CAP5 - 1:
                break
        # target extension: the first check inside the last quarter of the first stop distance
        thr = sr.M5_TP_NEAR_R * risk[u]
        gap = target[u] - favour
        zone = ~done & (prev_gap[u] > thr + TOL) & (gap >= 0) & (gap <= thr + TOL)
        target[u[zone]] += sr.M5_TP_EXTENSION_R * risk[u][zone]
        prev_gap[u[~done]] = (target[u] - close)[~done]
        # protective stops, effective from the next candle
        bu = best[u]
        comps = [(np.where(bu >= sr.M5_LOCK_START * un - TOL, np.maximum(sr.M5_LOCK_MIN * un, bu - sr.M5_TRAIL * un), -np.inf), BASE)]
        if model["kind"] == "early":
            comps.append((np.where(bu >= model["T"] * un - TOL, model["L"] * un, -np.inf), EARLY))
        elif model["kind"] == "atr":
            comps.append((np.where(bu >= model["T"] * un - TOL, bu - model["k"] * P["atr5_at"][k], -np.inf), ATRSTOP))
        cand, code = _combine(stop[u], comps)
        upd = ~done & (cand > stop[u] + 1e-12)
        through = upd & (close <= cand)
        finish(through, (cand if mode == "instant" else close) - sl_u - cm_u, np.where(mode == "instant", code, THROUGH + code))
        move = upd & ~done
        stop[u[move]], src[u[move]] = cand[move], code[move]
    return dict(j=j, exit_k=exit_k, net=net / unit, mfe=mfe / unit, how=how, hold=exit_k - j + 1, unit=unit)
