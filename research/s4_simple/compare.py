"""S4 (gold) and S4 BTC: which rule blocks signals, and what simpler rules would have done. Rules fixed before the run. Research only: no order, nothing in a bot changes.

Current rules: H4 close beyond the previous 80 candles' high / low, 50 EMA sloping the same way (over 6 candles), first close beyond only. Stop 2.5 ATR, stop trails 1.2R behind the best price from
the start, 40-day limit. Each signal is counted alone. Entry at the next candle's open. Stop checked first inside a candle; the trail moves after a candle closes.
Costs: gold 0.26 spread + 0.10 slippage each side; BTC 0.04% of price in total. 0.01 lot (gold: 1 price unit = 1 USD; BTC: 0.01 coin)."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "research" / "ma_learn_m1")]
from btc_demo import STORE as BTC_STORE  # noqa: E402

OUT = ROOT / "reports" / "s4_simple" / "REPORT.md"
RULES = [("A: now (80 candles, slope, first only)", 80, True, True), ("B: without EMA slope", 80, False, True), ("C: without first-close-only", 80, True, False),
         ("D: 40 candles, no slope", 40, False, True), ("E: 20 candles, no slope", 20, False, True)]


def signals(h: pd.DataFrame, n: int, slope_rule: bool, first_rule: bool) -> list:
    hh, ll = h.high.shift(1).rolling(n).max(), h.low.shift(1).rolling(n).min()
    e = h.close.ewm(span=50, adjust=False).mean()
    slope = e - e.shift(6)
    up, dn = h.close > hh, h.close < ll
    if first_rule:
        up &= ~(h.close.shift(1) > hh.shift(1))
        dn &= ~(h.close.shift(1) < ll.shift(1))
    if slope_rule:
        up &= slope > 0
        dn &= slope < 0
    return sorted([(int(i), 1) for i in np.flatnonzero(up.to_numpy())] + [(int(i), -1) for i in np.flatnonzero(dn.to_numpy())])


def atr14(h):
    pc = h.close.shift(1)
    return pd.concat([h.high - h.low, (h.high - pc).abs(), (h.low - pc).abs()], axis=1).max(axis=1).ewm(alpha=1 / 14, adjust=False).mean().to_numpy()


def trade(a, atr, i, d, cost, trail: str):
    o, h, l, c = a
    j = i + 1
    if j >= len(o):
        return None
    risk = 2.5 * atr[i]
    fill = o[j]
    stop, best = fill - d * risk, fill
    for k in range(j, min(j + 240, len(o))):
        if (d > 0 and l[k] <= stop) or (d < 0 and h[k] >= stop):
            px = o[k] if (o[k] - stop) * d < 0 else stop
            return ((px - fill) * d - cost(fill)) / risk, (px - fill) * d - cost(fill), True
        best = max(best, h[k]) if d > 0 else min(best, l[k])
        if trail == "now":                       # 1.2R behind the best price from the start
            new = best - d * 1.2 * risk
        else:                                    # new: only after +1R, then 1R behind
            new = best - d * 1.0 * risk if (best - fill) * d >= risk else stop
        stop = max(stop, new) if d > 0 else min(stop, new)
    last = min(j + 240, len(o)) - 1
    done = last == j + 239
    px = c[last]
    return ((px - fill) * d - cost(fill)) / risk, (px - fill) * d - cost(fill), done


def run(h, n, slope, first, cost, trail, since=None, until=None, unit=1.0):
    a = tuple(h[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    atr = atr14(h)
    rows = []
    for i, d in signals(h, n, slope, first):
        t = h.time.iat[i]
        if i < 100 or (since is not None and t < since) or (until is not None and t >= until):
            continue
        r = trade(a, atr, i, d, cost, trail)
        if r:
            rows.append(dict(time=t, r=r[0], usd=r[1] * unit, done=r[2], side=d))
    return pd.DataFrame(rows)


def gold_history():
    import learn
    m1 = learn.load()
    d = m1.set_index("time").resample("4h").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna().reset_index()
    return d[d.time >= "2014-07-01"].reset_index(drop=True)


def stores():
    g = pd.read_parquet(ROOT / "data" / "s4store" / "GOLD_H4.parquet")
    b = pd.read_parquet(BTC_STORE)
    out = []
    for d in (g, b):
        d = d.copy()
        d["time"] = pd.to_datetime(d["time"], utc=True).dt.tz_localize(None)
        out.append(d[["time", "open", "high", "low", "close"]].sort_values("time").reset_index(drop=True))
    return out


def main():
    gold_now, btc = stores()
    markets = (("GOLD", gold_now, gold_history(), lambda p: 0.46, 1.0), ("BTC", btc, btc, lambda p: 0.0004 * p, 0.01))
    L = ["# S4 and S4 BTC: simpler rules", "", __doc__, ""]
    for name, recent, hist, cost, unit in markets:
        since10 = recent.time.iat[-1] - pd.Timedelta(days=14 if name == "GOLD" else 10)
        h0, h1 = (pd.Timestamp("2015-01-01"), pd.Timestamp("2023-01-01")) if name == "GOLD" else (hist.time.iat[0], pd.Timestamp("2023-01-01"))
        L += [f"## {name}", f"Last 10 trading days: from {since10:%d %b}. History: {max(h0, hist.time.iat[0]):%b %Y} to Dec 2022.", "",
              "| rules | signals, last 10 days | history trades | win % | total $ | average R | profit factor | years positive |", "|---|---|---|---|---|---|---|---|"]
        for trail, title in (("now", "current trailing"), ("new", "new trailing: after +1R, 1R behind")):
            for label, n, slope, first in RULES:
                t = run(hist, n, slope, first, cost, trail, h0, h1, unit)
                years = t.groupby(t.time.dt.year).usd.sum()
                loss = -t.usd[t.usd < 0].sum()
                recent_n = len([1 for i, _ in signals(recent, n, slope, first) if recent.time.iat[i] >= since10])
                L.append(f"| {label} - {title} | {recent_n} | {len(t)} | {100 * (t.usd > 0).mean():.1f} | {t.usd.sum():+.0f} | {t.r.mean():+.3f} | {t.usd[t.usd > 0].sum() / loss:.2f} | {(years > 0).sum()} of {len(years)} |")
        L.append("")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L[3:]))


if __name__ == "__main__":
    main()
