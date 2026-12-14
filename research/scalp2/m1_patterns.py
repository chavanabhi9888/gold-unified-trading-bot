"""SCALP2-M1: 1-minute patterns, $2 net target inside the entry candle and the next one (PLAN_m1.md). Research only."""
import numpy as np
import pandas as pd

import backtest as s

GOAL, SPREADS, STOPS = 2.0, (0.50, 1.00), (2.0, 3.0, None)
SIZES = (0.0, 2.0, 3.0)
FRACTIONS = (0.0005, 0.002, 0.01)


def outcomes(m, spread, stop):
    """For every candle i as the SIGNAL candle: net dollars and 'target reached' for a BUY and a SELL entered at candle i+1. NaN where the two candles do not directly follow."""
    t, o, h, l, c = m.time.to_numpy(), m.open.to_numpy(float), m.high.to_numpy(float), m.low.to_numpy(float), m.close.to_numpy(float)
    n = len(m)
    ok = np.zeros(n, bool)
    ok[:-2] = (t[2:] - t[:-2]) == np.timedelta64(2, "m")
    next_ = lambda x, k: np.concatenate([x[k:], np.full(k, np.nan)])
    o1, h1, l1, o2, h2, l2, c2 = next_(o, 1), next_(h, 1), next_(l, 1), next_(o, 2), next_(h, 2), next_(l, 2), next_(c, 2)
    out = {}
    for side in (1, -1):
        fill = o1 + spread if side > 0 else o1                                           # bid chart: BUY pays the spread at entry, SELL at exit
        add = 0.0 if side > 0 else spread
        usd, done, won = np.full(n, np.nan), np.zeros(n, bool), np.zeros(n, bool)
        for k, (op, hi, lo) in enumerate(((o1, h1, l1), (o2, h2, l2))):
            best = (hi - fill) if side > 0 else (fill - (lo + add))
            worst = (lo - fill) if side > 0 else (fill - (hi + add))
            gap = (op + add - fill) * side
            if stop is not None:
                hit = ~done & (worst <= -stop)
                usd[hit] = np.where((k > 0) & (gap < -stop), gap, -stop)[hit]
                done |= hit
            hit = ~done & (best >= GOAL)
            usd[hit], won[hit], done = GOAL, True, done | hit
        last = side * (c2 + add - fill)
        usd[~done] = last[~done]
        usd[~ok] = np.nan
        out[side] = (usd, won & ok)
    return out


def features(m):
    o, h, l, c, v = m.open, m.high, m.low, m.close, m.volume.astype(float)
    pc = c.shift(1)
    tr = pd.concat([h - l, (h - pc).abs(), (l - pc).abs()], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1 / 14, adjust=False).mean().shift(1)
    vavg = v.rolling(20).mean().shift(1)
    return o, h, l, c, v, atr, vavg


def patterns(m):
    """{name: (up flags, down flags)}, each using only the signal candle and earlier ones."""
    o, h, l, c, v, atr, vavg = features(m)
    body, rng = c - o, h - l
    lower, upper = np.minimum(o, c) - l, h - np.maximum(o, c)
    top, bottom = h.rolling(20).max().shift(1), l.rolling(20).min().shift(1)
    above, below = c > top, c < bottom
    inside = (h.shift(1) <= h.shift(2)) & (l.shift(1) >= l.shift(2))
    p = {
        "big body": (body >= 2 * atr, -body >= 2 * atr),
        "volume spike": ((v >= 3 * vavg) & (body >= atr), (v >= 3 * vavg) & (-body >= atr)),
        "three in a row": ((body > 0) & (body.shift(1) > 0) & (body.shift(2) > 0) & (c > c.shift(1)) & (c.shift(1) > c.shift(2)) & (c - o.shift(2) >= 2 * atr),
                           (body < 0) & (body.shift(1) < 0) & (body.shift(2) < 0) & (c < c.shift(1)) & (c.shift(1) < c.shift(2)) & (o.shift(2) - c >= 2 * atr)),
        "engulfing": ((body >= atr) & (body.shift(1) < 0) & (c >= o.shift(1)) & (o <= c.shift(1)), (-body >= atr) & (body.shift(1) > 0) & (c <= o.shift(1)) & (o >= c.shift(1))),
        "long wick": ((lower >= 2.5 * body.abs()) & (lower >= 0.6 * rng) & (rng >= 1.5 * atr), (upper >= 2.5 * body.abs()) & (upper >= 0.6 * rng) & (rng >= 1.5 * atr)),
        "breakout": (above & ~above.shift(1, fill_value=False) & (v >= 1.5 * vavg), below & ~below.shift(1, fill_value=False) & (v >= 1.5 * vavg)),
        "inside-bar break": (inside & (c > h.shift(2)), inside & (c < l.shift(2))),
    }
    return {k: (np.asarray(a, bool), np.asarray(b, bool)) for k, (a, b) in p.items()}, rng.to_numpy(float)


def design(m):
    """Facts known at each candle's close, for the computer search."""
    o, h, l, c, v, atr, vavg = features(m)
    cols = []
    for k in range(5):
        for x in (c - o, np.minimum(o, c) - l, h - np.maximum(o, c), h - l):
            cols += [(x.shift(k) / atr).clip(-8, 8), x.shift(k).clip(-8, 8)]
        cols.append(np.log1p(v.shift(k) / vavg))
    for span in (20, 100):
        cols.append(((c - c.rolling(span).mean()) / atr).clip(-15, 15))
    lo60, hi60 = l.rolling(60).min(), h.rolling(60).max()
    cols.append((c - lo60) / (hi60 - lo60))
    cols += [atr.clip(0, 10), np.log(atr)]
    hour = m.time.dt.hour
    cols += [(hour == k).astype(float) for k in range(1, 24)]
    return np.column_stack([np.asarray(x, np.float32) for x in cols])


def logistic(X, y, ridge=10.0, rounds=25):
    """Ridge logistic regression by Newton steps."""
    Z = np.column_stack([np.ones(len(X), np.float32), X]).astype(np.float64)
    w = np.zeros(Z.shape[1])
    w[0] = np.log(y.mean() / (1 - y.mean()))
    penalty = np.eye(Z.shape[1]) * ridge
    penalty[0, 0] = 0
    for _ in range(rounds):
        p = 1 / (1 + np.exp(-np.clip(Z @ w, -30, 30)))
        grad = Z.T @ (y - p) - penalty @ w
        H = (Z * (p * (1 - p))[:, None]).T @ Z + penalty
        step = np.linalg.solve(H, grad)
        step *= min(1.0, 2.0 / max(np.abs(step).max(), 1e-12))
        w += step
        if np.abs(step).max() < 1e-6:
            break
    return w


def one_at_a_time(idx):
    keep, free = [], -1
    for i in idx:
        if i + 1 > free:                      # the previous trade holds candles j+1 and j+2
            keep.append(i)
            free = i + 2
    return np.array(keep, int)


def collect(m, out, buy, sell):
    """Trades of a candidate: BUY on `buy` candles, SELL on `sell` candles."""
    side = np.where(buy & ~sell, 1, np.where(sell & ~buy, -1, 0))
    valid = (side != 0) & ~np.isnan(out[1][0])
    idx = one_at_a_time(np.flatnonzero(valid))
    if not len(idx):
        return pd.DataFrame(columns=["entry", "side", "usd", "won"])
    sd = side[idx]
    return pd.DataFrame(dict(entry=m.time.to_numpy()[idx + 1], side=sd, usd=np.where(sd > 0, out[1][0][idx], out[-1][0][idx]), won=np.where(sd > 0, out[1][1][idx], out[-1][1][idx])))


def stats(d):
    if not len(d):
        return dict(trades=0, reached=0.0, avg=0.0, net=0.0)
    return dict(trades=len(d), reached=100 * d.won.mean(), avg=d.usd.mean(), net=d.usd.sum())


def main():
    m = s.load()
    n = len(m)
    start = (m.time >= s.DEV).to_numpy()
    dev = start & (m.time < s.HOLD_START).to_numpy()
    hold = (m.time >= s.HOLD_START).to_numpy()
    table = {(sp, st): outcomes(m, sp, st) for sp in SPREADS for st in STOPS}
    pat, rng = patterns(m)
    for cut in (n // 2,):                                                              # no look-ahead in the patterns
        part, _ = patterns(m.iloc[:cut].copy())
        assert all((part[k][0] == pat[k][0][:cut]).all() and (part[k][1] == pat[k][1][:cut]).all() for k in pat)

    L = ["# SCALP2-M1: 1-minute patterns, $2 within the entry candle and the next", "", "Plan and pass rule (written first): `research/scalp2/PLAN_m1.md`.", "",
         f"GOLD M1, {s.DEV:%d %b %Y} to {m.time.iloc[-1]:%d %b %Y}. {int(start.sum()):,} candles.", "", "## How often gold moves far enough from an entry candle's open, within two candles", "",
         "| Year | candle range, middle | up $2.50 | down $2.50 | up $3.00 | down $3.00 |", "|---|---|---|---|---|---|"]
    t, o = m.time.to_numpy(), m.open.to_numpy(float)
    hi2 = np.maximum(m.high.to_numpy(float), np.append(m.high.to_numpy(float)[1:], np.nan))
    lo2 = np.minimum(m.low.to_numpy(float), np.append(m.low.to_numpy(float)[1:], np.nan))
    follows = np.append(np.diff(t) == np.timedelta64(1, "m"), False)
    for y in sorted(m.time[start].dt.year.unique()):
        k = start & (m.time.dt.year == y).to_numpy() & follows
        L.append(f"| {y} | ${np.median((m.high - m.low).to_numpy()[k]):.2f} | " + " | ".join(f"{100 * x[k].mean():.1f}%" for x in (hi2 - o >= 2.5, o - lo2 >= 2.5, hi2 - o >= 3.0, o - lo2 >= 3.0)) + " |")
    L.append("")

    candidates = {}                                                                    # name -> {(spread, stop): trades}
    for name, (up, down) in pat.items():
        for mode in ("follow", "fade"):
            for size in SIZES:
                big = rng >= size
                buy, sell = (up, down) if mode == "follow" else (down, up)
                for stop in STOPS:
                    label = f"{name}, {mode}, size {'any' if not size else f'${size:.0f}+'}, stop {'none' if stop is None else f'${stop:.0f}'}"
                    candidates[label] = (buy & big & start, sell & big & start, stop)

    X = design(m)
    fin = np.isfinite(X).all(1)
    target = table[(0.50, 3.0)]
    prob, aucs = {}, {}
    for side in (1, -1):
        y = target[side][1].astype(np.float64)
        rows = dev & fin & ~np.isnan(target[side][0])
        pick = np.flatnonzero(rows)
        mean, std = X[pick].mean(0), X[pick].std(0) + 1e-9
        Z = np.nan_to_num((X - mean) / std).astype(np.float32)
        w = logistic(Z[pick], y[pick])
        score = w[0] + Z @ w[1:].astype(np.float32)
        prob[side] = np.where(fin, 1 / (1 + np.exp(-np.clip(score, -30, 30))), 0.0)
        for label, mask in (("discovery", rows), ("holdout", hold & fin & ~np.isnan(target[side][0]))):
            ranks = pd.Series(prob[side][mask]).rank().to_numpy()
            pos = y[mask] > 0
            aucs[(side, label)] = (ranks[pos].sum() - pos.sum() * (pos.sum() + 1) / 2) / (pos.sum() * (~pos).sum())
    for frac in FRACTIONS:
        cut = {side: np.quantile(prob[side][dev & fin], 1 - frac) for side in (1, -1)}
        buy, sell = prob[1] >= cut[1], prob[-1] >= cut[-1]
        both = buy & sell
        buy2, sell2 = (buy & ~both) | (both & (prob[1] >= prob[-1])), (sell & ~both) | (both & (prob[-1] > prob[1]))
        for stop in STOPS:
            candidates[f"computer search, top {100 * frac:g}%, stop {'none' if stop is None else f'${stop:.0f}'}"] = (buy2 & start, sell2 & start, stop)

    results = []
    for label, (buy, sell, stop) in candidates.items():
        d = {sp: collect(m, table[(sp, stop)], buy, sell) for sp in SPREADS}
        a, b, b1 = stats(d[0.50][d[0.50].entry < s.HOLD_START]), stats(d[0.50][d[0.50].entry >= s.HOLD_START]), stats(d[1.00][d[1.00].entry >= s.HOLD_START])
        results.append(dict(label=label, dev=a, hold=b, hold1=b1, trades=d[0.50], kept=a["trades"] >= 200 and a["avg"] > 0))
    kept = [r for r in results if r["kept"]]
    confirmed = []
    for r in kept:
        hd = r["trades"][r["trades"].entry >= s.HOLD_START]
        if r["hold"]["trades"] >= 100 and r["hold"]["avg"] > 0 and r["hold1"]["avg"] > 0 and s.month_range(hd)[0] > 0:
            confirmed.append(r)
    line = lambda r: (f"| {r['label']} | {r['dev']['trades']} | {r['dev']['reached']:.1f}% | {r['dev']['avg']:+.3f} | {r['hold']['trades']} | {r['hold']['reached']:.1f}% | {r['hold']['avg']:+.3f} "
                      f"| {r['hold']['net']:+.0f} | {r['hold1']['avg']:+.3f} |")
    head = ["| version | disc. trades | disc. $2 reached | disc. avg $ | hold. trades | hold. $2 reached | hold. avg $ | hold. net $ | hold. avg $ at spread $1 |", "|---" * 9 + "|"]
    enough = [r for r in results if r["dev"]["trades"] >= 200]
    L += ["## Result", "", f"- Versions tried: {len(results)}; with at least 200 discovery trades: {len(enough)}.",
          f"- Kept on discovery (average above $0 at spread $0.50): **{len(kept)}**.", f"- Confirmed on the holdout: **{len(confirmed)}**.", ""]
    L += ["## Kept versions", ""] + (head + [line(r) for r in kept] if kept else ["None."]) + [""]
    L += ["## The 12 best on discovery (at spread $0.50)", ""] + head + [line(r) for r in sorted(enough, key=lambda r: -r["dev"]["avg"])[:12]] + [""]
    L += ["## Computer search", "", f"Ability to rank candles (0.50 = coin toss, 1.00 = perfect): BUY {aucs[(1, 'discovery')]:.3f} discovery / {aucs[(1, 'holdout')]:.3f} holdout; "
          f"SELL {aucs[(-1, 'discovery')]:.3f} / {aucs[(-1, 'holdout')]:.3f}. (It can score high just by knowing WHEN gold moves a lot, without knowing which way.)", ""] + head + [line(r) for r in results if r["label"].startswith("computer")] + [""]
    s.OUT.mkdir(parents=True, exist_ok=True)
    (s.OUT / "REPORT_m1.md").write_text("\n".join(L), encoding="utf-8")
    pd.DataFrame([dict(version=r["label"], **{f"dev_{k}": v for k, v in r["dev"].items()}, **{f"hold_{k}": v for k, v in r["hold"].items()}, hold_avg_spread1=r["hold1"]["avg"], kept=r["kept"])
                  for r in results]).to_csv(s.OUT / "m1_versions.csv", index=False)
    print("\n".join(L))


if __name__ == "__main__":
    main()
