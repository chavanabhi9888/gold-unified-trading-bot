"""Volume above the last 10 candles (PLAN_volume10.md). Research only. Writes reports/h1_momentum/REPORT_volume10.md."""
import numpy as np
import pandas as pd

import backtest as b


def signals(h1, rule, x=1.0):
    """Boolean BUY and SELL series. rule: V1, V2, V1 no volume, V2 quiet."""
    ratio = h1.tick_volume / h1.tick_volume.rolling(10).mean().shift(1)
    loud = ratio > x
    green, red = h1.close > h1.open, h1.close < h1.open
    if rule.startswith("V1"):
        atr = b.atr_before(h1)
        above = h1.close > h1.high.rolling(24).max().shift(1)
        below = h1.close < h1.low.rolling(24).min().shift(1)
        buy = above & ~above.shift(1, fill_value=False) & (h1.close - h1.open >= atr)
        sell = below & ~below.shift(1, fill_value=False) & (h1.open - h1.close >= atr)
        if rule == "V1":
            buy, sell = buy & loud, sell & loud
    else:
        keep = loud if rule == "V2" else ~loud
        buy, sell = green & keep, red & keep
    out = []
    for side, s in ((1, buy), (-1, sell)):
        a = np.where(s, side, 0)
        a[:250] = 0
        out.append(a)
    return out


def bound(d):
    """Lower end of the 97.5% month-bootstrap range."""
    rng = np.random.default_rng(20261127)
    g = d.groupby(d.signal_time.dt.to_period("M")).r.agg(["sum", "size"]).to_numpy()
    pick = rng.integers(0, len(g), (10000, len(g)))
    return float(np.percentile(g[:, 0][pick].sum(1) / g[:, 1][pick].sum(1), 1.25))


def main():
    h1 = pd.read_csv(b.RAW / "H1.csv.gz", parse_dates=["time"]).sort_values("time").reset_index(drop=True)
    m5 = pd.read_csv(b.RAW / "M5.csv.gz", parse_dates=["time"]).sort_values("time").reset_index(drop=True)
    h1 = h1[h1.time >= m5.time.iloc[0]].reset_index(drop=True)
    M = {c: b.market(h1, m5, c) for c in b.COSTS}
    for rule in ("V1", "V2"):                                           # no look-ahead
        full, part = signals(h1, rule), signals(h1.iloc[:30000].copy(), rule)
        assert all((p == f[:30000]).all() for p, f in zip(part, full))
    L = ["# Volume above the last 10 candles", "", "Plan and pass rule: `research/h1_momentum/PLAN_volume10.md`.", ""]
    for rule, title in (("V1", "V1 breakout + volume"), ("V2", "V2 green candle + volume")):
        buy, sell = signals(h1, rule)
        runs = {c: b.run(h1, M[c], buy, 3.0) for c in b.COSTS}
        d = runs[b.COSTS[0]]
        s = b.run(h1, M[b.COSTS[0]], sell, 3.0)
        L += [f"## {title}", ""] + table_of({"BUY": d, "BUY stress A": runs[b.COSTS[1]], "BUY stress B": runs[b.COSTS[2]], "SELL (info)": s}) + [""]
        per = {p: round(float(d[d.signal_time.dt.year.between(int(a), int(z))].r.mean()), 3) for p, a, z in b.PERIODS}
        rnd = b.random_means(h1, M[b.COSTS[0]], pd.concat([d, s.iloc[:1]]), 3.0)["BUY"]
        checks = {"1. at least 200 trades": len(d) >= 200, f"2. above zero, lower 97.5% bound above zero ({bound(d):+.3f})": d.r.mean() > 0 and bound(d) > 0,
                  f"3. above zero in all periods {per}": all(v > 0 for v in per.values()),
                  "4. above zero under both cost stresses": all(runs[c].r.mean() > 0 for c in b.COSTS[1:]),
                  f"5. above random 97.5th percentile ({np.percentile(rnd, 97.5):+.3f}; random average {rnd.mean():+.3f}; random runs at least as good {100 * (rnd >= d.r.mean()).mean():.1f}%)": d.r.mean() > np.percentile(rnd, 97.5)}
        L += [f"- {k}: **{'PASS' if v else 'FAIL'}**" for k, v in checks.items()]
        L += ["", f"**{title}: {'PASSES - candidate for record-only forward testing' if all(checks.values()) else 'NOT SUPPORTED'}**", ""]
    L += ["## Does volume add anything? BUY average R (trades), primary costs. Information only", "", "| Version | average R | trades | total R |", "|---|---|---|---|"]
    for name, rule, x in (("V1 without volume condition", "V1 no volume", 1.0), ("V1 volume > 1.0x", "V1", 1.0), ("V1 volume > 1.2x", "V1", 1.2), ("V1 volume > 1.5x", "V1", 1.5),
                          ("V2 QUIET green candle (volume not above 1.0x)", "V2 quiet", 1.0), ("V2 volume > 1.0x", "V2", 1.0), ("V2 volume > 1.2x", "V2", 1.2), ("V2 volume > 1.5x", "V2", 1.5)):
        d = b.run(h1, M[b.COSTS[0]], signals(h1, rule, x)[0], 3.0)
        L.append(f"| {name} | {d.r.mean():+.3f} | {len(d)} | {d.r.sum():+.1f} |")
    out = b.ROOT / "reports" / "h1_momentum" / "REPORT_volume10.md"
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


def table_of(d):
    return b.table({k: b.stats(v) for k, v in d.items()})


if __name__ == "__main__":
    main()
