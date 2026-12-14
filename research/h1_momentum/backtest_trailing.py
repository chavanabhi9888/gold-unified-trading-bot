"""Trailing stop versions for the V1 BUY rule (PLAN_trailing.md). Research only. Writes reports/h1_momentum/REPORT_trailing.md."""
import numpy as np
import pandas as pd

import backtest as b
import backtest_volume10 as v

ARMS = ("Keep", "A breakeven", "B steps", "C late step", "D trail 1R after +1R", "E trail 1.2R")


def new_stop(arm, fill, dist, best, sl):
    """Stop for the NEXT candle, from the highest price seen so far. It never moves down."""
    up = (best - fill) / dist
    level = sl
    if arm == "A breakeven" and up >= 1:
        level = fill
    elif arm == "B steps":
        level = fill + dist if up >= 2 else fill if up >= 1 else sl
    elif arm == "C late step" and up >= 2:
        level = fill + dist
    elif arm == "D trail 1R after +1R" and up >= 1:
        level = best - dist
    elif arm == "E trail 1.2R":
        level = best - 1.2 * dist
    return max(sl, level)


def trade(M, i, arm):
    """BUY for a signal on H1 candle i. (R, exit M5 index, rule) or None."""
    e = i + 1
    if e + b.HOLD >= len(M["t1"]) or not M["atr"][i] > 0:
        return None
    a, z = M["i0"][e], M["i0"][e + b.HOLD]
    if z <= a or M["t5"][a] - M["t1"][e] > np.timedelta64(15, "m"):
        return None
    dist = b.STOP_ATR * M["atr"][i]
    fill = M["open"][a] + M["spread"][a]
    first = sl = fill - dist
    tp, best = fill + 3 * dist, -np.inf
    o, h, l = M["open"], M["high"], M["low"]
    for k in range(a, z):
        if l[k] <= sl:
            price = o[k] if k > a and o[k] < sl else sl
            return (price - fill) / dist, k, "stop" if sl == first else "moved stop"
        if h[k] >= tp:
            return 3.0, k, "target"
        best = max(best, h[k])
        if arm != "Keep":
            sl = new_stop(arm, fill, dist, best, sl)
    return (M["close"][z - 1] - fill) / dist, z - 1, "time"


def run(h1, M, sig, arm):
    rows, free = [], -1
    for i in np.flatnonzero(sig):
        if i + 1 >= len(M["i0"]) or M["i0"][i + 1] <= free:
            continue
        x = trade(M, i, arm)
        if x is None:
            continue
        free = x[1]
        rows.append(dict(i=i, signal_time=h1.time.iat[i], r=x[0], rule=x[2], exit=x[1]))
    return pd.DataFrame(rows)


def same_entries(M, base, arm):
    out = [trade(M, i, arm) for i in base.i]
    return pd.DataFrame(dict(i=base.i, signal_time=base.signal_time, r=[x[0] for x in out], rule=[x[2] for x in out], exit=[x[1] for x in out]))


def lower99(d):
    rng = np.random.default_rng(20261127)
    g = d.groupby(d.signal_time.dt.to_period("M")).r.agg(["sum", "size"]).to_numpy()
    pick = rng.integers(0, len(g), (20000, len(g)))
    return float(np.percentile(g[:, 0][pick].sum(1) / g[:, 1][pick].sum(1), 0.5))


def numbers(d):
    r = d.sort_values("exit").r.to_numpy()
    eq = np.concatenate([[0.0], r.cumsum()])
    streak = best = 0
    for x in r:
        streak = streak + 1 if x < -1e-9 else 0
        best = max(best, streak)
    return {"trades": len(d), "total R": round(r.sum(), 1), "average R": round(r.mean(), 3), "profitable %": round(100 * (r > 0.05).mean(), 1), "about breakeven %": round(100 * (np.abs(r) <= 0.05).mean(), 1),
            "full losses (-1R or worse) %": round(100 * (r <= -0.999).mean(), 1), "reached 3R": int((d.rule == "target").sum()), "largest fall R": round(float((np.maximum.accumulate(eq) - eq).max()), 1),
            "longest losing streak": best}


def path_facts(M, base):
    """How far Keep's losers went before the stop candle, and what happened to Keep's 3R winners on the way."""
    lost, back_entry, back_one = [], 0, 0
    winners = base[base.rule == "target"]
    for t in base[base.rule == "stop"].itertuples():
        a, dist = M["i0"][t.i + 1], b.STOP_ATR * M["atr"][t.i]
        fill = M["open"][a] + M["spread"][a]
        before = M["high"][a:t.exit]                      # candles BEFORE the stop candle
        lost.append((before.max() - fill) / dist if len(before) else 0.0)
    for t in winners.itertuples():
        a, dist = M["i0"][t.i + 1], b.STOP_ATR * M["atr"][t.i]
        fill = M["open"][a] + M["spread"][a]
        h, l = M["high"][a:t.exit + 1], M["low"][a:t.exit + 1]
        for level, back, name in ((1, 0, "e"), (2, 1, "o")):
            hit = np.flatnonzero(h >= fill + level * dist)
            if len(hit) and (l[hit[0] + 1:] <= fill + back * dist).any():
                back_entry += name == "e"
                back_one += name == "o"
    return np.array(lost), len(winners), back_entry, back_one


def main():
    h1 = pd.read_csv(b.RAW / "H1.csv.gz", parse_dates=["time"]).sort_values("time").reset_index(drop=True)
    m5 = pd.read_csv(b.RAW / "M5.csv.gz", parse_dates=["time"]).sort_values("time").reset_index(drop=True)
    h1 = h1[h1.time >= m5.time.iloc[0]].reset_index(drop=True)
    M = {c: b.market(h1, m5, c) for c in b.COSTS}
    sig = v.signals(h1, "V1")[0]
    P = M[b.COSTS[0]]
    base = run(h1, P, sig, "Keep")
    ref = b.run(h1, P, sig, 3.0)
    assert len(ref) == len(base) and np.abs(ref.r.to_numpy() - base.r.to_numpy()).max() < 1e-9
    L = ["# Trailing stop for the H1 breakout BUY", "", "Plan and pass rule: `research/h1_momentum/PLAN_trailing.md`.", "",
         f"Check: Keep reproduces the earlier V1 result exactly ({len(base)} trades, {base.r.sum():+.1f}R).", ""]
    lost, wins, back_entry, back_one = path_facts(P, base)
    L += ["## How far did Keep's losing trades go before the stop?", "", "| Reached before the stop | trades | share of losers |", "|---|---|---|"]
    L += [f"| +{x:g}R or more | {int((lost >= x).sum())} | {100 * (lost >= x).mean():.0f}% |" for x in (0.5, 1, 1.5, 2, 2.5)]
    L += ["", f"Losing (stopped) trades: {len(lost)}. 3R winners: {wins}. Of these winners, {back_entry} ({100 * back_entry / wins:.0f}%) came back to the ENTRY after first reaching +1R; "
          f"{back_one} ({100 * back_one / wins:.0f}%) came back to +1R after first reaching +2R.", ""]
    paired = {a: same_entries(P, base, a) for a in ARMS}
    L += ["## Same entries as Keep (main comparison)", ""] + b.table({a: numbers(d) for a, d in paired.items()}) + [""]
    change = {}
    for a in ARMS[1:]:
        d, k = paired[a], base
        diff = d.r.to_numpy() - k.r.to_numpy()
        change[a] = {"full losses made smaller": int(((k.r <= -0.999).to_numpy() & (diff > 1e-9)).sum()), "3R winners lost": int(((k.rule == "target").to_numpy() & (diff < -1e-9)).sum()),
                     "R gained on trades helped": round(float(diff[diff > 0].sum()), 1), "R lost on trades hurt": round(float(diff[diff < 0].sum()), 1), "net change R": round(float(diff.sum()), 1)}
    L += ["## What changes against Keep", ""] + b.table(change) + [""]
    L += ["## Pass rule", "", "| Version | difference per trade | 99% lower bound | by period 14-17 / 18-22 / 23-26 | stress A | stress B | result |", "|---|---|---|---|---|---|---|"]
    stress = {c: run(h1, M[c], sig, "Keep") for c in b.COSTS[1:]}
    for a in ARMS[1:]:
        diff = pd.DataFrame(dict(signal_time=base.signal_time, r=paired[a].r - base.r))
        low = lower99(diff)
        per = [float(diff[diff.signal_time.dt.year.between(int(x), int(y))].r.mean()) for _, x, y in b.PERIODS]
        st = [float((same_entries(M[c], stress[c], a).r - stress[c].r).mean()) for c in b.COSTS[1:]]
        ok = diff.r.mean() > 0 and low > 0 and min(per) > 0 and min(st) > 0
        L.append(f"| {a} | {diff.r.mean():+.3f} | {low:+.3f} | {' / '.join(f'{x:+.3f}' for x in per)} | {st[0]:+.3f} | {st[1]:+.3f} | {'BETTER' if ok else 'not shown better'} |")
    L += ["", "## Each version on its own (one trade at a time)", ""]
    for c in b.COSTS:
        L += [f"### {c}", ""] + b.table({a: numbers(run(h1, M[c], sig, a)) for a in ARMS}) + [""]
    per = {}
    for p, x, y in b.PERIODS:
        per[p] = {a: round(float(d[d.signal_time.dt.year.between(int(x), int(y))].r.sum()), 1) for a, d in paired.items()}
    L += ["## Total R by period (same entries)", ""] + b.table(per) + [""]
    (b.ROOT / "reports" / "h1_momentum" / "REPORT_trailing.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
