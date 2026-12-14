"""PLAN.md. Research only, 2015-2022."""
import sys
from itertools import product
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "research" / "ma_trail_all_tf"))
import run as base  # noqa: E402

OUT = ROOT / "reports" / "ma_sr_trail"
GRID = list(product(("M1", "M5"), ("2", "4", "level"), ("none", "once", "level", "candle"), ("none", "fixed", "moving"), (0.5, 1.0), ("M5", "M15")))
A = {}
KEEPN = 30


def init():
    data = base.prepare()
    m1 = base.load()
    for tf in ("M1", "M5"):
        x = data[tf]
        step = pd.Timedelta(f"{base.TFS[tf]}min")
        times = m1.time if tf == "M1" else pd.Series(np.sort(m1.time.dt.floor(step).unique()))
        ends = (times + step).to_numpy()
        src = {}
        for name, minutes in (("M5", 5), ("M15", 15)):
            g = m1.groupby(m1.time.dt.floor(f"{minutes}min")).agg(high=("high", "max"), low=("low", "min"))
            end = (g.index + pd.Timedelta(f"{minutes}min")).to_numpy()
            h, l = g.high.to_numpy(), g.low.to_numpy()
            found = []                                                                 # (known at, level)
            for values, sign in ((h, 1), (l, -1)):
                v = values * sign
                peak = (v[2:-2] > v[1:-3]) & (v[2:-2] > v[:-4]) & (v[2:-2] >= v[3:-1]) & (v[2:-2] >= v[4:])
                for i in np.flatnonzero(peak) + 2:
                    found.append((end[i + 2], values[i]))
            found.sort()
            known = np.array([f[0] for f in found], dtype="datetime64[ns]")
            last3 = pd.DataFrame(dict(low=g.low.rolling(3, min_periods=1).min(), high=g.high.rolling(3, min_periods=1).max()))
            closed = np.searchsorted(end, ends, side="right") - 1                      # last source candle finished when this candle closes
            closed = np.maximum(closed, 0)
            src[name] = dict(levels=[float(f[1]) for f in found], count=memoryview(np.searchsorted(known, ends.astype("datetime64[ns]"), side="right").astype(np.int64)),
                             low=memoryview(np.ascontiguousarray(last3.low.to_numpy()[closed])), high=memoryview(np.ascontiguousarray(last3.high.to_numpy()[closed])))
        A[tf] = dict(x, m={k: memoryview(v) for k, v in x["arrays"].items()}, cr=memoryview(x["cross"]), src=src)


def nearest(levels, count, price, s, gap):
    """Nearest known level further than gap from price in direction s, or None."""
    out = None
    for v in levels[max(count - KEEPN, 0):count]:
        d = s * (v - price)
        if d > gap and (out is None or d < s * (out - price)):
            out = v
    return out


def run(job):
    tf, first, sl_mode, tp_mode, arm_r, source = job
    x = A[tf]
    m, cr, n, z = x["m"], x["cr"], len(x["years"]), x["src"][source]
    o, h, l, c, atrs = m["o"], m["h"], m["l"], m["c"], m["atr"]
    levels, count = z["levels"], z["count"]
    one = tf == "M1"
    hold, spread_atr = (60 if one else 240), 0.27 / x["today_atr"]
    results, at, free = [], [], 0
    for i in x["entries"]:
        if i < free:
            continue
        s, j, atr = cr[i], i + 1, atrs[i]
        spread = spread_atr * atr
        entry = o[j] + (spread if s > 0 else 0.0)
        add = 0.0 if s > 0 else spread
        if first == "level":
            v = nearest(levels, count[i], c[i], -s, 0.0)
            risk = 3.0 * atr if v is None else min(max(s * (entry - v) + 0.25 * atr, 1.5 * atr), 4.0 * atr)
        else:
            risk = float(first) * atr
        level_tp = None
        if tp_mode != "none":
            level_tp = nearest(levels, count[i], entry, s, atr)
        target = 1e18 if level_tp is None else s * (level_tp - entry) - 0.1 * atr
        arm, floor = arm_r * risk, 0.1 * risk
        worst_side, best_side = (l, h) if s > 0 else (h, l)
        stop, best, armed = -risk, 0.0, False
        last = min(j + hold, n) - 1
        r, k = 0.0, j
        for k in range(j, last + 1):
            if s * (worst_side[k] + add - entry) <= stop:
                r = min(s * (o[k] + add - entry), stop)
                break
            fav = s * (best_side[k] + add - entry)
            if fav >= target:
                r = target
                break
            if fav > best:
                best = fav
            close = s * (c[k] + add - entry)
            if (not one and cr[k] == -s) or k == last:
                r = close
                break
            if tp_mode == "moving" and level_tp is not None and close >= target - 0.5 * atrs[k] and s * (c[k] - m["e9"][k]) > 0:
                level_tp = nearest(levels, count[k], level_tp, s, atrs[k])
                target = 1e18 if level_tp is None else max(target, s * (level_tp - entry) - 0.1 * atrs[k])
            if sl_mode == "none" or best < arm:
                continue
            new = floor
            if armed and sl_mode != "once":
                move = None
                if sl_mode == "level":
                    v = nearest(levels, count[k], c[k], -s, 0.0)
                    if v is not None:
                        move = s * (v + add - entry) - 0.25 * atrs[k]
                else:
                    move = s * (z["low" if s > 0 else "high"][k] + add - entry) - 0.17 * atrs[k]
                if move is not None and move > new and move < close:
                    new = move
            armed = True
            if new > close:
                new = close
            if new > stop:
                stop = new
        free = k
        results.append(r / atr)
        at.append(i)
    r = np.array(results)
    year = x["years"][at]
    usd = r * x["today_atr"]
    old = year < 2020
    by_year = pd.Series(usd).groupby(year).sum()
    row = dict(tf=tf, first=first, sl=sl_mode, tp=tp_mode, arm=arm_r, source=source, trades=len(r), years_pos=int((by_year > 0).sum()))
    for label, mask in (("train", old), ("test", ~old)):
        v = usd[mask]
        row.update({f"{label}_win": 100 * float((v > 0).mean()), f"{label}_usd": float(v.mean())})
    return row


def main():
    with Pool(3, initializer=init) as pool:
        rows = []
        for k, row in enumerate(pool.imap(run, GRID, chunksize=2), 1):
            rows.append(row)
            if k % 48 == 0:
                print(k, "/", len(GRID), flush=True)
    t = pd.DataFrame(rows)
    t.to_csv(OUT / "grid.csv", index=False)
    lines = ["# Support / resistance trailing from M5 and M15, 2015-2022", "", "Rules: research/ma_sr_trail/PLAN.md. $ per trade at 0.01 lot, today's volatility.", "",
             "| entry | choice | first stop | stop trail | target | arm R | levels | trades | win % 15-19 | $ 15-19 | win % 20-22 | $ 20-22 | years positive |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for tf in ("M1", "M5"):
        g = t[t.tf == tf]
        for label, row in (("most money", g.loc[g.train_usd.idxmax()]), ("most winners", g.loc[g.train_win.idxmax()])):
            lines.append(f"| {tf} | {label} | {row['first']} | {row.sl} | {row.tp} | {row.arm:g} | {row.source} | {row.trades} | {row.train_win:.0f} | {row.train_usd:+.2f} | {row.test_win:.0f} | {row.test_usd:+.2f} | {row.years_pos}/8 |")
        lines.append(f"| {tf} | positive in both periods | {int(((g.train_usd > 0) & (g.test_usd > 0)).sum())} of {len(g)} |" + " |" * 10)
    lines += ["", "Average $ per trade over all patterns, by choice (both periods weighted equally):", ""]
    t["mean"] = (t.train_usd + t.test_usd) / 2
    for tf in ("M1", "M5"):
        for col in ("sl", "tp", "source", "first"):
            lines.append(f"- {tf} by {col}: " + ", ".join(f"{k} {v:+.2f}" for k, v in t[t.tf == tf].groupby(col)["mean"].mean().items()))
    (OUT / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
