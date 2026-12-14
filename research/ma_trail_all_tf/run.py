"""PLAN.md. Research only, 2015-2022."""
import sys
from itertools import product
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "research" / "ma_learn_m1"))
from learn import load, wilder  # noqa: E402

OUT = ROOT / "reports" / "ma_trail_all_tf"
TFS = {"M1": 1, "M5": 5, "M15": 15, "M30": 30, "H1": 60, "H4": 240}
TRAILS = ["none"] + [(t, arm) for t in ("be", "atr1", "atr2", "atr3", "ema21", "low5", "low10", "switch") for arm in (0.5, 1.0)]
GRID = list(product((1.5, 2.0, 3.0, 4.0), (0.0, 1.0, 2.0, 3.0), TRAILS))
A = {}                                                                                 # per worker
KEEP = None                                                                            # detail.py: collects (signal, exit, result in ATR, side)


def prepare():
    m1 = load()
    out = {}
    for name, minutes in TFS.items():
        d = m1 if minutes == 1 else (m1.groupby(m1.time.dt.floor(f"{minutes}min"))
                                     .agg(open=("open", "first"), high=("high", "max"), low=("low", "min"), close=("close", "last"), volume=("volume", "sum"))
                                     .rename_axis("time").reset_index())
        c, h, l, v = d.close, d.high, d.low, d.volume.astype(float)
        pc = c.shift(1)
        atr = wilder(pd.concat([h - l, (h - pc).abs(), (l - pc).abs()], axis=1).max(axis=1))
        e = {n: c.ewm(span=n, adjust=False).mean() for n in (9, 20, 21, 50)}
        fast, slow = (9, 21) if minutes == 1 else (20, 50)
        diff = (e[fast] - e[slow]).to_numpy()
        prev = np.r_[np.nan, diff[:-1]]
        cross = np.where((diff > 0) & (prev <= 0), 1, np.where((diff < 0) & (prev >= 0), -1, 0))
        cross[:300] = 0
        arrays = dict(o=d.open, h=h, l=l, c=c, atr=atr, e9=e[9], e21=e[21], loud=(v >= v.rolling(20).mean()).astype(float),
                      er=((c - c.shift(20)) / c.diff().abs().rolling(20).sum()).fillna(0), atrmed=atr.rolling(240).median().fillna(np.inf),
                      low5=l.rolling(5, min_periods=1).min(), high5=h.rolling(5, min_periods=1).max(),
                      low10=l.rolling(10, min_periods=1).min(), high10=h.rolling(10, min_periods=1).max())
        arrays = {k: np.ascontiguousarray(np.asarray(x, dtype=float)) for k, x in arrays.items()}
        years = d.time.dt.year.to_numpy()
        entries = [int(i) for i in np.flatnonzero(cross) if i + 2 < len(d) and years[i] >= 2015]
        out[name] = dict(arrays=arrays, cross=np.ascontiguousarray(cross.astype(np.int64)), years=years, entries=entries,
                         median_atr=float(np.median(arrays["atr"][years >= 2015])))
    base = out["M1"]["median_atr"]
    for x in out.values():
        x["today_atr"] = 1.8 * x["median_atr"] / base
    return out


def init():
    for name, x in prepare().items():
        A[name] = dict(x, m={k: memoryview(v) for k, v in x["arrays"].items()}, cr=memoryview(x["cross"]))


def run(job):
    tf, (first, target_r, trail) = job
    x = A[tf]
    m, cr, n = x["m"], x["cr"], len(x["years"])
    o, h, l, c, atrs = m["o"], m["h"], m["l"], m["c"], m["atr"]
    one = tf == "M1"
    hold, spread_atr = (60 if one else 240), 0.27 / x["today_atr"]
    kind, arm_r = (None, 0.0) if trail == "none" else trail
    results, at, free = [], [], 0
    for i in x["entries"]:
        if i < free:
            continue
        s, j, atr = cr[i], i + 1, atrs[i]
        spread = spread_atr * atr
        entry = o[j] + (spread if s > 0 else 0.0)
        add = 0.0 if s > 0 else spread
        risk = first * atr
        target = target_r * risk if target_r else 1e18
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
            if kind is None or best < arm:
                continue
            new, move = floor, None
            if kind.startswith("atr"):
                move = best - int(kind[3]) * atrs[k]
            elif kind == "ema21":
                move = s * (m["e21"][k] + add - entry) - 0.25 * atrs[k]
            elif kind.startswith("low"):
                level = m[("low" if s > 0 else "high") + kind[3:]][k]
                move = s * (level + add - entry) - 0.17 * atrs[k]
            elif kind == "switch":
                if s * m["er"][k] >= 0.35 and atrs[k] >= m["atrmed"][k]:
                    move = s * ((m["e9"] if s > 0 else m["e21"])[k] - entry) - 1.7 * atrs[k]
                elif armed and not (s * (m["e9"][k] - m["e21"][k]) > 0 and s * (c[k] - m["e21"][k]) > 0):
                    r = close
                    break
                else:
                    move = s * (m["e21"][k] - entry) - 0.25 * atrs[k] if m["loud"][k] else best - 1.65 * atrs[k]
            if armed and move is not None and move > new and move < close:
                new = move
            armed = True
            if new > close:
                new = close
            if new > stop:
                stop = new
        free = k
        if KEEP is not None:
            KEEP.append((i, k, r / atr, s))
        results.append(r / atr)
        at.append(i)
    r = np.array(results)
    year = x["years"][at]
    usd = r * x["today_atr"]
    old = year < 2020
    by_year = pd.Series(usd).groupby(year).sum()
    row = dict(tf=tf, stop=first, target=target_r, trail=kind or "none", arm=arm_r, trades=len(r), atr_usd=x["today_atr"], years_pos=int((by_year > 0).sum()))
    for label, mask in (("train", old), ("test", ~old)):
        v = usd[mask]
        row.update({f"{label}_n": len(v), f"{label}_win": 100 * float((v > 0).mean()), f"{label}_usd": float(v.mean()),
                    f"{label}_avgwin": float(v[v > 0].mean()) if (v > 0).any() else 0.0, f"{label}_avgloss": float(v[v <= 0].mean()) if (v <= 0).any() else 0.0})
    return row


def main():
    jobs = [(tf, g) for tf in TFS for g in GRID]
    with Pool(3, initializer=init) as pool:
        rows = []
        for n, row in enumerate(pool.imap(run, jobs, chunksize=4), 1):
            rows.append(row)
            if n % 100 == 0:
                print(n, "/", len(jobs), flush=True)
    t = pd.DataFrame(rows)
    t.to_csv(OUT / "grid.csv", index=False)
    lines = ["# Best stop-trailing pattern per timeframe, 2015-2022", "", "Rules: research/ma_trail_all_tf/PLAN.md. Chosen on 2015-2019, checked on 2020-2022. $ per trade at 0.01 lot, today's volatility.", "",
             "| tf | choice | stop ATR (about $) | target R | trail | arm R | trades | win % 15-19 | $ 15-19 | win % 20-22 | $ 20-22 | avg win 20-22 | avg loss 20-22 | years positive |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for tf in TFS:
        g = t[(t.tf == tf) & (t.train_n >= 100)]
        for label, row in (("most money", g.loc[g.train_usd.idxmax()]), ("most winners", g.loc[g.train_win.idxmax()])):
            lines.append(f"| {tf} | {label} | {row.stop:g} (${row.stop * row.atr_usd:.0f}) | {row.target:g} | {row.trail} | {row.arm:g} | {row.trades} | {row.train_win:.0f} | {row.train_usd:+.2f} | "
                         f"{row.test_win:.0f} | {row.test_usd:+.2f} | {row.test_avgwin:+.2f} | {row.test_avgloss:+.2f} | {row.years_pos}/8 |")
        lines.append(f"| {tf} | patterns positive in both periods | {int(((g.train_usd > 0) & (g.test_usd > 0)).sum())} of {len(g)} |" + " |" * 11)
    (OUT / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
