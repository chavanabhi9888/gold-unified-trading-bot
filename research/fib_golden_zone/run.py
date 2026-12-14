"""Fibonacci golden-zone scalping test (PLAN.md). Research only. Writes reports/fib_golden_zone/REPORT.md."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "research" / "ma_learn_m1")]
OUT = ROOT / "reports" / "fib_golden_zone" / "REPORT.md"
SPREAD, SLIP, N, WAIT, RR, BUF = 0.26, 0.10, 3, 48, 2.0, 0.1


def prep(d):
    d = d.sort_values("time").reset_index(drop=True)
    pc = d.close.shift(1)
    d["atr"] = pd.concat([d.high - d.low, (d.high - pc).abs(), (d.low - pc).abs()], axis=1).max(axis=1).ewm(alpha=1 / 14, adjust=False).mean()
    d["e50"], d["e200"] = d.close.ewm(span=50, adjust=False).mean(), d.close.ewm(span=200, adjust=False).mean()
    return d


def setups(O, H, L, C, trend_ok, atr):
    """Buy-side logic (sells are run on mirrored prices). Returns [(signal index, stop)]."""
    out, sh, sl, sh_broken, act = [], None, None, True, None
    n = len(C)
    for i in range(1, n):
        p = i - N
        if p >= N:
            if H[p] >= H[p - N:p].max() and H[p] > H[p + 1:p + N + 1].max():
                sh, sh_broken = (H[p], p), False
            if L[p] <= L[p - N:p].min() and L[p] < L[p + 1:p + N + 1].min():
                sl = (L[p], p)
        if act is not None:
            A, B = act["A"], act["B"]
            top, bot = B - 0.618 * (B - A), B - 0.79 * (B - A)
            if L[i] > top and H[i] > B:
                act["B"] = H[i]                                               # still making new highs: the swing high moves up
            elif C[i] < bot or i - act["start"] > WAIT:
                act = None
            elif L[i] <= top and C[i] > O[i] and C[i - 1] < O[i - 1] and C[i] >= O[i - 1] and O[i] <= C[i - 1] and C[i] >= bot:
                out.append((i, bot - BUF * atr[i]))
                act = None
        if sh is not None and not sh_broken and C[i] > sh[0] and C[i - 1] <= sh[0]:
            sh_broken = True
            if sl is not None and sl[1] < i and trend_ok[i] and sl[0] < sh[0]:
                act = dict(A=sl[0], B=H[sh[1]:i + 1].max(), start=i)       # a new break replaces an older setup
    return out


def trade(d, i, side, stop):
    t, o, h, l, c = d.time.to_numpy(), d.open.to_numpy(), d.high.to_numpy(), d.low.to_numpy(), d.close.to_numpy()
    j = i + 1
    if j >= len(t) or t[j] - t[i] != np.timedelta64(5, "m"):
        return None
    close_t = pd.Timestamp(t[i]) + pd.Timedelta(minutes=5)
    if close_t.hour * 60 + close_t.minute >= 1410:
        return None
    fill = o[j] + side * SLIP + (SPREAD if side > 0 else 0.0)
    risk = side * (fill - stop)
    if risk <= 0.05:
        return None                                                           # opened beyond the stop
    tp = fill + side * RR * risk
    day = pd.Timestamp(t[j]).date()
    for k in range(j, len(t)):
        ex = 0.0 if side > 0 else SPREAD
        worst, fav = (l[k] if side > 0 else h[k]) + ex, (h[k] if side > 0 else l[k]) + ex
        if side * (worst - stop) <= 0:
            px = (min(o[k] + ex, stop) if side > 0 else max(o[k] + ex, stop)) - side * SLIP
            return dict(bar=pd.Timestamp(t[i]), pnl=side * (px - fill), r=side * (px - fill) / risk, risk=risk, how="stop")
        if side * (fav - tp) >= 0:
            return dict(bar=pd.Timestamp(t[i]), pnl=side * (tp - fill), r=RR, risk=risk, how="target")
        end = pd.Timestamp(t[k]) + pd.Timedelta(minutes=5)
        if end.hour * 60 + end.minute >= 1435 or k + 1 >= len(t) or pd.Timestamp(t[k + 1]).date() != day:
            px = c[k] + ex
            return dict(bar=pd.Timestamp(t[i]), pnl=side * (px - fill), r=side * (px - fill) / risk, risk=risk, how="day end")
    return None


def run(d, use_trend):
    O, H, L, C, atr = (d[k].to_numpy(float) for k in ("open", "high", "low", "close", "atr"))
    up = (d.e50 > d.e200).to_numpy() if use_trend else np.ones(len(d), bool)
    dn = (d.e50 < d.e200).to_numpy() if use_trend else np.ones(len(d), bool)
    rows = []
    for i, stop in setups(O, H, L, C, up, atr):
        r = trade(d, i, 1, stop)
        if r:
            rows.append(dict(r, side=1))
    for i, stop in setups(-O, -L, -H, -C, dn, atr):                        # mirror image for sells
        r = trade(d, i, -1, -stop)
        if r:
            rows.append(dict(r, side=-1))
    return pd.DataFrame(rows).sort_values("bar").reset_index(drop=True)


def stats(t):
    pos, neg = t.pnl[t.pnl > 0].sum(), -t.pnl[t.pnl < 0].sum()
    yr = t.groupby(t.bar.dt.year).pnl.sum()
    eq = t.pnl.cumsum()
    return dict(n=len(t), win=100 * (t.pnl > 0).mean(), net=t.pnl.sum(), avg_r=t.r.mean(), pf=pos / neg if neg else float("inf"), yp=int((yr > 0).sum()), ny=len(yr),
                dd=(eq.cummax() - eq).max(), risk=t.risk.median(), years=yr)


def main():
    import learn
    m1 = learn.load()
    m1 = m1[(m1.time >= "2014-10-01") & (m1.time < "2023-01-01")]
    hist = prep(m1.set_index("time").resample("5min", label="left", closed="left").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna().reset_index())
    rec = prep(pd.read_parquet(ROOT / "work" / "h4b_rt_m5.parquet"))
    rec_start = rec.time.iloc[0] + pd.Timedelta(days=3)
    L = ["# Fibonacci golden-zone scalping (Instagram reel)", "", "Rules and pass rule: research/fib_golden_zone/PLAN.md (written before this run). M5 GOLD, 0.01 lot ($1 per $1 move), costs included.", "",
         f"Recent: {rec_start:%d %b} to {rec.time.iloc[-1]:%d %b %Y}.", "",
         "| Version | 2015-22 trades | Win % | Net $ | Avg R | Profit factor | Years positive | Worst drop $ | Typical stop $ | Recent trades | Recent win % | Recent net $ | Recent PF | WORKS? |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    yrs = {}
    for name, tr in (("MAIN (with EMA trend)", True), ("No trend filter", False)):
        a = run(hist, tr)
        a = a[a.bar >= "2015-01-01"]
        b = run(rec, tr)
        b = b[b.bar >= rec_start]
        s, r = stats(a), stats(b)
        ok = s["net"] > 0 and s["pf"] >= 1.15 and s["yp"] >= 6 and s["n"] >= 200 and r["net"] > 0
        L.append(f"| {name} | {s['n']} | {s['win']:.0f} | {s['net']:+.0f} | {s['avg_r']:+.3f} | {s['pf']:.2f} | {s['yp']} of {s['ny']} | {s['dd']:.0f} | {s['risk']:.2f} | "
                 f"{r['n']} | {r['win']:.0f} | {r['net']:+.0f} | {r['pf']:.2f} | {'YES' if ok else 'no'} |")
        yrs[name] = (s["years"], a, b)
        print(name, "done", flush=True)
    L += ["", "## Net $ by year", "", "| Version | " + " | ".join(str(y) for y in range(2015, 2023)) + " |", "|---|" + "---|" * 8]
    for name, (y, _, _) in yrs.items():
        L.append(f"| {name} | " + " | ".join(f"{y.get(k, 0):+.0f}" for k in range(2015, 2023)) + " |")
    L += ["", "## Exits", ""]
    for name, (_, a, b) in yrs.items():
        L.append(f"- {name}: 2015-22 " + ", ".join(f"{k} {v}" for k, v in a.how.value_counts().items()) + "; recent " + ", ".join(f"{k} {v}" for k, v in b.how.value_counts().items()) + ".")
    L += ["", "A 1:2 target needs a win rate above about 34% (plus costs) to make money."]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
