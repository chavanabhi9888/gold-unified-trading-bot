"""Pattern learning on M1 EMA 9/21 crosses (PLAN.md). Research only. 2015-2022 only; every fact uses only candles up to the cross candle."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
M1_FILE = ROOT / "work" / "repro_s4" / "src" / "datastore" / "GOLD_M1.parquet"
OUT = ROOT / "reports" / "ma_learn_m1"
START, CHOOSE, CHECK, END = (pd.Timestamp(x) for x in ("2015-01-01", "2019-01-01", "2020-01-01", "2023-01-01"))
PAIRS = [(sl, tp) for sl in (1.0, 1.5, 2.0, 3.0) for tp in (1.0, 1.5, 2.0, 3.0, 4.0)]
FRACTIONS = (0.20, 0.10, 0.05, 0.02)
HOLD, SLIP, SEED = 60, 0.10, 20261129


def load():
    d = pd.read_parquet(M1_FILE, columns=["time_server", "open", "high", "low", "close", "volume", "spread"]).rename(columns={"time_server": "time"})
    d = d[(d.time >= "2014-06-01") & (d.time < END)].sort_values("time").drop_duplicates("time").reset_index(drop=True)
    d["spread"] = d.spread.astype(float).where(d.spread > 0).ffill().fillna(35) * 0.01
    assert d.time.max() < END
    return d


def wilder(x, n=14):
    return x.ewm(alpha=1 / n, adjust=False).mean()


def facts(d):
    """(cross candle indices, sides, matrix of facts, names, ATR at each cross). Mirrored by side so BUY and SELL read the same."""
    o, h, l, c, v = d.open, d.high, d.low, d.close, d.volume.astype(float)
    ema = {n: c.ewm(span=n, adjust=False).mean() for n in (9, 21, 50, 200)}
    pc = c.shift(1)
    atr = wilder(pd.concat([h - l, (h - pc).abs(), (l - pc).abs()], axis=1).max(axis=1))
    diff = (ema[9] - ema[21]).to_numpy()
    prev = np.r_[np.nan, diff[:-1]]
    cross = np.where((diff > 0) & (prev <= 0), 1, np.where((diff < 0) & (prev >= 0), -1, 0))
    cross[:3000] = 0
    k = np.flatnonzero(cross)
    s = cross[k].astype(float)
    A = atr.to_numpy()[k]
    cols, names = [], []

    def add(name, values, signed=False, scale=False):
        x = np.asarray(values, float)[k] if len(values) == len(c) else np.asarray(values, float)
        if scale:
            x = x / A
        if signed:
            x = x * s
        cols.append(x)
        names.append(name)

    add("gap between 9 and 21", ema[9] - ema[21], True, True)
    for n, spans in ((9, (1, 3, 5, 10)), (21, (3, 5, 10, 20)), (50, (10, 30)), (200, (30, 100))):
        for m in spans:
            add(f"EMA{n} slope over {m}", ema[n] - ema[n].shift(m), True, True)
    for n in (9, 21, 50, 200):
        add(f"close above EMA{n}", c - ema[n], True, True)
    add("EMA21 above EMA50", ema[21] - ema[50], True, True)
    add("EMA50 above EMA200", ema[50] - ema[200], True, True)
    body = c - o
    upper, lower = h - np.maximum(o, c), np.minimum(o, c) - l
    for lag in range(3):
        tag = ["cross candle", "1 before", "2 before"][lag]
        add(f"{tag}: body in trade direction", body.shift(lag), True, True)
        add(f"{tag}: range", (h - l).shift(lag), False, True)
        up, lo = upper.shift(lag).to_numpy()[k] / A, lower.shift(lag).to_numpy()[k] / A
        add(f"{tag}: wick against the trade", np.where(s > 0, up, lo))
        add(f"{tag}: wick with the trade", np.where(s > 0, lo, up))
    engulf = ((body > 0) & (body.shift(1) < 0) & (c >= o.shift(1)) & (o <= c.shift(1))).astype(float) - ((body < 0) & (body.shift(1) > 0) & (c <= o.shift(1)) & (o >= c.shift(1))).astype(float)
    add("engulfing in trade direction", engulf, True)
    hammer = ((lower >= 2.5 * body.abs()) & (lower >= 0.6 * (h - l))).astype(float) - ((upper >= 2.5 * body.abs()) & (upper >= 0.6 * (h - l))).astype(float)
    add("pin bar in trade direction", hammer, True)
    colour = np.sign(body)
    run = colour.groupby((colour != colour.shift()).cumsum()).cumcount() + 1
    add("run of same-colour candles (signed)", run * colour, True)
    vavg = v.rolling(20).mean().shift(1)
    add("volume against 20 average", v / vavg)
    add("previous volume against 20 average", v.shift(1) / vavg)
    add("5-candle volume against 60", v.rolling(5).mean() / v.rolling(60).mean())
    add("ATR dollars", atr)
    add("ATR against its 240 median", atr / atr.rolling(240).median())
    step = c.diff().abs()
    for n in (10, 20, 60):
        add(f"efficiency {n}", (c - c.shift(n)).abs() / step.rolling(n).sum())
        add(f"move over {n} in trade direction", c - c.shift(n), True, True)
    flag = pd.Series((cross != 0).astype(float))
    for n in (30, 60):
        add(f"crosses in previous {n}", flag.rolling(n).sum().shift(1))
    since = np.r_[999, np.diff(k)]
    add("candles since previous cross", np.minimum(since, 500))
    cv = c.to_numpy()
    add("price move since previous cross (trade direction)", np.r_[0.0, cv[k[1:]] - cv[k[:-1]]] * s / A)
    for n in (60, 240):
        hi, lo = h.rolling(n).max().to_numpy()[k], l.rolling(n).min().to_numpy()[k]
        pos = (cv[k] - lo) / np.maximum(hi - lo, 1e-9)
        add(f"place in {n}-candle range (0 = against-side end)", np.where(s > 0, pos, 1 - pos))
        add(f"room to the {n}-candle extreme ahead", np.where(s > 0, hi - cv[k], cv[k] - lo) / A)
    day = d.time.dt.normalize()
    dh, dl = h.groupby(day).cummax().to_numpy()[k], l.groupby(day).cummin().to_numpy()[k]
    add("room to the day's extreme ahead", np.where(s > 0, dh - cv[k], cv[k] - dl) / A)
    add("day's range so far", (dh - dl) / A)
    delta = c.diff()
    rsi = 100 - 100 / (1 + wilder(delta.clip(lower=0)) / wilder((-delta).clip(lower=0)).clip(lower=1e-12))
    add("RSI14 beyond 50 in trade direction", rsi - 50, True)
    closes = (d.time + pd.Timedelta(minutes=1)).to_numpy()[k]
    for rule, mins, tag in (("5min", 5, "M5"), ("15min", 15, "M15"), ("60min", 60, "H1")):
        g = d.set_index("time").resample(rule, label="left", closed="left").agg({"high": "max", "low": "min", "close": "last"}).dropna()
        gpc = g.close.shift(1)
        gatr = wilder(pd.concat([g.high - g.low, (g.high - gpc).abs(), (g.low - gpc).abs()], axis=1).max(axis=1))
        e21 = g.close.ewm(span=21, adjust=False).mean()
        done = (g.index + pd.Timedelta(minutes=mins)).to_numpy()
        j = np.searchsorted(done, closes, side="right") - 1
        for label, series in ((f"{tag} close above its EMA21", (g.close - e21) / gatr), (f"{tag} EMA21 slope", (e21 - e21.shift(3)) / gatr), (f"{tag} last candle direction", g.close.diff() / gatr)):
            add(label, series.to_numpy()[np.maximum(j, 0)] * s)
    hour = d.time.dt.hour + d.time.dt.minute / 60
    add("server hour", hour)
    add("spread dollars", d.spread)
    X = np.column_stack(cols).astype(np.float32)
    return k, cross[k], np.nan_to_num(X, nan=0.0, posinf=1e6, neginf=-1e6), names, A


def paths(d, k, side):
    """Favourable and adverse excursion arrays (price units, no spread) for HOLD candles after each cross, and the close of each candle."""
    o, h, l, c = (d[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    ok = k + HOLD + 1 < len(o)
    idx = k[:, None] + 1 + np.arange(HOLD)[None, :]
    idx = np.minimum(idx, len(o) - 1)
    entry = o[idx[:, 0]][:, None]
    s = side[:, None]
    best = np.where(s > 0, h[idx] - entry, entry - l[idx])
    worst = np.where(s > 0, entry - l[idx], h[idx] - entry)                              # adverse distance, positive
    close = (c[idx] - entry) * s
    gap = (o[idx] - entry) * s
    return ok, best, worst, close, gap


def outcome(best, worst, close, gap, atr, sl, tp):
    """No-spread result in price units and the exit offset, stop first, gap past the stop fills at the open."""
    stop, goal = (sl * atr)[:, None], (tp * atr)[:, None]
    s_hit, t_hit = worst >= stop, best >= goal
    first_s = np.where(s_hit.any(1), s_hit.argmax(1), HOLD)
    first_t = np.where(t_hit.any(1), t_hit.argmax(1), HOLD)
    rows = np.arange(len(atr))
    res = close[:, -1].copy()
    end = np.full(len(atr), HOLD - 1)
    win = first_t < first_s
    res[win] = (tp * atr)[win]
    end[win] = first_t[win]
    lose = (first_s <= first_t) & (first_s < HOLD)
    at = np.minimum(first_s, HOLD - 1)
    opened_past = gap[rows, at] < -(sl * atr)
    res[lose] = np.where(opened_past & (at > 0), gap[rows, at], -(sl * atr))[lose]
    end[lose] = first_s[lose]
    return res, end


# ------------------------------------------------------------------------------------------------ boosted shallow trees
class Boost:
    def __init__(self, trees=150, depth=3, rate=0.05, leaf=500, sample=0.7, bins=32, l2=20.0):
        self.p = dict(trees=trees, depth=depth, rate=rate, leaf=leaf, sample=sample, bins=bins, l2=l2)

    def prepare(self, X):
        qs = np.linspace(0, 1, self.p["bins"] + 1)[1:-1]
        self.edges = [np.unique(np.quantile(X[:, j], qs)) for j in range(X.shape[1])]

    def bin(self, X):
        return np.column_stack([np.searchsorted(self.edges[j], X[:, j], side="left") for j in range(X.shape[1])]).astype(np.uint8)

    def grow(self, B, g, rows, depth, gains):
        l2, leaf, nb = self.p["l2"], self.p["leaf"], self.p["bins"]
        total, n = g[rows].sum(), len(rows)
        value = total / (n + l2)
        if depth == 0 or n < 2 * leaf:
            return value
        sub = B[rows]
        flat = (sub + np.arange(B.shape[1], dtype=np.int32)[None, :] * nb).ravel()
        G = np.bincount(flat, weights=np.repeat(g[rows], B.shape[1]), minlength=nb * B.shape[1]).reshape(B.shape[1], nb).cumsum(1)
        N = np.bincount(flat, minlength=nb * B.shape[1]).reshape(B.shape[1], nb).cumsum(1)
        ok = (N >= leaf) & (n - N >= leaf)
        gain = np.where(ok, G ** 2 / (N + l2) + (total - G) ** 2 / (n - N + l2) - total ** 2 / (n + l2), -np.inf)
        j, b = np.unravel_index(int(np.argmax(gain)), gain.shape)
        if not gain[j, b] > 0:
            return value
        gains[j] += gain[j, b]
        left = sub[:, j] <= b
        return (int(j), int(b), self.grow(B, g, rows[left], depth - 1, gains), self.grow(B, g, rows[~left], depth - 1, gains))

    def apply(self, node, B, rows, out, rate):
        if not isinstance(node, tuple):
            out[rows] += rate * node
            return
        j, b, a, c = node
        left = B[rows, j] <= b
        self.apply(a, B, rows[left], out, rate)
        self.apply(c, B, rows[~left], out, rate)

    def fit(self, B, y):
        rng = np.random.default_rng(SEED)
        self.base = float(y.mean())
        pred = np.full(len(y), self.base)
        self.trees, self.gains = [], np.zeros(B.shape[1])
        for _ in range(self.p["trees"]):
            rows = np.sort(rng.choice(len(y), int(self.p["sample"] * len(y)), replace=False))
            tree = self.grow(B, y - pred, rows, self.p["depth"], self.gains)
            self.trees.append(tree)
            self.apply(tree, B, np.arange(len(y)), pred, self.p["rate"])
        return self

    def predict(self, B):
        out = np.full(len(B), self.base)
        for tree in self.trees:
            self.apply(tree, B, np.arange(len(B)), out, self.p["rate"])
        return out


def one_at_a_time(entry_idx, end_offset, chosen):
    keep, free = [], -1
    for n in chosen:
        if entry_idx[n] > free:
            keep.append(n)
            free = entry_idx[n] + end_offset[n]
    return np.array(keep, int)


def real_costs(d, k, side, atr, sl, tp, chosen):
    """Proper Bid/Ask execution with recorded spread and slippage, one trade at a time."""
    o, h, l, c, sp = (d[x].to_numpy(float) for x in ("open", "high", "low", "close", "spread"))
    t = d.time.to_numpy()
    rows, free = [], -1
    for n in chosen:
        a = k[n] + 1
        if a <= free or a + HOLD >= len(o):
            continue
        s = side[n]
        fill = o[a] + sp[a] + SLIP if s > 0 else o[a] - SLIP
        stop, goal = fill - s * sl * atr[n], fill + s * tp * atr[n]
        add = 0.0 if s > 0 else sp[a:a + HOLD]
        op, hi, lo = o[a:a + HOLD] + add, h[a:a + HOLD] + add, l[a:a + HOLD] + add
        sh = (lo <= stop) if s > 0 else (hi >= stop)
        th = (hi >= goal) if s > 0 else (lo <= goal)
        hit = sh | th
        if hit.any():
            q = int(hit.argmax())
            if sh[q]:
                raw = op[q] if q > 0 and s * (op[q] - stop) < 0 else stop
                net, rule = s * (raw - s * SLIP - fill), "stop"
            else:
                net, rule = s * (goal - fill), "target"
        else:
            q = HOLD - 1
            raw = c[a + q] + (0.0 if s > 0 else sp[a + q])
            net, rule = s * (raw - s * SLIP - fill), "time"
        rows.append((n, t[a], t[a + q], s, net, rule))
        free = a + q
    return pd.DataFrame(rows, columns=["event", "entry_time", "exit_time", "side", "net", "rule"])


def pf(u):
    lost = -u[u < 0].sum()
    return float(u[u > 0].sum() / lost) if lost > 0 else float("inf")


def month_range(times, u):
    g = pd.Series(u).groupby(pd.DatetimeIndex(times).to_period("M")).agg(["sum", "size"]).to_numpy()
    pick = np.random.default_rng(SEED).integers(0, len(g), (20000, len(g)))
    v = g[:, 0][pick].sum(1) / g[:, 1][pick].sum(1)
    return float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))


def stats(u, times):
    if not len(u):
        return dict(trades=0)
    eq = np.r_[0.0, u.cumsum()]
    lo, hi = month_range(times, u)
    y = pd.Series(u).groupby(pd.DatetimeIndex(times).year).sum()
    return dict(trades=len(u), win=round(100 * float((u > 0).mean()), 1), avg=round(float(u.mean()), 3), low=round(lo, 3), high=round(hi, 3), net=round(float(u.sum())), pf=round(pf(u), 2),
                fall=round(float((np.maximum.accumulate(eq) - eq).max())), years={int(a): round(float(b)) for a, b in y.items()})


def small_tree(B, y, names, edges):
    """One readable 3-level tree."""
    m = Boost(trees=1, depth=3, rate=1.0, leaf=2000, sample=1.0, l2=0.0)
    m.edges = edges
    gains = np.zeros(B.shape[1])
    root = m.grow(B, y - y.mean(), np.arange(len(y)), 3, gains)
    leaves = []

    def walk(node, path, mask):
        if not isinstance(node, tuple):
            leaves.append((path, mask))
            return
        j, b, a, c = node
        cut = edges[j][min(b, len(edges[j]) - 1)]
        walk(a, path + [f"{names[j]} <= {cut:.2f}"], mask + [(j, b, True)])
        walk(c, path + [f"{names[j]} > {cut:.2f}"], mask + [(j, b, False)])

    walk(root, [], [])
    return leaves


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    d = load()
    k, side, X, names, atr = facts(d)
    half = d.iloc[:len(d) // 2].reset_index(drop=True)                                  # no look-ahead in the facts
    k2, side2, X2, _, atr2 = facts(half)
    m = len(k2) - 5
    assert (k2[:m] == k[:m]).all() and np.allclose(X2[:m], X[:m], atol=1e-3) and np.allclose(atr2[:m], atr[:m])
    ok, best, worst, close, gap = paths(d, k, side)
    when = pd.DatetimeIndex(d.time.to_numpy()[k + 1 if k[-1] + 1 < len(d) else np.minimum(k + 1, len(d) - 1)])
    learn = np.asarray((when >= START) & (when < CHOOSE)) & ok
    choose = np.asarray((when >= CHOOSE) & (when < CHECK)) & ok
    check = np.asarray(when >= CHECK) & ok
    print(f"facts: {X.shape[1]} | crosses learn {learn.sum():,} choose {choose.sum():,} check {check.sum():,}", flush=True)
    L = ["# Pattern learning on M1 EMA 9/21 crosses (2015-2022)", "", "Method fixed first: `research/ma_learn_m1/PLAN.md`. No 2023-2026 data was loaded. Dollars at 0.01 lot.", "",
         f"{X.shape[1]} facts per cross. Crosses: learn (2015-2018) {learn.sum():,}, choose (2019) {choose.sum():,}, check (2020-2022) {check.sum():,}.", ""]
    # ---- how far crosses move (learn years)
    mfe, mae = best.max(1) / atr, worst.max(1) / atr
    L += ["## How far price moved within 60 candles of a cross (learn years, in ATR)", "", "| | 25% of crosses | middle | 75% |", "|---|---|---|---|"]
    for label, x in (("best move in the cross direction", mfe), ("worst move against", mae)):
        L.append(f"| {label} | " + " | ".join(f"{v:.2f}" for v in np.quantile(x[learn], [0.25, 0.5, 0.75])) + " |")
    upto = np.where(best >= 2 * atr[:, None], 1, 0)
    reach = upto.any(1) & learn
    first = upto.argmax(1)
    against = np.array([worst[n, :first[n] + 1].max() / atr[n] for n in np.flatnonzero(reach)])
    L += ["", f"Of the {int(reach.sum()):,} crosses that moved 2 ATR the right way, before getting there they went against by: middle {np.median(against):.2f} ATR, 75% within {np.quantile(against, .75):.2f}, 90% within {np.quantile(against, .9):.2f}.",
          f"Crosses that reached 2 ATR at all: {100 * reach.sum() / learn.sum():.1f}%.", ""]
    # ---- every pair on all crosses
    res = {}
    L += ["## Every stop / target pair on ALL crosses, no spread (each cross on its own)", "", "| stop x ATR | target x ATR | learn win % | learn avg $ | check win % | check avg $ |", "|---|---|---|---|---|---|"]
    for sl, tp in PAIRS:
        r, end = outcome(best, worst, close, gap, atr, sl, tp)
        res[(sl, tp)] = (r, end)
        L.append(f"| {sl:g} | {tp:g} | {100 * (r[learn] > 0).mean():.1f} | {r[learn].mean():+.3f} | {100 * (r[check] > 0).mean():.1f} | {r[check].mean():+.3f} |")
    L.append("")
    # ---- models, choice on 2019
    booster = Boost()
    booster.prepare(X[learn])
    B = booster.bin(X)
    candidates, models = [], {}
    for n, pair in enumerate(PAIRS):
        r, end = res[pair]
        model = Boost()
        model.edges = booster.edges
        model.fit(B[learn], (r / atr)[learn])
        pred = model.predict(B)
        models[pair] = (model, pred)
        for frac in FRACTIONS:
            cut = float(np.quantile(pred[learn], 1 - frac))
            take = one_at_a_time(k + 1, end, np.flatnonzero(choose & (pred >= cut)))
            ln = one_at_a_time(k + 1, end, np.flatnonzero(learn & (pred >= cut)))
            candidates.append(dict(sl=pair[0], tp=pair[1], frac=frac, cut=cut, trades_2019=len(take), avg_2019=float(r[take].mean()) if len(take) else float("nan"),
                                   win_2019=float(100 * (r[take] > 0).mean()) if len(take) else float("nan"), trades_learn=len(ln), avg_learn=float(r[ln].mean()) if len(ln) else float("nan")))
        print(f"model {n + 1}/{len(PAIRS)} stop {pair[0]} target {pair[1]} done", flush=True)
    cand = pd.DataFrame(candidates)
    cand.to_csv(OUT / "candidates.csv", index=False)
    eligible = cand[cand.trades_2019 >= 300]
    win = eligible.loc[eligible.avg_2019.idxmax()]
    pair, cut = (float(win.sl), float(win.tp)), float(win.cut)
    r, end = res[pair]
    model, pred = models[pair]
    L += ["## Choice made on 2019 (no spread)", "", f"- Chosen: stop **{pair[0]:g} x ATR**, target **{pair[1]:g} x ATR**, top **{100 * win.frac:g}%** of predictions (cut-off {cut:.4f}), time limit 60 candles.",
          f"- Learn years: {int(win.trades_learn):,} trades, average ${win.avg_learn:+.3f}. 2019: {int(win.trades_2019):,} trades, average ${win.avg_2019:+.3f}, win {win.win_2019:.1f}%.",
          f"- Candidates with a positive 2019 average: {int((eligible.avg_2019 > 0).sum())} of {len(eligible)} eligible.", "",
          "Ten best on 2019:", "", eligible.sort_values("avg_2019", ascending=False).head(10)[["sl", "tp", "frac", "trades_learn", "avg_learn", "trades_2019", "avg_2019", "win_2019"]].round(3).to_markdown(index=False), ""]
    # ---- final check, once
    chosen = np.flatnonzero(check & (pred >= cut))
    take = one_at_a_time(k + 1, end, chosen)
    times = when[take]
    gross = stats(r[take], times)
    paid = real_costs(d, k, side, atr, pair[0], pair[1], chosen)
    net = stats(paid.net.to_numpy(), paid.entry_time)
    everything = one_at_a_time(k + 1, end, np.flatnonzero(check))
    all_gross = stats(r[everything], when[everything])
    all_paid = real_costs(d, k, side, atr, pair[0], pair[1], np.flatnonzero(check))
    all_net = stats(all_paid.net.to_numpy(), all_paid.entry_time)
    rng = np.random.default_rng(SEED)
    pool = np.flatnonzero(check)
    randoms = np.array([r[rng.choice(pool, len(take), replace=False)].mean() for _ in range(5000)])
    pattern = gross["trades"] >= 300 and gross["avg"] > 0 and gross["low"] > 0
    tradeable = pattern and net["avg"] > 0 and net["pf"] >= 1.2 and sum(v > 0 for v in net["years"].values()) >= 2
    L += ["## FINAL CHECK 2020-2022 (run once)", "", f"### Pattern exists without spread: **{'YES' if pattern else 'NOT SHOWN'}**. Tradeable with real costs: **{'YES' if tradeable else 'NO'}**.", "",
          "| | chosen patterns, NO spread | chosen patterns, REAL costs | all crosses, no spread | all crosses, real costs |", "|---|---|---|---|---|"]
    for key, label in (("trades", "trades"), ("win", "win %"), ("avg", "average per trade $"), ("low", "95% low"), ("high", "95% high"), ("net", "total $"), ("pf", "profit factor"), ("fall", "largest fall $"), ("years", "by year $")):
        L.append(f"| {label} | " + " | ".join(str(z.get(key)) for z in (gross, net, all_gross, all_net)) + " |")
    L += ["", f"Random picks of the same number of check crosses (no spread, each on its own, 5,000 draws): middle ${np.median(randoms):+.3f}, 95th percentile ${np.percentile(randoms, 95):+.3f}; the chosen patterns average ${gross['avg']:+.3f}.",
          f"Average cost per chosen trade: about ${gross['avg'] - net['avg']:.3f}.", ""]
    order = np.argsort(model.gains)[::-1][:12]
    L += ["## What the chosen model used most", "", "| fact | share of its splitting | middle value: taken | middle value: all |", "|---|---|---|---|"]
    for j in order:
        L.append(f"| {names[j]} | {100 * model.gains[j] / model.gains.sum():.1f}% | {np.median(X[take, j]):+.2f} | {np.median(X[check, j]):+.2f} |")
    L += ["", "## One readable 3-level tree (same stop and target; learned on 2015-2018; values in ATR units, no spread)", "", "| pattern | learn crosses | learn avg ATR | check crosses | check avg ATR | check avg $ |", "|---|---|---|---|---|---|"]
    y = r / atr
    leaves = small_tree(B[learn], y[learn], names, booster.edges)
    for path, mask in leaves:
        def pick(rows):
            keep = rows.copy()
            for j, b, left in mask:
                keep &= (B[:, j] <= b) if left else (B[:, j] > b)
            return keep
        a, z = pick(learn), pick(check)
        L.append(f"| {' AND '.join(path)} | {a.sum():,} | {y[a].mean():+.3f} | {z.sum():,} | {y[z].mean():+.3f} | {r[z].mean():+.3f} |")
    L += ["", "## Limits", "", "- 'No spread' results cannot be earned: every real trade pays spread and usually slippage.", "- 2015-2022 was used by earlier studies. 80 candidates were compared on 2019. M1 candles hide the order of prices inside a minute (stop first).",
          "- The model is many small trees; it cannot be written as a few chart rules. The 3-level tree is only a readable summary and is not the chosen model.", ""]
    (OUT / "REPORT.md").write_text("\n".join(L), encoding="utf-8")
    paid.to_csv(OUT / "check_trades_real_costs.csv", index=False)
    pd.DataFrame(dict(entry_time=times, side=side[take], gross=r[take])).to_csv(OUT / "check_trades_no_spread.csv", index=False)
    (OUT / "model.json").write_text(json.dumps(dict(stop_atr=pair[0], target_atr=pair[1], cut=cut, hold=HOLD, facts=names, base=model.base, rate=model.p["rate"], edges=[e.tolist() for e in model.edges], trees=model.trees)), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
