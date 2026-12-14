"""The owner's stop / target rule on GB4 (PLAN_owner_rule.md). Research only. Writes reports/h1_momentum/REPORT_owner_rule.md."""
import numpy as np
import pandas as pd

import backtest as b
import backtest_trailing as t
import backtest_volume10 as v

STOPS = ("never moved", "U1 at touch", "U2 entry", "U3 after H1 close")
TARGETS = ("3R", "4R", "by market")


def strong_market(h1, h4, d1):
    """True per H1 candle when the plan's trend conditions held at its close (finished candles only)."""
    closes = (h1.time + pd.Timedelta(hours=1)).to_numpy()
    ema = lambda s, n: s.ewm(span=n, adjust=False).mean()
    d_ok = (d1.close > ema(d1.close, 200)).to_numpy()
    h_ok = ((h4.close > ema(h4.close, 20)) & (ema(h4.close, 20) > ema(h4.close, 50))).to_numpy()
    di = np.searchsorted((d1.time + pd.Timedelta(days=1)).to_numpy(), closes, side="right") - 1
    hi = np.searchsorted((h4.time + pd.Timedelta(hours=4)).to_numpy(), closes, side="right") - 1
    return d_ok[np.maximum(di, 0)] & h_ok[np.maximum(hi, 0)] & (di >= 0) & (hi >= 0)


def trade(M, i, mode, rr):
    """BUY for a signal on H1 candle i. (R, exit M5 index, rule) or None."""
    e = i + 1
    if e + b.HOLD >= len(M["t1"]) or not M["atr"][i] > 0:
        return None
    a, z = M["i0"][e], M["i0"][e + b.HOLD]
    if z <= a or M["t5"][a] - M["t1"][e] > np.timedelta64(15, "m"):
        return None
    dist = b.STOP_ATR * M["atr"][i]
    fill = M["open"][a] + M["spread"][a]
    sl, tp, one, moved = fill - dist, fill + rr * dist, fill + dist, False
    o, h, l, c = M["open"], M["high"], M["low"], M["close"]
    ends = set(M["i0"][e + 1:e + b.HOLD + 1] - 1)                                   # last M5 candle of each H1 candle
    for k in range(a, z):
        if l[k] <= sl or (moved and o[k] <= sl):
            price = o[k] if k > a and o[k] < sl else sl
            return (price - fill) / dist, k, "moved stop" if moved else "stop"
        if h[k] >= tp:
            return rr, k, "target"
        if not moved:
            if mode == "U1 at touch" and h[k] >= one:
                sl, moved = one, True
            elif mode == "U2 entry" and h[k] >= one:
                sl, moved = fill, True
            elif mode == "U3 after H1 close" and k in ends and c[k] > one:
                sl, moved = one, True
    return (c[z - 1] - fill) / dist, z - 1, "time"


def targets(name, strong):
    return np.full(len(strong), 3.0 if name == "3R" else 4.0) if name != "by market" else np.where(strong, 4.0, 3.0)


def run(h1, M, sig, mode, rr):
    rows, free = [], -1
    for i in np.flatnonzero(sig):
        if i + 1 >= len(M["i0"]) or M["i0"][i + 1] <= free:
            continue
        x = trade(M, i, mode, rr[i])
        if x is None:
            continue
        free = x[1]
        rows.append(dict(i=i, signal_time=h1.time.iat[i], r=x[0], rule=x[2], exit=x[1]))
    return pd.DataFrame(rows)


def lower(diff, months, n=20000):
    rng = np.random.default_rng(20261127)
    g = pd.DataFrame(dict(m=months, d=diff)).groupby("m").d.agg(["sum", "size"]).to_numpy()
    pick = rng.integers(0, len(g), (n, len(g)))
    return float(np.percentile(g[:, 0][pick].sum(1) / g[:, 1][pick].sum(1), 100 * 0.0167 / 2))


def summary(d):
    n = t.numbers(d.assign(side=1))
    return {"trades": len(d), "profitable %": round(100 * (d.r > 0).mean(), 1), "hit target": int((d.rule == "target").sum()), "average R": round(d.r.mean(), 3),
            "total R": round(d.r.sum(), 1), "largest fall R": n["largest fall R"]}


def main():
    read = lambda tf: pd.read_csv(b.RAW / f"{tf}.csv.gz", parse_dates=["time"]).sort_values("time").reset_index(drop=True)
    h1, m5, h4, d1 = read("H1"), read("M5"), read("H4"), read("D1")
    h1 = h1[h1.time >= m5.time.iloc[0]].reset_index(drop=True)
    M = {c: b.market(h1, m5, c) for c in b.COSTS}
    sig = v.signals(h1, "V1")[0]
    strong = strong_market(h1, h4, d1)
    cut = 30000                                                                      # no look-ahead
    end = h1.time.iloc[cut - 1]
    assert (strong_market(h1.iloc[:cut], h4[h4.time <= end], d1[d1.time <= end]) == strong[:cut]).all()
    runs = {(s, g, c): run(h1, M[c], sig, s, targets(g, strong)) for s in STOPS for g in TARGETS for c in b.COSTS}
    P = b.COSTS[0]
    base = runs[("never moved", "4R", P)]
    check = b.run(h1, M[P], sig, 4.0)
    assert len(check) == len(base) == 934 and np.allclose(check.r, base.r)
    L = ["# The owner's stop / target rule on GB4", "", "Plan and pass rule: `research/h1_momentum/PLAN_owner_rule.md`. Gold 2014 to 20 Nov 2026 (in-sample).", "",
         f"Market judged strong for {int(strong[base.i].sum())} of GB4's {len(base)} trades.", ""]
    for c in b.COSTS:
        L += [f"## {c}", ""] + b.table({f"{s}, target {g}": summary(runs[(s, g, c)]) for s in STOPS for g in TARGETS}) + [""]
    L += ["## Pass rule (owner versions, target by market, against GB4)", ""]
    for s in STOPS[1:]:
        d = runs[(s, "by market", P)]
        rr = targets("by market", strong)
        same = np.array([trade(M[P], i, s, rr[i])[0] for i in base.i])
        diff = same - base.r.to_numpy()
        low = lower(diff, base.signal_time.dt.to_period("M"))
        per = [(float(d[d.signal_time.dt.year.between(int(x), int(y))].r.sum()), float(base[base.signal_time.dt.year.between(int(x), int(y))].r.sum())) for _, x, y in b.PERIODS]
        checks = {f"1. total {d.r.sum():+.1f}R against {base.r.sum():+.1f}R": d.r.sum() > base.r.sum(),
                  "2. higher under both cost stresses": all(runs[(s, "by market", c)].r.sum() > runs[("never moved", "4R", c)].r.sum() for c in b.COSTS[1:]),
                  f"3. largest fall {summary(d)['largest fall R']} against {summary(base)['largest fall R']}": summary(d)["largest fall R"] <= summary(base)["largest fall R"],
                  "4. higher in at least 2 of 3 periods (" + " / ".join(f"{x:+.0f} vs {y:+.0f}" for x, y in per) + ")": sum(x > y for x, y in per) >= 2,
                  f"5. same entries: difference {diff.mean():+.3f}R, lower bound {low:+.3f}": diff.mean() > 0 and low > 0}
        L += [f"### {s}"] + [f"- {k}: **{'PASS' if ok else 'FAIL'}**" for k, ok in checks.items()] + ["", f"**{'BETTER' if all(checks.values()) else 'NOT SHOWN BETTER'}**", ""]
    out = b.ROOT / "reports" / "h1_momentum" / "REPORT_owner_rule.md"
    out.write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
