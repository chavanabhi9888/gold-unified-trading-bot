"""SCALP2: $2 net target gold scalp (PLAN.md). Research only. Writes reports/scalp2/."""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
M1_FILE = ROOT / "work" / "repro_s4" / "src" / "datastore" / "GOLD_M1.parquet"
OUT = ROOT / "reports" / "scalp2"
DEV, HOLD_START = pd.Timestamp("2021-11-21"), pd.Timestamp("2025-01-01")
GOAL, STOPS, HOLD_MIN, MAX_SPREAD, DRAWS = 2.0, (2.0, 4.0, 6.0), 60, 0.60, 2000
IDEAS = {"A": "burst", "B": "trend pullback", "C": "snap-back", "D": "opening range"}
COSTS = {"primary": (None, 0.10), "stress": (None, 0.20), "demo-like": (0.27, 0.0)}      # (fixed spread or recorded, slippage per market fill)


def load():
    d = pd.read_parquet(M1_FILE)
    d["time"] = d.time.dt.tz_localize(None)                                            # UTC
    d = d[d.time >= DEV - pd.Timedelta(days=60)].sort_values("time").reset_index(drop=True)
    sp = d.spread.astype(float).where(d.spread > 0).ffill().fillna(35) * 0.01
    return d.assign(spread=sp)[["time", "open", "high", "low", "close", "volume", "spread"]]


def bars(m1, rule):
    g = m1.set_index("time").resample(rule, label="left", closed="left")
    return g.agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna().reset_index()


def signals(m5, h1):
    """{idea: int array, +1 BUY / -1 SELL / 0 for every M5 candle}, using only that candle and earlier ones."""
    o, h, l, c, vol = m5.open, m5.high, m5.low, m5.close, m5.volume.astype(float)
    closes = m5.time + pd.Timedelta(minutes=5)
    minute = closes.dt.hour * 60 + closes.dt.minute
    session = ((minute >= 7 * 60) & (minute <= 20 * 60)).to_numpy()
    pc = c.shift(1)
    atr = pd.concat([h - l, (h - pc).abs(), (l - pc).abs()], axis=1).max(axis=1).ewm(alpha=1 / 14, adjust=False).mean().shift(1)
    out = {}
    # A: burst
    top, bottom = h.rolling(12).max().shift(1), l.rolling(12).min().shift(1)
    loud = vol > 1.5 * vol.rolling(20).mean().shift(1)
    above, below = c > top, c < bottom
    buy = above & ~above.shift(1, fill_value=False) & (c - o >= atr) & loud
    sell = below & ~below.shift(1, fill_value=False) & (o - c >= atr) & loud
    out["A"] = (buy, sell)
    # B: trend pullback with the last FINISHED H1 candle
    e20h, e50h = h1.close.ewm(span=20, adjust=False).mean(), h1.close.ewm(span=50, adjust=False).mean()
    up, down = ((h1.close > e50h) & (e20h > e50h)).to_numpy(), ((h1.close < e50h) & (e20h < e50h)).to_numpy()
    i = np.searchsorted((h1.time + pd.Timedelta(hours=1)).to_numpy(), closes.to_numpy(), side="right") - 1
    up, down = up[np.maximum(i, 0)] & (i >= 0), down[np.maximum(i, 0)] & (i >= 0)
    e20 = c.ewm(span=20, adjust=False).mean()
    buy = up & (l <= e20) & (c > e20) & (c > o) & (l.shift(1) > e20.shift(1))
    sell = down & (h >= e20) & (c < e20) & (c < o) & (h.shift(1) < e20.shift(1))
    out["B"] = (buy, sell)
    # C: snap-back into the band
    mid, sd = c.rolling(20).mean(), c.rolling(20).std(ddof=0)
    lower, upper = mid - 2 * sd, mid + 2 * sd
    buy = (c.shift(1) < lower.shift(1)) & (c > o) & (c > lower)
    sell = (c.shift(1) > upper.shift(1)) & (c < o) & (c < upper)
    out["C"] = (buy, sell)
    # D: opening-range breakout
    buy, sell = np.zeros(len(m5), bool), np.zeros(len(m5), bool)
    day = m5.time.dt.normalize()
    opening = (m5.time.dt.hour * 60 + m5.time.dt.minute).to_numpy()
    for start in (7 * 60, 13 * 60 + 30):
        in_range = (opening >= start) & (opening < start + 15)
        rng = pd.DataFrame(dict(day=day[in_range], h=h[in_range], l=l[in_range])).groupby("day").agg(h=("h", "max"), l=("l", "min"), n=("h", "size"))
        rng = rng[rng.n == 3]
        window = (opening >= start + 15) & (opening < start + 75)
        hi, lo = day.map(rng.h).to_numpy(float), day.map(rng.l).to_numpy(float)
        for flags, cond in ((buy, window & (c.to_numpy() > hi)), (sell, window & (c.to_numpy() < lo))):
            first = pd.Series(day[cond].values, index=np.flatnonzero(cond)).drop_duplicates().index
            flags[first] = True
    out["D"] = (buy, sell)
    result = {}
    for k, (b, s) in out.items():
        b, s = np.asarray(b, bool) & session, np.asarray(s, bool) & session
        x = np.where(b & ~s, 1, np.where(s & ~b, -1, 0))
        x[:300] = 0                                                                    # warm-up
        result[k] = x
    return result


def market(m1, cost):
    fixed, slip = COSTS[cost]
    spread = m1.spread.to_numpy(float) if fixed is None else np.full(len(m1), fixed)
    return dict(t=m1.time.to_numpy(), o=m1.open.to_numpy(float), h=m1.high.to_numpy(float), l=m1.low.to_numpy(float), c=m1.close.to_numpy(float),
                spread=spread, recorded=m1.spread.to_numpy(float), slip=slip)


def trade(M, a, side, stop):
    """Entry at the open of M1 candle a. Returns (net dollars at 0.01 lot, exit index, rule) or None (not finished in the data)."""
    sp, slip, t = M["spread"], M["slip"], M["t"]
    fill = M["o"][a] + (sp[a] + slip if side > 0 else -slip)                           # bid chart: a BUY pays the spread at entry, a SELL at exit
    sl, tp = fill - side * stop, fill + side * GOAL
    z = int(np.searchsorted(t, t[a] + np.timedelta64(HOLD_MIN, "m")))
    if z >= len(t):
        return None
    add = 0.0 if side > 0 else sp[a:z]
    o, h, l = M["o"][a:z] + add, M["h"][a:z] + add, M["l"][a:z] + add
    stopped = (l <= sl) if side > 0 else (h >= sl)
    reached = (h >= tp) if side > 0 else (l <= tp)
    hit = stopped | reached
    if hit.any():
        k = int(hit.argmax())
        if stopped[k]:
            price = o[k] if k > 0 and side * (o[k] - sl) < 0 else sl
            return side * (price - fill) - slip, a + k, "stop"
        return GOAL, a + k, "target"
    price = M["c"][z - 1] + (0.0 if side > 0 else sp[z - 1])
    return side * (price - fill) - slip, z - 1, "time"


def entries(M, m5, sig):
    """(signal candle index, M1 entry index, side) for every signal that has a next M1 candle within 5 minutes and an acceptable spread."""
    idx = np.flatnonzero(sig)
    want = (m5.time.to_numpy()[idx] + np.timedelta64(5, "m")).astype(M["t"].dtype)
    a = np.searchsorted(M["t"], want)
    out = []
    for i, j, w in zip(idx, a, want):
        if j < len(M["t"]) and M["t"][j] - w <= np.timedelta64(5, "m") and M["recorded"][j] <= MAX_SPREAD + 1e-9:
            out.append((i, int(j), int(sig[i])))
    return out


def run(M, items, stop):
    rows, free = [], -1
    for i, a, side in items:
        if a <= free:
            continue
        x = trade(M, a, side, stop)
        if x is None:
            continue
        free = x[1]
        rows.append((a, M["t"][a], M["t"][x[1]], side, x[0], x[2]))
    return pd.DataFrame(rows, columns=["a", "entry", "exit", "side", "usd", "rule"])


def summary(d):
    if not len(d):
        return dict(trades=0, won=0.0, avg=0.0, profit=0.0, loss=0.0, net=0.0, fall=0.0)
    u = d.usd.to_numpy()
    eq = np.concatenate([[0.0], u.cumsum()])
    return dict(trades=len(u), won=100 * (u > 0).mean(), avg=u.mean(), profit=u[u > 0].sum(), loss=u[u <= 0].sum(), net=u.sum(), fall=(np.maximum.accumulate(eq) - eq).max())


def month_range(d, n=20000):
    g = d.assign(m=pd.DatetimeIndex(d.entry).to_period("M")).groupby("m").usd.agg(["sum", "size"]).to_numpy()
    pick = np.random.default_rng(20261128).integers(0, len(g), (n, len(g)))
    means = g[:, 0][pick].sum(1) / g[:, 1][pick].sum(1)
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def random_means(M, d, stop, per_cell=3000):
    """Average of random entries matched to the real trades by side, year and hour."""
    t = pd.DatetimeIndex(M["t"])
    year, hour = t.year.to_numpy(), t.hour.to_numpy()
    rng = np.random.default_rng(20261128)
    real = pd.DatetimeIndex(d.entry)
    need = d.assign(y=real.year, hr=real.hour).groupby(["y", "hr", "side"]).size()
    total = np.zeros(DRAWS)
    for (y, hr, side), n in need.items():
        pool = np.flatnonzero((year == y) & (hour == hr) & (M["recorded"] <= MAX_SPREAD + 1e-9) & (t >= HOLD_START))
        pool = rng.choice(pool, min(per_cell, len(pool)), replace=False)
        values = np.array([x[0] for x in (trade(M, int(a), side, stop) for a in pool) if x is not None])
        total += values[rng.integers(0, len(values), (DRAWS, n))].sum(1)
    return total / len(d)


def table(rows):
    cols = list(next(iter(rows.values())))
    return ["| | " + " | ".join(cols) + " |", "|---" * (len(cols) + 1) + "|"] + [f"| {k} | " + " | ".join(str(v[c]) for c in cols) + " |" for k, v in rows.items()]


def show(s):
    return {"trades": s["trades"], "won %": round(s["won"], 1), "average $": round(s["avg"], 3), "profit $": round(s["profit"]), "loss $": round(s["loss"]), "net $": round(s["net"]), "worst fall $": round(s["fall"])}


def main():
    m1 = load()
    m5, h1 = bars(m1, "5min"), bars(m1, "60min")
    sig = signals(m5, h1)
    for cut in (len(m5) // 2, len(m5) - 500):                                          # no look-ahead
        end = m5.time.iloc[cut - 1] + pd.Timedelta(minutes=5)
        part = signals(m5.iloc[:cut].copy(), h1[h1.time < end].copy())
        assert all((part[k] == sig[k][:cut]).all() for k in sig)
    M = {c: market(m1, c) for c in COSTS}
    runs = {}
    for cost in COSTS:
        for k in IDEAS:
            items = [x for x in entries(M[cost], m5, sig[k]) if m5.time.iat[x[0]] >= DEV]
            for stop in STOPS:
                runs[(k, stop, cost)] = run(M[cost], items, stop)
    dev = lambda d: d[d.entry < HOLD_START]
    hold = lambda d: d[d.entry >= HOLD_START]
    name = lambda k, s: f"{k} {IDEAS[k]}, stop ${s:.0f}"
    L = ["# SCALP2: $2 net target gold scalp", "", "Plan and pass rule (written first): `research/scalp2/PLAN.md`.", "",
         f"Data: GOLD M1, {m1.time.iloc[0]:%d %b %Y} to {m1.time.iloc[-1]:%d %b %Y}. Dollars are for 0.01 lot.", ""]
    for cost in COSTS:
        for label, part in (("Development (Nov 2021 to Dec 2024)", dev), ("Holdout (2025 and 2026)", hold)):
            L += [f"## {cost} costs: {label}", ""] + table({name(k, s): show(summary(part(runs[(k, s, cost)]))) for k in IDEAS for s in STOPS}) + [""]
    eligible = [(summary(dev(runs[(k, s, "primary")]))["avg"], k, s) for k in IDEAS for s in STOPS if len(dev(runs[(k, s, "primary")])) >= 300]
    _, k, s = max(eligible)
    d, hd = dev(runs[(k, s, "primary")]), hold(runs[(k, s, "primary")])
    low, high = month_range(hd)
    rnd = random_means(M["primary"], hd, s)
    stress = summary(hold(runs[(k, s, "stress")]))["avg"]
    checks = {f"1. development average ${summary(d)['avg']:+.3f}": summary(d)["avg"] > 0,
              f"2. holdout {len(hd)} trades, average ${summary(hd)['avg']:+.3f}": len(hd) >= 200 and summary(hd)["avg"] > 0,
              f"3. holdout 95% range ${low:+.3f} to ${high:+.3f}": low > 0,
              f"4. holdout average under stress costs ${stress:+.3f}": stress > 0,
              f"5. random entries: middle ${np.median(rnd):+.3f}, 95th percentile ${np.percentile(rnd, 95):+.3f}": summary(hd)["avg"] > np.percentile(rnd, 95)}
    L += [f"## Chosen on development: {name(k, s)}", ""] + [f"- {c}: **{'PASS' if ok else 'FAIL'}**" for c, ok in checks.items()] + [""]
    L += [f"## Verdict under the pre-written rule: {'SUPPORTED' if all(checks.values()) else 'NOT SUPPORTED'}", ""]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "REPORT.md").write_text("\n".join(L), encoding="utf-8")
    pd.concat([r.assign(variant=name(k, s)) for (k, s, c), r in runs.items() if c == "primary"]).drop(columns="a").to_csv(OUT / "trades_primary.csv", index=False)
    print("\n".join(L))


if __name__ == "__main__":
    main()
