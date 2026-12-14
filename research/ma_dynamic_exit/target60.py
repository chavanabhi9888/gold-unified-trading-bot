"""PLAN.md addendum 5. Research only, 2015-2022."""
import sys

import numpy as np
import pandas as pd

from run import ATR_TODAY, OUT, load, prepare

UNIT = 1.8
HOLD = int(sys.argv[1]) if len(sys.argv) > 1 else 1380


def trade(a, i, s, target_usd, level, arm, hold=1380):
    j, atr = i + 1, a["atr"][i]
    spread = 0.15 * atr
    entry = a["o"][j] + (spread if s > 0 else 0.0)
    add = 0.0 if s > 0 else spread
    target, stop, best = target_usd / UNIT * atr, -3.3 * atr, 0.0
    last = min(j + hold, len(a["c"])) - 1
    for k in range(j, last + 1):
        if s * ((a["l"][k] if s > 0 else a["h"][k]) + add - entry) <= stop:
            return k, min(s * (a["o"][k] + add - entry), stop) / atr, False
        fav = s * ((a["h"][k] if s > 0 else a["l"][k]) + add - entry)
        if fav >= target:
            return k, target / atr, True
        best = max(best, fav)
        close = s * (a["c"][k] + add - entry)
        if arm and best >= 2.8 * atr:
            new = 0.55 * atr
            if level is not None:
                move = s * (level[s][k] + add - entry) - 0.17 * a["atr"][k]
                if move < close:
                    new = max(new, move)
            stop = max(stop, min(new, close))
    return last, close / atr, False


def levels(d, minutes):
    """Low / high of the last 5 FINISHED candles of this size, known when each M1 candle closes."""
    key = d.time.dt.floor(f"{minutes}min")
    g = d.groupby(key).agg(low=("low", "min"), high=("high", "max"))
    g = pd.DataFrame(dict(low=g.low.rolling(5, min_periods=1).min(), high=g.high.rolling(5, min_periods=1).max()))
    closed = (d.time + pd.Timedelta("1min")).dt.floor(f"{minutes}min") - pd.Timedelta(f"{minutes}min")
    v = g.reindex(closed, method="ffill")
    return {1: v.low.fillna(d.low.iloc[0]).to_numpy(), -1: v.high.fillna(d.high.iloc[0]).to_numpy()}


def main():
    d = load()
    a = prepare(d)
    lv = {m: levels(d, m) for m in (1, 5, 15)}
    crosses = [int(i) for i in np.flatnonzero(a["cross"]) if i + 2 < len(a["c"]) and a["time"][i] >= np.datetime64("2015-01-01")]
    lines = ["", f"# Reaching a big target, held up to {HOLD} candles", "", "| version | target $ | trades | reached % | win % | $ per trade | 2015-19 | 2020-22 | years positive |", "|---|---|---|---|---|---|---|---|---|"]
    versions = [("NONE", t, None, False) for t in (12, 18, 30, 60)] + [("BE", 60, None, True)] + [(f"L{m}", 60, lv[m], True) for m in (1, 5, 15)]
    for name, t, level, arm in versions:
        rows, free = [], 0
        for i in crosses:
            if i >= free:
                free, r, hit = trade(a, i, int(a["cross"][i]), t, level, arm, HOLD)
                rows.append((a["time"][i], r, hit))
        x = pd.DataFrame(rows, columns=["time", "r", "hit"])
        new, year, usd = x.time >= "2020-01-01", x.groupby(x.time.dt.year).r.sum(), x.r * ATR_TODAY
        lines.append(f"| {name} | {t} | {len(x)} | {100 * x.hit.mean():.1f} | {100 * (x.r > 0).mean():.0f} | {usd.mean():+.3f} | {usd[~new].mean():+.3f} | {usd[new].mean():+.3f} | {(year > 0).sum()}/{len(year)} |")
        print(lines[-1], flush=True)
    with open(OUT / "REPORT.md", "a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
