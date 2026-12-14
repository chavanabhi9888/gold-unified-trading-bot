"""Asian-range breakout, 2015-2022 gold. Rules in PLAN.md, fixed before the first run. Research only: no order, no bot change."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "research" / "ma_learn_m1"))
import learn  # noqa: E402

OUT = ROOT / "reports" / "asian_breakout" / "REPORT.md"
SLIP = 0.10


def prepare(m1):
    d = m1.set_index("time").resample("15min").agg({"open": "first", "high": "max", "low": "min", "close": "last", "spread": "first"}).dropna().reset_index()
    pc = d.close.shift(1)
    d["atr"] = learn.wilder(pd.concat([d.high - d.low, (d.high - pc).abs(), (d.low - pc).abs()], axis=1).max(axis=1))
    d["date"], d["mins"] = d.time.dt.normalize(), d.time.dt.hour * 60 + d.time.dt.minute
    day = d.groupby("date").agg(high=("high", "max"), low=("low", "min"), close=("close", "last"))
    prev = day.close.shift(1)
    datr = learn.wilder(pd.concat([day.high - day.low, (day.high - prev).abs(), (day.low - prev).abs()], axis=1).max(axis=1))
    trend = np.sign(day.close - day.close.ewm(span=50, adjust=False).mean())
    d["trend"], d["datr"] = d.date.map(trend.shift(1)), d.date.map(datr.shift(1))          # only finished days
    return d


def run(d, rules, cost, slip):
    t, o, h, l, c, atr, mins = (d[k].to_numpy() for k in ("time", "open", "high", "low", "close", "atr", "mins"))
    sp = d.spread.to_numpy() if cost is None else np.full(len(d), cost)
    days = [g.index.to_numpy() for _, g in d.groupby("date", sort=True)]
    out = []
    for n, idx in enumerate(days):
        asia = idx[mins[idx] < 480]
        if len(asia) < 24:
            continue
        hi, lo = h[asia].max(), l[asia].min()
        window = idx[(mins[idx] >= 480) & (mins[idx] <= (21 * 60 if rules == "friend" else 18 * 60))]
        free, taken = -1, 0
        for i in window:
            if i <= free or i + 1 >= len(d) or t[i + 1] - t[i] > np.timedelta64(30, "m"):
                continue
            side = 1 if c[i] > hi else -1 if c[i] < lo else 0
            if not side:
                continue
            if rules == "friend":
                if taken and not (lo <= c[i - 1] <= hi):
                    continue
                dist = 4.0 * atr[i]
            else:
                if taken or side != d.trend.iat[i] or not (hi - lo <= 0.8 * d.datr.iat[i]):
                    continue
                dist = 2.5 * atr[i]
            j = i + 1
            fill = o[j] + side * slip + (sp[j] if side > 0 else 0.0)
            stop, best = fill - side * dist, fill
            friday = pd.Timestamp(t[i]).day_of_week == 4
            if rules == "friend":
                later = days[n + 1] if n + 1 < len(days) and not friday else np.array([], dtype=int)
                end = later[mins[later] >= 465]
                last = int(end[0]) if len(end) else int(idx[-1] if friday or not len(later) else later[-1])
                at_open = len(end) > 0
            else:
                end = idx[mins[idx] >= 22 * 60]
                last, at_open = (int(end[0]), True) if len(end) else (int(idx[-1]), False)
            px = k = None
            for k in range(j, last + 1):
                ex = 0.0 if side > 0 else sp[k]                                   # a SELL closes at the Ask
                if at_open and k == last:
                    px = o[k] + ex
                    break
                if ((l[k] if side > 0 else h[k]) + ex - stop) * side <= 0:
                    px = (o[k] + ex if (o[k] + ex - stop) * side < 0 else stop) - side * slip
                    break
                if rules != "friend":
                    fav = (h[k] if side > 0 else l[k]) + ex
                    best = max(best, fav) if side > 0 else min(best, fav)
                    if (best - fill) * side >= dist:
                        stop = max(stop, best - 1.5 * dist) if side > 0 else min(stop, best + 1.5 * dist)
                if k == last:
                    px = c[k] + ex
            out.append(dict(time=pd.Timestamp(t[i]), side=side, usd=(px - fill) * side, r=(px - fill) * side / dist, risk=dist))
            taken += 1
            free = k
    x = pd.DataFrame(out)
    return x[x.time >= "2015-01-01"]


def row(name, x):
    win, loss = x.usd[x.usd > 0].sum(), -x.usd[x.usd < 0].sum()
    eq = x.usd.cumsum()
    years = x.groupby(x.time.dt.year).usd.sum()
    return (f"| {name} | {len(x)} | {len(x) / ((x.time.max() - x.time.min()).days / 7):.1f} | {100 * (x.usd > 0).mean():.0f} | {x.usd.sum():+.0f} | {x.r.mean():+.3f} | {win / loss:.2f} | "
            f"{(eq - eq.cummax().clip(lower=0)).min():.0f} | {(years > 0).sum()} of {len(years)} | {x.risk.median():.1f} |")


HEAD = "| | trades | a week | win % | net $ | average R | profit factor | worst fall $ | years positive | middle stop $ |\n|---|---|---|---|---|---|---|---|---|---|"


def main():
    d = prepare(learn.load())
    L = ["# Asian-range breakout, 2015-2022, 0.01 lot", "", "Rules: research/asian_breakout/PLAN.md.", ""]
    for title, cost, slip in (("Recorded spread + slippage", None, SLIP), ("Constant 0.26 spread + slippage", 0.26, SLIP), ("No cost at all (not real)", 0.0, 0.0)):
        L += [f"## {title}", "", HEAD]
        for key, name in (("friend", "A: friend's rules"), ("trend", "B: Asian Trend (new)")):
            x = run(d, key, cost, slip)
            L.append(row(name, x))
            L += [row(f"{name}, 2015-2019", x[x.time < "2020-01-01"]), row(f"{name}, 2020-2022", x[x.time >= "2020-01-01"])]
            if cost is None:
                by = x.groupby(x.time.dt.year).usd.sum()
                L.append("| " + name + " by year $ | " + ", ".join(f"{y}: {v:+.0f}" for y, v in by.items()) + " |" + " |" * 8)
        L.append("")
    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
