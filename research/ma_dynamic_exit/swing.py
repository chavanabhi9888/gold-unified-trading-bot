"""PLAN.md addendum 4. Research only, 2015-2022."""
import numpy as np
import pandas as pd

from run import ATR_TODAY, OUT, load, prepare

BUFFER = 0.17


def trade(a, i, s, mode, cost):
    j, atr = i + 1, a["atr"][i]
    spread = 0.15 * atr if cost == "today" else 0.0
    entry = a["o"][j] + (spread if s > 0 else 0.0)
    add = 0.0 if s > 0 else spread
    stop, best, armed_at = -3.3 * atr, 0.0, None
    last = min(j + 60, len(a["c"])) - 1
    for k in range(j, last + 1):
        if s * ((a["l"][k] if s > 0 else a["h"][k]) + add - entry) <= stop:
            return k, min(s * (a["o"][k] + add - entry), stop) / atr
        best = max(best, s * ((a["h"][k] if s > 0 else a["l"][k]) + add - entry))
        close = s * (a["c"][k] + add - entry)
        if best >= 2.8 * atr:
            use = "LINE" if s * a["er"][k] >= 0.35 and a["atr"][k] >= a["atrmed"][k] else "TV"
            new = 0.55 * atr
            key = "m5" if mode == "M5" else "five"
            swing = a[key + ("low" if s > 0 else "high")][k] - s * BUFFER * a["atr"][k]
            room = s * (swing + add - entry)
            move = None
            if mode == "P5":
                move = room
            elif use == "TV":
                if armed_at is not None and not (s * (a["e9"][k] - a["e21"][k]) > 0 and s * (a["c"][k] - a["e21"][k]) > 0):
                    return k, close / atr
                level = a["e21"][k] - s * 0.25 * a["atr"][k] if a["loud"][k] else None
                move = s * (level - entry) if level is not None else best - 1.65 * atr
            else:
                move = s * ((a["e9"] if s > 0 else a["e21"])[k] - s * 1.7 * a["atr"][k] - entry)
            if armed_at is None:
                armed_at = k
            else:
                if mode in ("K5", "M5"):
                    move = min(move, room)
                if move < close:
                    new = max(new, move)
            stop = max(stop, min(new, close))
        if k == last:
            return k, close / atr
    return last, 0.0


def main():
    d = load()
    a = prepare(d)
    c = d.close
    a["er"] = np.nan_to_num(((c - c.shift(20)) / c.diff().abs().rolling(20).sum()).to_numpy())
    a["atrmed"] = np.nan_to_num(pd.Series(a["atr"]).rolling(240).median().to_numpy(), nan=np.inf)
    a["fivelow"] = d.low.rolling(5, min_periods=1).min().to_numpy()
    a["fivehigh"] = d.high.rolling(5, min_periods=1).max().to_numpy()
    key = d.time.dt.floor("5min")
    g = d.groupby(key).agg(low=("low", "min"), high=("high", "max"))
    closed = (d.time + pd.Timedelta("1min")).dt.floor("5min") - pd.Timedelta("5min")    # last M5 candle finished when this M1 candle closes
    for col in ("low", "high"):
        v = g[col].reindex(closed).to_numpy()
        a["m5" + col] = np.where(np.isnan(v), d[col].to_numpy(), v)
    crosses = [int(i) for i in np.flatnonzero(a["cross"]) if i + 2 < len(a["c"]) and a["time"][i] >= np.datetime64("2015-01-01")]
    lines = ["", "# Stop beyond recent candle lows", "", "| version | cost | trades | win % | avg win $ | avg loss $ | $ per trade | 2015-19 | 2020-22 | years positive |", "|---|---|---|---|---|---|---|---|---|---|"]
    for cost in ("none", "today"):
        for mode in ("S1", "K5", "P5", "M5"):
            rows, free = [], 0
            for i in crosses:
                if i >= free:
                    free, r = trade(a, i, int(a["cross"][i]), mode, cost)
                    rows.append((a["time"][i], r))
            x = pd.DataFrame(rows, columns=["time", "r"])
            new, year, usd = x.time >= "2020-01-01", x.groupby(x.time.dt.year).r.sum(), x.r * ATR_TODAY
            lines.append(f"| {mode} | {cost} | {len(x)} | {100 * (x.r > 0).mean():.0f} | {usd[usd > 0].mean():+.2f} | {usd[usd <= 0].mean():+.2f} | {usd.mean():+.3f} | {usd[~new].mean():+.3f} | {usd[new].mean():+.3f} | {(year > 0).sum()}/{len(year)} |")
            print(lines[-1], flush=True)
    with open(OUT / "REPORT.md", "a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
