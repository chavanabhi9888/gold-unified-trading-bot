"""PLAN.md. Research only, 2015-2022."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "research" / "ma_learn_m1"))
from learn import load, wilder  # noqa: E402

OUT = ROOT / "reports" / "ma_dynamic_exit"
ATR_TODAY = 1.8


def prepare(d):
    c, h, l, v = d.close, d.high, d.low, d.volume.astype(float)
    pc = c.shift(1)
    e9, e21, e200 = (c.ewm(span=n, adjust=False).mean() for n in (9, 21, 200))
    diff = (e9 - e21).to_numpy()
    prev = np.r_[np.nan, diff[:-1]]
    cross = np.where((diff > 0) & (prev <= 0), 1, np.where((diff < 0) & (prev >= 0), -1, 0))
    cross[:3000] = 0
    a = dict(time=d.time, o=d.open, h=h, l=l, c=c, spread=d.spread, e9=e9, e21=e21, e200=e200,
             atr=wilder(pd.concat([h - l, (h - pc).abs(), (l - pc).abs()], axis=1).max(axis=1)),
             loud=v >= v.rolling(20).mean(), eff=(c - c.shift(20)).abs() / c.diff().abs().rolling(20).sum(),
             low15=l.rolling(15).min(), high15=h.rolling(15).max(),                    # pandas keeps these with a monotonic queue, O(n)
             others=pd.Series((cross != 0).astype(float)).rolling(30).sum().shift(1))
    a = {k: np.asarray(x) for k, x in a.items()}
    a["cross"] = cross
    return a


def trade(a, i, s, name, cost):
    """Signal candle i, side s. Returns (exit index, profit in ATR units)."""
    j, atr = i + 1, a["atr"][i]
    sp = a["spread"] if cost == "recorded" else None
    fixed = 0.15 * atr if cost == "today" else 0.0
    slip = 0.10 if cost == "recorded" else 0.0
    spread = lambda k: sp[k] if sp is not None else fixed
    entry = a["o"][j] + (spread(j) if s > 0 else 0.0) + s * slip
    if name == "A":
        risk, target, hold = 2.2 * atr, 3.3 * atr, 60
    elif name in "BC":
        risk, target, hold = 3.3 * atr, None, 60
    else:
        swing = a["low15"][i] if s > 0 else a["high15"][i]
        risk = float(np.clip(s * (a["c"][i] - swing) + 0.25 * atr, 2 * atr, 4 * atr))
        target, hold = None, 240
    stop, best, armed = -risk, 0.0, False                                              # stop and best are profits relative to the entry
    last = min(j + hold, len(a["c"])) - 1
    for k in range(j, last + 1):
        add = 0.0 if s > 0 else spread(k)                                               # a SELL closes at the Ask
        worst = s * ((a["l"][k] if s > 0 else a["h"][k]) + add - entry)
        fav = s * ((a["h"][k] if s > 0 else a["l"][k]) + add - entry)
        opened, close = s * (a["o"][k] + add - entry), s * (a["c"][k] + add - entry)
        if worst <= stop:
            return k, (min(opened, stop) - slip) / atr
        if target is not None and fav >= target:
            return k, target / atr
        best = max(best, fav)
        new = stop
        if name == "A":
            if best >= 1.9 * atr:
                new = max(0.55 * atr, best - 1.4 * atr)
        elif name in "BC":
            if best >= 2.8 * atr:
                new = 0.55 * atr
                if name == "C":
                    if not (s * (a["e9"][k] - a["e21"][k]) > 0 and s * (a["c"][k] - a["e21"][k]) > 0):
                        return k, close / atr
                    new = max(new, s * (a["e21"][k] - s * 0.25 * a["atr"][k] + add - entry) if a["loud"][k] else best - 1.65 * atr)
        else:
            if a["cross"][k] == -s:
                return k, close / atr
            if best >= risk:
                new = 0.2 * risk
            if best >= 1.5 * risk:
                new = max(new, best - (3.0 if a["eff"][k] >= 0.3 and a["loud"][k] else 2.0) * a["atr"][k])
        stop = max(stop, min(new, close))                                              # a stop can never be set beyond the price
        if k == last:
            return k, close / atr
    return last, 0.0


def run(a, name, cost):
    rows, free = [], 0
    for i in np.flatnonzero(a["cross"]):
        s = int(a["cross"][i])
        if i < free or i + 2 >= len(a["c"]) or a["time"][i] < np.datetime64("2015-01-01"):
            continue
        if name == "E" and not (s * (a["c"][i] - a["e200"][i]) > 0 and a["others"][i] <= 1):
            continue
        k, r = trade(a, i, s, name, cost)
        rows.append((a["time"][i], r))
        free = k                                                                       # a cross on the exit candle may be taken
    return pd.DataFrame(rows, columns=["time", "r"])


def main():
    a = prepare(load())
    names = dict(A="current-like", B="lock to +$1 only", C="owner trend+volume", D="dynamic", E="dynamic + entry filter")
    lines = ["# Dynamic stop / target, MA 9/21 M1, 2015-2022", "", "Rules: research/ma_dynamic_exit/PLAN.md. '$ per trade' is the ATR result converted at today's ATR of $1.8."]
    for cost in ("none", "today", "recorded"):
        lines += ["", f"## Cost: {cost}", "", "| version | trades | win % | avg win ATR | avg loss ATR | $ per trade | profit factor | $ per trade 2015-19 | 2020-22 | years positive |", "|---|---|---|---|---|---|---|---|---|---|"]
        for n, label in names.items():
            t = run(a, n, cost)
            win, loss = t.r[t.r > 0], t.r[t.r <= 0]
            year = t.groupby(t.time.dt.year).r.sum()
            new = t.time >= "2020-01-01"
            lines.append(f"| {n} {label} | {len(t)} | {100 * len(win) / len(t):.0f} | {win.mean():+.2f} | {loss.mean():+.2f} | {t.r.mean() * ATR_TODAY:+.3f} | {win.sum() / -loss.sum():.2f} | "
                         f"{t.r[~new].mean() * ATR_TODAY:+.3f} | {t.r[new].mean() * ATR_TODAY:+.3f} | {(year > 0).sum()}/{len(year)} |")
            print(cost, lines[-1], flush=True)
    (OUT / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
