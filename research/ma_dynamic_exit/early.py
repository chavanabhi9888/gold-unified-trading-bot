"""PLAN.md addendum 7. Research only, 2015-2022."""
import numpy as np
import pandas as pd

from run import ATR_TODAY, OUT, load, prepare

UNIT = 1.8


def trade(a, i, s, mode):
    j, atr = i + 1, a["atr"][i]
    spread = 0.15 * atr
    entry = a["o"][j] + (spread if s > 0 else 0.0)
    add = 0.0 if s > 0 else spread
    stop, best, armed_at = -3.3 * atr, 0.0, None
    last = min(j + 60, len(a["c"])) - 1
    for k in range(j, last + 1):
        if s * ((a["l"][k] if s > 0 else a["h"][k]) + add - entry) <= stop:
            return k, min(s * (a["o"][k] + add - entry), stop) / atr
        best = max(best, s * ((a["h"][k] if s > 0 else a["l"][k]) + add - entry))
        close = s * (a["c"][k] + add - entry)
        if best < 2.8 * atr:                                                            # the new rules act only before +5
            if (mode.startswith("LOSS") and close <= -int(mode[4:]) / UNIT * atr) or (mode.startswith("T") and k - j + 1 == int(mode[1:]) and close <= 0) \
                    or (mode == "EMA21" and s * (a["c"][k] - a["e21"][k]) < 0) or (mode == "CROSS" and a["cross"][k] == -s):
                return k, close / atr
        else:
            new = 0.55 * atr
            if s * a["er"][k] >= 0.35 and a["atr"][k] >= a["atrmed"][k]:
                move = s * ((a["e9"] if s > 0 else a["e21"])[k] - s * 1.7 * a["atr"][k] - entry)
            else:
                if armed_at is not None and not (s * (a["e9"][k] - a["e21"][k]) > 0 and s * (a["c"][k] - a["e21"][k]) > 0):
                    return k, close / atr
                move = s * (a["e21"][k] - s * 0.25 * a["atr"][k] - entry) if a["loud"][k] else best - 1.65 * atr
            if armed_at is None:
                armed_at = k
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
    lines = ["", "# Closing early when the trade goes the wrong way", "", "| rule | trades | win % | avg win $ | avg loss $ | $ per trade | total $ | 2015-19 | 2020-22 | years positive |", "|---|---|---|---|---|---|---|---|---|---|"]
    for mode in ("NONE", "LOSS2", "LOSS3", "LOSS4", "T3", "T5", "T10", "EMA21", "CROSS"):
        rows, free = [], 0
        for i in crosses:
            if i >= free:
                free, r = trade(a, i, int(a["cross"][i]), mode)
                rows.append((a["time"][i], r))
        x = pd.DataFrame(rows, columns=["time", "r"])
        new, year, usd = x.time >= "2020-01-01", x.groupby(x.time.dt.year).r.sum(), x.r * ATR_TODAY
        lines.append(f"| {mode} | {len(x)} | {100 * (x.r > 0).mean():.0f} | {usd[usd > 0].mean():+.2f} | {usd[usd <= 0].mean():+.2f} | {usd.mean():+.3f} | {usd.sum():+.0f} | {usd[~new].mean():+.3f} | {usd[new].mean():+.3f} | {(year > 0).sum()}/{len(year)} |")
        print(lines[-1], flush=True)
    with open(OUT / "REPORT.md", "a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
