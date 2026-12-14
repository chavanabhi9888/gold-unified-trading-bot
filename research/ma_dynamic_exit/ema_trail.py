"""PLAN.md addendum 2. Research only, 2015-2022."""
import numpy as np
import pandas as pd

from run import ATR_TODAY, OUT, load, prepare


def trade(a, i, s, line, hold, cost):
    j, atr = i + 1, a["atr"][i]
    spread = 0.15 * atr if cost == "today" else 0.0
    entry = a["o"][j] + (spread if s > 0 else 0.0)
    add = 0.0 if s > 0 else spread
    stop, best = -3.3 * atr, 0.0
    last = min(j + hold, len(a["c"])) - 1
    for k in range(j, last + 1):
        if s * ((a["l"][k] if s > 0 else a["h"][k]) + add - entry) <= stop:
            return k, min(s * (a["o"][k] + add - entry), stop) / atr
        best = max(best, s * ((a["h"][k] if s > 0 else a["l"][k]) + add - entry))
        close = s * (a["c"][k] + add - entry)
        if best >= 2.8 * atr:
            ma = a[line[s]][k] - s * 1.7 * a["atr"][k]
            stop = max(stop, min(max(0.55 * atr, s * (ma - entry)), close))
        if k == last:
            return k, close / atr
    return last, 0.0


def main():
    a = prepare(load())
    lines = ["", "# Stop on an EMA line", "", "| version | cost | trades | win % | $ per trade | 2015-19 | 2020-22 | years positive |", "|---|---|---|---|---|---|---|---|"]
    for label, line in (("owner: SELL EMA21, BUY EMA9", {1: "e9", -1: "e21"}), ("both EMA21", {1: "e21", -1: "e21"})):
        for hold in (60, 480):
            for cost in ("none", "today"):
                rows, free = [], 0
                for i in np.flatnonzero(a["cross"]):
                    if i >= free and i + 2 < len(a["c"]) and a["time"][i] >= np.datetime64("2015-01-01"):
                        free, r = trade(a, i, int(a["cross"][i]), line, hold, cost)
                        rows.append((a["time"][i], r))
                x = pd.DataFrame(rows, columns=["time", "r"])
                new, year = x.time >= "2020-01-01", x.groupby(x.time.dt.year).r.sum()
                lines.append(f"| {label}, {hold} candles | {cost} | {len(x)} | {100 * (x.r > 0).mean():.0f} | {x.r.mean() * ATR_TODAY:+.3f} | {x.r[~new].mean() * ATR_TODAY:+.3f} | {x.r[new].mean() * ATR_TODAY:+.3f} | {(year > 0).sum()}/{len(year)} |")
    with open(OUT / "REPORT.md", "a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
