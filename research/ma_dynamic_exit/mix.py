"""PLAN.md addendum. Research only, 2015-2022."""
import numpy as np
import pandas as pd

from run import ATR_TODAY, OUT, load, prepare


def trade(a, i, s, mode, cost, pick=None):
    """mode B, C, M1, M2 or L (pick(features) -> 'B' or 'C' when +2.8 ATR is first reached). Returns (exit index, result in ATR, features at that moment)."""
    j, atr = i + 1, a["atr"][i]
    spread = 0.15 * atr if cost == "today" else 0.0
    entry = a["o"][j] + (spread if s > 0 else 0.0)
    add = 0.0 if s > 0 else spread
    stop, best, feats, use = -3.3 * atr, 0.0, None, mode
    last = min(j + 60, len(a["c"])) - 1
    for k in range(j, last + 1):
        worst = s * ((a["l"][k] if s > 0 else a["h"][k]) + add - entry)
        if worst <= stop:
            return k, min(s * (a["o"][k] + add - entry), stop) / atr, feats
        best = max(best, s * ((a["h"][k] if s > 0 else a["l"][k]) + add - entry))
        close = s * (a["c"][k] + add - entry)
        if best >= 2.8 * atr:
            if feats is None:
                feats = [a["eff"][k], a["volr"][k], a["atrr"][k], s * (a["c"][k] - a["e200"][k]) / atr, s * (a["e9"][k] - a["e21"][k]) / atr, k - j, a["hour"][k], best / atr]
                if mode == "L":
                    use = pick(feats)
            new = 0.55 * atr
            if use == "C" or (use == "M1" and best >= 5.6 * atr):
                if not (s * (a["e9"][k] - a["e21"][k]) > 0 and s * (a["c"][k] - a["e21"][k]) > 0):
                    return k, close / atr, feats
                new = max(new, s * (a["e21"][k] - s * 0.25 * a["atr"][k] + add - entry) if a["loud"][k] else best - 1.65 * atr)
            elif use == "M2" and best >= 5.6 * atr:
                new = 0.5 * best
            stop = max(stop, min(new, close))
        if k == last:
            return k, close / atr, feats
    return last, 0.0, feats


def main():
    d = load()
    a = prepare(d)
    v = d.volume.astype(float)
    a["volr"] = np.nan_to_num((v / v.rolling(20).mean()).to_numpy(), nan=1.0)
    a["atrr"] = np.nan_to_num((pd.Series(a["atr"]) / pd.Series(a["atr"]).rolling(240).median()).to_numpy(), nan=1.0)
    a["eff"] = np.nan_to_num(a["eff"])
    a["hour"] = d.time.dt.hour.to_numpy()
    crosses = [i for i in np.flatnonzero(a["cross"]) if i + 2 < len(a["c"]) and a["time"][i] >= np.datetime64("2015-01-01")]
    lines = ["", "# Mixes of B and C", ""]

    for cost in ("none", "today"):
        pairs = []                                                                      # the same entries, both ways
        for i in crosses:
            s = int(a["cross"][i])
            _, rb, f = trade(a, i, s, "B", cost)
            if f is not None:
                pairs.append((a["time"][i], f, rb, trade(a, i, s, "C", cost)[1]))
        t = np.array([p[0] for p in pairs])
        X, b, c = np.array([p[1] for p in pairs]), np.array([p[2] for p in pairs]), np.array([p[3] for p in pairs])
        learn = t < np.datetime64("2019-01-01")
        mean, sd = X[learn].mean(0), X[learn].std(0) + 1e-9
        Z = np.c_[np.ones(len(X)), (X - mean) / sd]
        w = np.linalg.solve(Z[learn].T @ Z[learn] + 10.0 * np.eye(Z.shape[1]), Z[learn].T @ (b - c)[learn])
        pick = lambda f: "B" if np.r_[1.0, (np.array(f) - mean) / sd] @ w > 0 else "C"
        chosen = np.where(Z @ w > 0, b, c)
        lines += [f"## Trades that reached +2.8 ATR, cost: {cost} (average $ per trade at today's ATR)", "", "| choice | 2015-18 (learn) | 2019-22 (check) |", "|---|---|---|"]
        for label, r in (("always B", b), ("always C", c), ("learned pick", chosen), ("perfect hindsight (not tradable)", np.maximum(b, c))):
            lines.append(f"| {label} | {r[learn].mean() * ATR_TODAY:+.3f} | {r[~learn].mean() * ATR_TODAY:+.3f} |")
        lines += ["", f"## All trades, one at a time, cost: {cost}", "", "| version | trades | $ per trade | 2015-18 | 2019-22 | years positive |", "|---|---|---|---|---|---|"]
        for mode in ("B", "C", "M1", "M2", "L"):
            rows, free = [], 0
            for i in crosses:
                if i >= free:
                    free, r, _ = trade(a, i, int(a["cross"][i]), mode, cost, pick)
                    rows.append((a["time"][i], r))
            x = pd.DataFrame(rows, columns=["time", "r"])
            old, year = x.time < "2019-01-01", x.groupby(x.time.dt.year).r.sum()
            lines.append(f"| {mode} | {len(x)} | {x.r.mean() * ATR_TODAY:+.3f} | {x.r[old].mean() * ATR_TODAY:+.3f} | {x.r[~old].mean() * ATR_TODAY:+.3f} | {(year > 0).sum()}/{len(year)} |")
        lines.append("")
    text = "\n".join(lines)
    with open(OUT / "REPORT.md", "a", encoding="utf-8") as fh:
        fh.write(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
