"""Descriptive count (owner, 4 Dec 2026): how far trades go under the current v1.4 exit. 2015-2022, today's cost, 60 candles."""
import numpy as np
import pandas as pd

from run import OUT, load, prepare
from swing import trade

UNIT = 1.8
LEVELS = (5, 10, 15, 20, 25, 30, 35, 40, 50)


def main():
    d = load()
    a = prepare(d)
    c = d.close
    a["er"] = np.nan_to_num(((c - c.shift(20)) / c.diff().abs().rolling(20).sum()).to_numpy())
    a["atrmed"] = np.nan_to_num(pd.Series(a["atr"]).rolling(240).median().to_numpy(), nan=np.inf)
    a["fivelow"], a["fivehigh"] = d.low.to_numpy(), d.high.to_numpy()                  # unused by S1
    rows, free = [], 0
    for i in np.flatnonzero(a["cross"]):
        i = int(i)
        if i < free or i + 2 >= len(a["c"]) or a["time"][i] < np.datetime64("2015-01-01"):
            continue
        s, atr = int(a["cross"][i]), a["atr"][i]
        free, r = trade(a, i, s, "S1", "today")
        spread = 0.15 * atr
        entry = a["o"][i + 1] + (spread if s > 0 else 0.0)
        add = 0.0 if s > 0 else spread
        side = a["h"] if s > 0 else a["l"]
        before = side[i + 1:free]                                                      # the exit candle's high is not counted: its order is unknown
        best = float((s * (before + add - entry)).max()) if len(before) else 0.0
        rows.append((max(best, r * atr, 0.0) / atr * UNIT, r * UNIT))
    x = np.array(rows)
    n = len(x)
    lines = ["", "# How far trades go with the current exit", "", f"{n} trades.", "", "| level $ | reached it (count) | % | closed with at least this (count) | % |", "|---|---|---|---|---|"]
    for t in LEVELS:
        got, kept = int((x[:, 0] >= t - 1e-9).sum()), int((x[:, 1] >= t - 1e-9).sum())
        lines.append(f"| {t} | {got} | {100 * got / n:.2f} | {kept} | {100 * kept / n:.2f} |")
    with open(OUT / "REPORT.md", "a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    print("losers", (x[:, 1] <= 0).mean(), "trading days", d.time[d.time >= "2015-01-01"].dt.date.nunique())


if __name__ == "__main__":
    main()
