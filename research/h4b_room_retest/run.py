"""h4b room check / break-and-retest test (PLAN.md). Research only: reads candles, writes reports/h4b_room_retest/REPORT.md. No order."""
import sys
from datetime import timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
CACHE = ROOT / "work" / "h4b_rt_m5.parquet"
OUT = ROOT / "reports" / "h4b_room_retest" / "REPORT.md"
SERVER, NY, UTC = ZoneInfo("Europe/Athens"), ZoneInfo("America/New_York"), ZoneInfo("UTC")
SPREAD, SLIP, ATR_MULT, TP_R, TRAIL, HOLD, ROOM, WAIT = 0.26, 0.10, 2.0, 3.0, 0.35, 96, 10.0, 24


def load() -> pd.DataFrame:
    if CACHE.exists():
        return pd.read_parquet(CACHE)
    import MetaTrader5 as mt5
    from gold_unified.lock import FileLock
    with FileLock(ROOT / "work" / "mt5.lock", wait_s=180):
        if not mt5.initialize(path="C:/Program Files/XMTrading MT5/terminal64.exe"):
            raise SystemExit(f"MT5 init failed {mt5.last_error()}")
        r = mt5.copy_rates_from_pos("GOLD", mt5.TIMEFRAME_M5, 1, 30000)
        mt5.shutdown()
    d = pd.DataFrame(r)
    d["time"] = pd.to_datetime(d.time, unit="s")                     # server clock, naive
    d = d[["time", "open", "high", "low", "close"]]
    CACHE.parent.mkdir(exist_ok=True)
    d.to_parquet(CACHE)
    return d


def prepare(d: pd.DataFrame) -> pd.DataFrame:
    d = d.sort_values("time").reset_index(drop=True)
    pc = d.close.shift(1)
    d["atr"] = pd.concat([d.high - d.low, (d.high - pc).abs(), (d.low - pc).abs()], axis=1).max(axis=1).ewm(alpha=1 / 14, adjust=False).mean()
    utc = d.time.dt.tz_localize(SERVER, ambiguous="NaT", nonexistent="NaT").dt.tz_convert(UTC)
    d["date"], d["mins"] = utc.dt.date, utc.dt.hour * 60 + utc.dt.minute
    ny = utc.dt.tz_convert(NY)
    d["ny_min"] = ny.dt.hour * 60 + ny.dt.minute
    # stand-in levels from the previous SERVER day
    d["sday"] = d.time.dt.date
    day = d.groupby("sday").agg(h=("high", "max"), l=("low", "min"), c=("close", "last"))
    p = (day.h + day.l + day.c) / 3
    lv = pd.DataFrame({"pdh": day.h, "pdl": day.l, "P": p, "R1": 2 * p - day.l, "S1": 2 * p - day.h, "R2": p + day.h - day.l, "S2": p - (day.h - day.l)}).shift(1)
    return d.join(lv, on="sday")


LEVELS = ("pdh", "pdl", "P", "R1", "S1", "R2", "S2")


def room_blocked(row, fill: float, side: int) -> bool:
    for k in LEVELS:
        v = row[k]
        if pd.notna(v) and 0 < side * (v - fill) <= ROOM:
            return True
    return False


def breakouts(d: pd.DataFrame) -> list:
    """(breakout index, side, range_hi, range_lo, window mask end index list) per session/direction, long hours."""
    out = []
    for _, g in d.dropna(subset=["date"]).groupby("date", sort=True):
        for sess, a, b in (("london", 420, 480), ("new_york", 810, 870)):
            rng = g[(g.mins >= a) & (g.mins < b)]
            if not len(rng):
                continue
            hi, lo = rng.high.max(), rng.low.min()
            win = g[(g.mins >= b) & (g.mins < 810)] if sess == "london" else g[(g.mins >= b) & (g.ny_min < 16 * 60) & (g.ny_min >= 9 * 60)]
            for side, beyond in ((1, win.close > hi), (-1, win.close < lo)):
                if beyond.any():
                    i = int(win.index[beyond.to_numpy().argmax()])
                    out.append(dict(i=i, side=side, hi=hi, lo=lo, win=set(win.index.tolist())))
    return sorted(out, key=lambda x: x["i"])


def retest_index(d, b) -> int | None:
    side, hi, lo = b["side"], b["hi"], b["lo"]
    edge = hi if side > 0 else lo
    for k in range(b["i"] + 1, min(b["i"] + 1 + WAIT, len(d))):
        if k not in b["win"]:
            return None
        o, h, l, c = d.open.iat[k], d.high.iat[k], d.low.iat[k], d.close.iat[k]
        if (side > 0 and c < lo) or (side < 0 and c > hi):
            return None                                                   # closed on the opposite side first: cancelled
        touched = l <= edge if side > 0 else h >= edge
        if touched and side * (c - edge) > 0 and side * (c - o) > 0:
            return k
    return None


def trade(d, i: int, side: int, room: bool):
    t, o, h, l, c, atr = d.time.to_numpy(), d.open.to_numpy(), d.high.to_numpy(), d.low.to_numpy(), d.close.to_numpy(), d.atr.to_numpy()
    j = i + 1
    if j >= len(t) or t[j] - t[i] != np.timedelta64(5, "m"):
        return None
    closes = pd.Timestamp(t[i]) + timedelta(minutes=5)
    if closes.hour * 60 + closes.minute >= 1410:
        return None
    risk = ATR_MULT * atr[i]
    fill = o[j] + side * SLIP + (SPREAD if side > 0 else 0.0)
    if room and room_blocked(d.iloc[j], fill, side):
        return "skipped"
    stop, tp, best = fill - side * risk, fill + side * TP_R * risk, fill
    for k in range(j, min(j + HOLD, len(t))):
        ex = 0.0 if side > 0 else SPREAD
        worst, fav = (l[k] if side > 0 else h[k]) + ex, (h[k] if side > 0 else l[k]) + ex
        if (worst - stop) * side <= 0:
            gap = (o[k] + ex - stop) * side < 0
            px = (o[k] + ex if gap else stop) - side * SLIP
            return dict(bar=pd.Timestamp(t[i]), pnl=(px - fill) * side, how="stop")
        if (fav - tp) * side >= 0:
            return dict(bar=pd.Timestamp(t[i]), pnl=(tp - fill) * side, how="target")
        best = max(best, fav) if side > 0 else min(best, fav)
        if (best - fill) * side >= risk:
            ns, nt = best - side * TRAIL * risk, best + side * 2.0 * risk
            if (ns - stop) * side > 0:
                stop = ns
            if (nt - tp) * side > 0:
                tp = nt
        end = pd.Timestamp(t[k]) + timedelta(minutes=5)
        flat = end.hour * 60 + end.minute >= 1435 or (k + 1 < len(t) and t[k + 1] - t[k] >= np.timedelta64(60, "m"))
        if flat or k == min(j + HOLD, len(t)) - 1:
            return dict(bar=pd.Timestamp(t[i]), pnl=(c[k] + ex - fill) * side, how="time")
    return None


def stats(rows, mid):
    t = pd.DataFrame(rows)
    if t.empty:
        return dict(n=0, win=0, net=0, pf=0, h1=0, h2=0, dd=0)
    pos, neg = t.pnl[t.pnl > 0].sum(), -t.pnl[t.pnl < 0].sum()
    eq = t.pnl.cumsum()
    return dict(n=len(t), win=100 * (t.pnl > 0).mean(), net=t.pnl.sum(), pf=pos / neg if neg else float("inf"),
                h1=t.pnl[t.bar < mid].sum(), h2=t.pnl[t.bar >= mid].sum(), dd=(eq.cummax() - eq).max())


def main():
    d = prepare(load())
    start = d.time.iloc[0] + pd.Timedelta(days=3)
    bos = [b for b in breakouts(d) if d.time.iat[b["i"]] >= start]
    first, last = d.time[d.time >= start].iloc[0], d.time.iloc[-1]
    mid = first + (last - first) / 2
    res, skipped, no_retest = {}, {}, 0
    for name, use_retest, room in (("A. Today (live rules)", False, False), ("B. Room check", False, True), ("C. Retest", True, False), ("D. Room check + retest", True, True)):
        rows, sk = [], 0
        for b in bos:
            i = b["i"]
            if use_retest:
                i = retest_index(d, b)
                if i is None:
                    no_retest += name.startswith("C")
                    continue
            r = trade(d, i, b["side"], room)
            if r == "skipped":
                sk += 1
            elif r:
                rows.append(r)
        res[name], skipped[name] = (rows, stats(rows, mid)), sk
    base = res["A. Today (live rules)"][1]
    L = ["# h4b: room check and break-and-retest", "",
         f"Period: {first:%d %b %Y} to {last:%d %b %Y} (server time), {len(bos)} breakouts. M5 GOLD, Standard feed. 0.01 lot, so $1 per $1 move. Rules and pass rule: research/h4b_room_retest/PLAN.md (written before this run).",
         f"Halves split at {mid:%d %b %Y}. Levels are STAND-INS (previous day high/low and daily pivots), not the owner's levels.", "",
         "| Version | Trades | Skipped | Win % | Net $ | 1st half $ | 2nd half $ | Profit factor | Worst drop $ | Verdict |", "|---|---|---|---|---|---|---|---|---|---|"]
    for name, (rows, s) in res.items():
        if name.startswith("A"):
            v = "base"
        else:
            ok = s["net"] > base["net"] and s["h1"] > base["h1"] and s["h2"] > base["h2"] and s["pf"] > base["pf"] and s["n"] >= 30
            v = "BETTER" if ok else "NOT BETTER"
        L.append(f"| {name} | {s['n']} | {skipped[name]} | {s['win']:.0f} | {s['net']:+.0f} | {s['h1']:+.0f} | {s['h2']:+.0f} | {s['pf']:.2f} | {s['dd']:.0f} | {v} |")
    L += ["", f"Breakouts with no valid retest inside 2 hours (C): {no_retest}."]
    for name, (rows, s) in res.items():
        t = pd.DataFrame(rows)
        if len(t):
            L.append(f"{name}: exits " + ", ".join(f"{k} {v}" for k, v in t.how.value_counts().items()) + ".")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
