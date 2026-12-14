"""PLAN.md addendum 6. Research only, 2015-2022."""
import numpy as np
import pandas as pd

from run import ATR_TODAY, OUT, load, prepare

UNIT = 1.8


def trade(a, i, s, first):
    j, atr = i + 1, a["atr"][i]
    spread = 0.15 * atr
    entry = a["o"][j] + (spread if s > 0 else 0.0)
    add = 0.0 if s > 0 else spread
    target = first / UNIT * atr if first else np.inf
    stop, best, armed_at = -3.3 * atr, 0.0, None
    last = min(j + 60, len(a["c"])) - 1
    for k in range(j, last + 1):
        if s * ((a["l"][k] if s > 0 else a["h"][k]) + add - entry) <= stop:
            return k, min(s * (a["o"][k] + add - entry), stop) / atr, False
        fav = s * ((a["h"][k] if s > 0 else a["l"][k]) + add - entry)
        if fav >= target:
            return k, target / atr, True
        best = max(best, fav)
        close = s * (a["c"][k] + add - entry)
        line = s * a["er"][k] >= 0.35 and a["atr"][k] >= a["atrmed"][k]
        trend = s * (a["e9"][k] - a["e21"][k]) > 0 and s * (a["c"][k] - a["e21"][k]) > 0
        if best >= 2.8 * atr:
            new, move = 0.55 * atr, None
            if line:
                move = s * ((a["e9"] if s > 0 else a["e21"])[k] - s * 1.7 * a["atr"][k] - entry)
            else:
                if armed_at is not None and not trend:
                    return k, close / atr, False
                move = s * (a["e21"][k] - s * 0.25 * a["atr"][k] - entry) if a["loud"][k] else best - 1.65 * atr
            if armed_at is None:
                armed_at = k
            elif move < close:
                new = max(new, move)
            stop = max(stop, min(new, close))
        if best >= target - 2.0 / UNIT * atr and (line or (trend and a["loud"][k])):
            target = max(target, best + 3.0 / UNIT * atr)
        if k == last:
            return k, close / atr, False
    return last, 0.0, False


def main():
    d = load()
    a = prepare(d)
    c = d.close
    a["er"] = np.nan_to_num(((c - c.shift(20)) / c.diff().abs().rolling(20).sum()).to_numpy())
    a["atrmed"] = np.nan_to_num(pd.Series(a["atr"]).rolling(240).median().to_numpy(), nan=np.inf)
    crosses = [int(i) for i in np.flatnonzero(a["cross"]) if i + 2 < len(a["c"]) and a["time"][i] >= np.datetime64("2015-01-01")]
    lines = ["", "# Moving target", "", "| first target $ | trades | win % | ended at target % | avg win $ | avg loss $ | $ per trade | 2015-19 | 2020-22 | years positive |", "|---|---|---|---|---|---|---|---|---|---|"]
    for first in (0, 7, 9, 12):
        rows, free = [], 0
        for i in crosses:
            if i >= free:
                free, r, hit = trade(a, i, int(a["cross"][i]), first)
                rows.append((a["time"][i], r, hit))
        x = pd.DataFrame(rows, columns=["time", "r", "hit"])
        new, year, usd = x.time >= "2020-01-01", x.groupby(x.time.dt.year).r.sum(), x.r * ATR_TODAY
        lines.append(f"| {first or 'none'} | {len(x)} | {100 * (x.r > 0).mean():.0f} | {100 * x.hit.mean():.1f} | {usd[usd > 0].mean():+.2f} | {usd[usd <= 0].mean():+.2f} | {usd.mean():+.3f} | {usd[~new].mean():+.3f} | {usd[new].mean():+.3f} | {(year > 0).sum()}/{len(year)} |")
        print(lines[-1], flush=True)
    with open(OUT / "REPORT.md", "a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
