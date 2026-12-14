"""PLAN.md addendum 3. Research only, 2015-2022."""
from collections import deque

import numpy as np
import pandas as pd

from run import ATR_TODAY, OUT, load, prepare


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
            use = mode
            if mode == "S1":
                use = "LINE" if s * a["er"][k] >= 0.35 and a["atr"][k] >= a["atrmed"][k] else "TV"
            new = 0.55 * atr
            if use == "TV":
                if armed_at is not None and not (s * (a["e9"][k] - a["e21"][k]) > 0 and s * (a["c"][k] - a["e21"][k]) > 0):
                    return k, close / atr
                level = a["e21"][k] - s * 0.25 * a["atr"][k] if a["loud"][k] else None
                move = s * (level - entry) if level is not None else best - 1.65 * atr
            else:
                move = s * ((a["e9"] if s > 0 else a["e21"])[k] - s * 1.7 * a["atr"][k] - entry)
            if armed_at is None:
                armed_at = k                                                           # only the first lock on the arming candle, as in the bot
            elif move < close:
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
    crosses = [int(i) for i in np.flatnonzero(a["cross"]) if i + 2 < len(a["c"]) and a["time"][i] >= np.datetime64("2015-01-01")]
    lines = ["", "# Switching between trend+volume and the EMA line", "", "| version | cost | trades | win % | $ per trade | 2015-19 | 2020-22 | years positive |", "|---|---|---|---|---|---|---|---|"]
    for cost in ("none", "today"):
        both = {i: {m: trade(a, i, int(a["cross"][i]), m, cost) for m in ("TV", "LINE")} for i in crosses}
        choice, pending, recent = {}, deque(), deque(maxlen=20)
        for i in crosses:                                                               # S2: only crosses whose two trades had finished before this one
            while pending and pending[0][0] < i:
                recent.append(pending.popleft()[1])
            choice[i] = "LINE" if sum(recent) > 0 else "TV"
            pending.append((max(both[i]["TV"][0], both[i]["LINE"][0]), both[i]["LINE"][1] - both[i]["TV"][1]))
        for mode in ("TV", "LINE", "S1", "S2"):
            rows, free = [], 0
            for i in crosses:
                if i >= free:
                    use = choice[i] if mode == "S2" else mode
                    free, r = trade(a, i, int(a["cross"][i]), mode, cost) if mode == "S1" else both[i][use]
                    rows.append((a["time"][i], r))
            x = pd.DataFrame(rows, columns=["time", "r"])
            new, year = x.time >= "2020-01-01", x.groupby(x.time.dt.year).r.sum()
            lines.append(f"| {mode} | {cost} | {len(x)} | {100 * (x.r > 0).mean():.0f} | {x.r.mean() * ATR_TODAY:+.3f} | {x.r[~new].mean() * ATR_TODAY:+.3f} | {x.r[new].mean() * ATR_TODAY:+.3f} | {(year > 0).sum()}/{len(year)} |")
    with open(OUT / "REPORT.md", "a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
