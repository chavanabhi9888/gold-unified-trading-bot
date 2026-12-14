"""H1 momentum breakout test (PLAN.md). Research only. Writes reports/h1_momentum/."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(r"C:\GOLD_UNIFIED")
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research" / "h4pb_concurrency"))
from compare import PERIODS, RAW, month_bootstrap, table  # noqa: E402
from gold_unified.native_shadow import _spread_eff  # noqa: E402

BASE = dict(lookback=24, body=1.0, volume=1.5, rr=3.0)
STOP_ATR, HOLD, VOL_N, DRAWS = 1.5, 48, 20, 5000
COSTS = ("Primary: recorded spread", "Stress A: $0.55 spread", "Stress B: spread + $0.20 slippage")
VARIANTS = (("lookback", 12), ("lookback", 48), ("body", 0.75), ("body", 1.5), ("volume", 1.2), ("volume", 2.0), ("rr", 2.0))


def atr_before(h1):
    prev = h1.close.shift()
    tr = pd.concat([h1.high - h1.low, (h1.high - prev).abs(), (h1.low - prev).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / 14, adjust=False).mean().shift(1)


def signals(h1, p):
    """+1 BUY / -1 SELL / 0 for every H1 candle, using only that candle and earlier ones."""
    atr = atr_before(h1)
    top = h1.high.rolling(p["lookback"]).max().shift(1)
    bottom = h1.low.rolling(p["lookback"]).min().shift(1)
    loud = h1.tick_volume > p["volume"] * h1.tick_volume.rolling(VOL_N).mean().shift(1)
    above, below = h1.close > top, h1.close < bottom
    buy = above & ~above.shift(1, fill_value=False) & (h1.close - h1.open >= p["body"] * atr) & loud
    sell = below & ~below.shift(1, fill_value=False) & (h1.open - h1.close >= p["body"] * atr) & loud
    out = np.where(buy, 1, np.where(sell, -1, 0))
    out[:250] = 0                                            # warm-up
    return out


def market(h1, m5, cost):
    spread = _spread_eff(m5, 0.01).to_numpy(float)
    if cost == COSTS[1]:
        spread = np.full(len(m5), 0.55)
    elif cost == COSTS[2]:
        spread = spread + 0.20
    t5, t1 = m5.time.to_numpy(), h1.time.to_numpy()
    i0 = np.searchsorted(t5, t1)                             # first M5 candle of each H1 candle
    return dict(t5=t5, t1=t1, i0=i0, atr=atr_before(h1).to_numpy(float), spread=spread, **{k: m5[k].to_numpy(float) for k in ("open", "high", "low", "close")})


def trade(M, i, d, rr):
    """Trade for a signal on H1 candle i. Returns (R, exit M5 index, rule) or None (unfinished / no M5 data)."""
    e = i + 1
    if e + HOLD >= len(M["t1"]) or not M["atr"][i] > 0:
        return None
    a, b = M["i0"][e], M["i0"][e + HOLD]
    if b <= a or M["t5"][a] - M["t1"][e] > np.timedelta64(15, "m"):
        return None
    dist = STOP_ATR * M["atr"][i]
    fill = M["open"][a] + d * M["spread"][a]
    sl, tp = fill - d * dist, fill + d * rr * dist
    o, h, l = M["open"][a:b], M["high"][a:b], M["low"][a:b]
    stop = (l <= sl) if d > 0 else (h >= sl)
    goal = (h >= tp) if d > 0 else (l <= tp)
    hit = stop | goal
    if not hit.any():
        return d * (M["close"][b - 1] - fill) / dist, b - 1, "time"
    k = int(hit.argmax())
    if stop[k]:
        price = o[k] if k > 0 and d * (o[k] - sl) < 0 else sl
        return d * (price - fill) / dist, a + k, "stop"
    return rr, a + k, "target"


def run(h1, M, sig, rr):
    rows, free = [], -1
    for i in np.flatnonzero(sig):
        if i + 1 >= len(M["i0"]) or M["i0"][i + 1] <= free:
            continue
        x = trade(M, i, int(sig[i]), rr)
        if x is None:
            continue
        free = x[1]
        rows.append(dict(signal_time=h1.time.iat[i], side=int(sig[i]), r=x[0], rule=x[2], exit=x[1]))
    return pd.DataFrame(rows, columns=["signal_time", "side", "r", "rule", "exit"])


def stats(d):
    if not len(d):
        return {"trades": 0}
    r = d.sort_values("exit").r.to_numpy()
    eq = np.concatenate([[0.0], r.cumsum()])
    streak = best = 0
    for v in r:
        streak = streak + 1 if v < 0 else 0
        best = max(best, streak)
    lo, hi = month_bootstrap(d)
    return {"trades": len(d), "win %": round(100 * (r > 0).mean(), 1), "average R": round(r.mean(), 3), "95% range": f"{lo:+.3f} to {hi:+.3f}", "total R": round(r.sum(), 1),
            "largest drawdown R (closed trades)": round(float((np.maximum.accumulate(eq) - eq).max()), 1), "longest losing streak": best,
            "hit 3R target": int((d.rule == "target").sum())}


def random_means(h1, M, taken, rr, seed=20261127):
    """Average R of random entries matched to the real trades by side and year."""
    years = h1.time.dt.year.to_numpy()
    rng = np.random.default_rng(seed)
    need = taken.groupby([taken.signal_time.dt.year, "side"]).size()
    totals = {s: np.zeros(DRAWS) for s in (1, -1)}
    for (year, side), n in need.items():
        pool = [trade(M, i, side, rr) for i in np.flatnonzero((years == year) & (np.arange(len(h1)) >= 250))]
        pool = np.array([x[0] for x in pool if x is not None])
        totals[side] += pool[rng.integers(0, len(pool), (DRAWS, n))].sum(1)
    n = {s: int((taken.side == s).sum()) for s in (1, -1)}
    return {"Both": (totals[1] + totals[-1]) / (n[1] + n[-1]), "BUY": totals[1] / n[1], "SELL": totals[-1] / n[-1]}


def groups(d):
    return (("Both", d), ("BUY", d[d.side > 0]), ("SELL", d[d.side < 0]))


def main():
    h1 = pd.read_csv(RAW / "H1.csv.gz", parse_dates=["time"]).sort_values("time").reset_index(drop=True)
    m5 = pd.read_csv(RAW / "M5.csv.gz", parse_dates=["time"]).sort_values("time").reset_index(drop=True)
    h1 = h1[h1.time >= m5.time.iloc[0]].reset_index(drop=True)
    sig = signals(h1, BASE)
    # no look-ahead: cutting the data after a candle must not change any earlier signal
    for cut in (5000, 30000, len(h1) - 100):
        assert (signals(h1.iloc[:cut].copy(), BASE) == sig[:cut]).all()
    L = ["# H1 momentum breakout, BUY and SELL", "", "Plan, rule and pass conditions: `research/h1_momentum/PLAN.md`.", "",
         f"Data: {h1.time.iloc[0]:%d %b %Y} to {h1.time.iloc[-1]:%d %b %Y}.", ""]
    results = {}
    for cost in COSTS:
        M = market(h1, m5, cost)
        d = results[cost] = run(h1, M, sig, BASE["rr"])
        L += [f"## {cost}", ""] + table({n: stats(x) for n, x in groups(d)}) + [""]
        if cost == COSTS[0]:
            primary, PM = d, M
    per = {}
    for p, a, b in PERIODS:
        x = primary[primary.signal_time.dt.year.between(int(a), int(b))]
        per[p] = {f"{n} {k}": v for n, y in groups(x) for k, v in (("trades", len(y)), ("average R", round(y.r.mean(), 3)), ("total R", round(y.r.sum(), 1)))}
    L += ["## By period (primary)", ""] + table(per) + [""]
    yearly = {str(y): {"trades": len(x), "total R": round(x.r.sum(), 1)} for y, x in primary.groupby(primary.signal_time.dt.year)}
    L += ["## By year (primary)", "", "| Year | trades | total R |", "|---|---|---|"] + [f"| {y} | {v['trades']} | {v['total R']} |" for y, v in yearly.items()] + [""]
    rnd = random_means(h1, PM, primary, BASE["rr"])
    comp = {n: {"signal average R": round(x.r.mean(), 3), "random average R": round(rnd[n].mean(), 3), "random 95th percentile": round(float(np.percentile(rnd[n], 95)), 3),
                "random runs at least as good %": round(100 * float((rnd[n] >= x.r.mean()).mean()), 1)} for n, x in groups(primary)}
    L += ["## Against random entries (same side, year, stop, target and costs)", ""] + table(comp) + [""]
    lo, _ = month_bootstrap(primary)
    checks = {"1. at least 200 trades": len(primary) >= 200,
              "2. average above zero, lower 95% bound above zero": primary.r.mean() > 0 and lo > 0,
              "3. above zero in all three periods": all(per[p]["Both average R"] > 0 for p, _, _ in PERIODS),
              "4. above zero under both cost stresses": all(results[c].r.mean() > 0 for c in COSTS[1:]),
              "5. above the random 95th percentile": primary.r.mean() > np.percentile(rnd["Both"], 95)}
    L += ["## Pass rule", ""] + [f"- {k}: **{'PASS' if v else 'FAIL'}**" for k, v in checks.items()] + [""]
    sens = {}
    for key, value in (("primary", None),) + VARIANTS:
        p = dict(BASE, **({} if value is None else {key: value}))
        d = run(h1, PM, signals(h1, p), p["rr"])
        sens["primary" if value is None else f"{key} {value:g}"] = {n: f"{x.r.mean():+.3f} ({len(x)})" for n, x in groups(d)}
    L += ["## Sensitivity: average R (trades). Information only", "", "| Rule | Both | BUY | SELL |", "|---|---|---|---|"] + [f"| {k} | {v['Both']} | {v['BUY']} | {v['SELL']} |" for k, v in sens.items()] + [""]
    L += [f"## Verdict under the pre-written rule: {'PASSES - candidate for record-only forward testing' if all(checks.values()) else 'NOT SUPPORTED'}", ""]
    out = ROOT / "reports" / "h1_momentum"
    out.mkdir(parents=True, exist_ok=True)
    (out / "REPORT.md").write_text("\n".join(L), encoding="utf-8")
    primary.drop(columns="exit").to_csv(out / "trades.csv", index=False)
    print("\n".join(L))


if __name__ == "__main__":
    main()
