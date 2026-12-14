"""Daily-trend and stronger-breakout filters for the V1 BUY rule (PLAN_filters.md). Research only. Writes reports/h1_momentum/REPORT_filters.md."""
import numpy as np
import pandas as pd

import backtest as b
import backtest_trailing as t
import backtest_volume10 as v

NAMES = ("1 daily above 200 EMA", "2 close 0.5 ATR above the high")


def masks(h1, d1):
    daily = d1.close > d1.close.ewm(span=200, adjust=False).mean()
    last = np.searchsorted(d1.time.to_numpy(), h1.time.dt.normalize().to_numpy()) - 1          # last daily candle dated BEFORE the signal candle's date
    assert (last[250:] >= 200).all()
    high24 = h1.high.rolling(24).max().shift(1)
    return {NAMES[0]: daily.to_numpy()[np.maximum(last, 0)], NAMES[1]: (h1.close - high24 >= 0.5 * b.atr_before(h1)).to_numpy()}


def gap(frame):
    """Average R of kept minus average R of removed."""
    return float(frame[frame.kept].r.mean() - frame[~frame.kept].r.mean())


def gap_lower(frame, n=20000):
    rng = np.random.default_rng(20261127)
    x = frame.assign(month=frame.signal_time.dt.to_period("M"), k=frame.r * frame.kept, nk=frame.kept.astype(int), o=frame.r * ~frame.kept, no=(~frame.kept).astype(int))
    g = x.groupby("month")[["k", "nk", "o", "no"]].sum().to_numpy()
    s = g[rng.integers(0, len(g), (n, len(g)))].sum(1)
    return float(np.percentile(s[:, 0] / s[:, 1] - s[:, 2] / s[:, 3], 100 * 0.017 / 2))


def ratio(d):
    n = t.numbers(d)
    return n["total R"] / n["largest fall R"]


def main():
    read = lambda tf: pd.read_csv(b.RAW / f"{tf}.csv.gz", parse_dates=["time"]).sort_values("time").reset_index(drop=True)
    h1, m5, d1 = read("H1"), read("M5"), read("D1")
    h1 = h1[h1.time >= m5.time.iloc[0]].reset_index(drop=True)
    M = {c: b.market(h1, m5, c) for c in b.COSTS}
    sig = v.signals(h1, "V1")[0]
    keep = masks(h1, d1)
    cut = 30000                                                                                # no look-ahead
    part = masks(h1.iloc[:cut].copy(), d1[d1.time <= h1.time.iloc[cut - 1]].copy())
    assert all((part[n] == keep[n][:cut]).all() for n in NAMES)
    runs = {c: t.run(h1, M[c], sig, "Keep") for c in b.COSTS}
    base = runs[b.COSTS[0]]
    assert len(base) == 988
    L = ["# Three filters for the H1 breakout BUY", "", "Plan and pass rule: `research/h1_momentum/PLAN_filters.md`.", "", "## Which of the 988 trades are removed?", ""]
    split = {}
    for name in NAMES:
        f = base.assign(kept=keep[name][base.i])
        out, kept = f[~f.kept], f[f.kept]
        split[name] = {"removed": len(out), "removed losers": int((out.r < 0).sum()), "removed profitable": int((out.r > 0).sum()), "3R winners removed": int((out.rule == "target").sum()),
                       "3R winners kept": int((kept.rule == "target").sum()), "R of removed trades": round(out.r.sum(), 1), "R of kept trades": round(kept.r.sum(), 1),
                       "average R removed": round(out.r.mean(), 3), "average R kept": round(kept.r.mean(), 3)}
    L += b.table(split) + [""]
    for c in b.COSTS:
        res = {"No filter": t.numbers(runs[c])}
        for name in NAMES:
            res[name] = t.numbers(t.run(h1, M[c], np.where(keep[name], sig, 0), "Keep"))
        res["3 breakeven"] = t.numbers(t.run(h1, M[c], sig, "A breakeven"))
        for k, x in res.items():
            x["total R per R of fall"] = round(x["total R"] / x["largest fall R"], 2)
        L += [f"## Each rule on its own - {c}", ""] + b.table(res) + [""]
    solo = {"No filter": runs[b.COSTS[0]], **{n: t.run(h1, M[b.COSTS[0]], np.where(keep[n], sig, 0), "Keep") for n in NAMES}, "3 breakeven": t.run(h1, M[b.COSTS[0]], sig, "A breakeven")}
    per = {p: {k: f"{d[d.signal_time.dt.year.between(int(x), int(y))].r.sum():+.1f} ({len(d[d.signal_time.dt.year.between(int(x), int(y))])})" for k, d in solo.items()} for p, x, y in b.PERIODS}
    L += ["## Total R (trades) by period, primary costs", ""] + b.table(per) + [""]
    L += ["## Pass rule, ideas 1 and 2", ""]
    for name in NAMES:
        f = base.assign(kept=keep[name][base.i])
        low = gap_lower(f)
        periods = [gap(f[f.signal_time.dt.year.between(int(x), int(y))]) for _, x, y in b.PERIODS]
        stress = [gap(runs[c].assign(kept=keep[name][runs[c].i])) for c in b.COSTS[1:]]
        checks = {f"1. at least 200 trades ({len(solo[name])})": len(solo[name]) >= 200, f"2. kept minus removed {gap(f):+.3f}R, lower 98.3% bound {low:+.3f}": gap(f) > 0 and low > 0,
                  f"3. every period ({' / '.join(f'{x:+.3f}' for x in periods)})": min(periods) > 0, f"4. both cost stresses ({' / '.join(f'{x:+.3f}' for x in stress)})": min(stress) > 0,
                  f"5. total R per R of fall {ratio(solo[name]):.2f} against {ratio(base):.2f}": ratio(solo[name]) > ratio(base)}
        L += [f"### {name}"] + [f"- {k}: **{'PASS' if ok else 'FAIL'}**" for k, ok in checks.items()] + ["", f"**{'SUPPORTED' if all(checks.values()) else 'NOT SUPPORTED'}**", ""]
    L += ["Idea 3 (breakeven): not shown better (see `REPORT_trailing.md`).", ""]
    (b.ROOT / "reports" / "h1_momentum" / "REPORT_filters.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
