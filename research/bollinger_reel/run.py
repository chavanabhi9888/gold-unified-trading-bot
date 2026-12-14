"""Bollinger Bands reel test (PLAN.md, written first). Research only. Writes reports/bollinger_reel/REPORT.md."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "research" / "ma_learn_m1")]
OUT = ROOT / "reports" / "bollinger_reel" / "REPORT.md"
SPREAD, SLIP = 0.26, 0.10


def bars(m1, rule):
    d = m1.set_index("time").resample(rule, label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna().reset_index()
    return d


def prep(d, minutes):
    d = d.sort_values("time").reset_index(drop=True)
    c = d.close
    d["mid"] = c.rolling(20).mean()
    sd = c.rolling(20).std(ddof=0)
    d["up"], d["lo"] = d.mid + 2 * sd, d.mid - 2 * sd
    d["bw"] = (d.up - d.lo) / d.mid
    pc = c.shift(1)
    tr = pd.concat([d.high - d.low, (d.high - pc).abs(), (d.low - pc).abs()], axis=1).max(axis=1)
    d["atr"] = tr.ewm(alpha=1 / 14, adjust=False).mean()
    d["atr_med"] = d.atr.rolling(100).median().shift(1)
    d["sq"] = d.bw <= d.bw.rolling(120).min() + 1e-12
    d["sq10"] = d.sq.rolling(10).max().astype(bool)
    d["vavg"] = d.volume.rolling(20).mean().shift(1)
    d["day"] = d.time.dt.normalize()
    cm = d.time.dt.hour * 60 + d.time.dt.minute
    d["ok"] = (cm >= 60) & (cm <= 22 * 60)
    d["last_of_day"] = d.day.ne(d.day.shift(-1))
    return d


def part1(d):
    h, l = d.high.to_numpy(), d.low.to_numpy()
    n = len(d)
    rng = np.full(n, np.nan)
    hh = pd.Series(h[::-1]).rolling(16).max().to_numpy()[::-1]      # max of h[i..i+15]
    ll = pd.Series(l[::-1]).rolling(16).min().to_numpy()[::-1]
    rng[:-1] = (hh[1:] - ll[1:])                                     # next 16 candles
    d = d.assign(next_rng=rng / d.atr_med)
    c = d.close.to_numpy()
    up2 = np.full(n, np.nan); dn2 = np.full(n, np.nan)
    up2[:-1] = (hh[1:] - c[:-1]); dn2[:-1] = (c[:-1] - ll[1:])
    d["big_up"], d["big_dn"] = up2 >= 2 * d.atr_med, dn2 >= 2 * d.atr_med
    return d


def simulate(d, j, s, stop, tp, exit_mid):
    """Entry at open of j. Stop / target intrabar (worse case first), exit_mid: exit at next open after a close beyond MID. Day end at that day's last candle."""
    o, h, l, c, mid, last = (d[k].to_numpy() for k in ("open", "high", "low", "close", "mid", "last_of_day"))
    fill = o[j] + s * SLIP + (SPREAD if s > 0 else 0.0)
    if s * (fill - stop) <= 0.05 or (tp is not None and s * (tp - fill) <= 0):
        return None
    k = j
    while k < len(d):
        ex = 0.0 if s > 0 else SPREAD
        worst, best = (l[k] if s > 0 else h[k]) + ex, (h[k] if s > 0 else l[k]) + ex
        if s * (worst - stop) <= 0:
            px = (min(o[k] + ex, stop) if s > 0 else max(o[k] + ex, stop)) - s * SLIP
            return dict(pnl=s * (px - fill), how="stop", k=k)
        if tp is not None and s * (best - tp) >= 0:
            return dict(pnl=s * (tp - fill), how="target", k=k)
        if last[k]:
            return dict(pnl=s * (c[k] + ex - fill), how="day end", k=k)
        if exit_mid and s * (c[k] - mid[k]) < 0 and k + 1 < len(d):
            return dict(pnl=s * (o[k + 1] + ex - fill), how="close beyond middle", k=k + 1)
        k += 1
    return None


def run(d, version):
    o, h, l, c = (d[k].to_numpy() for k in ("open", "high", "low", "close"))
    mid, up, lo, atr = (d[k].to_numpy() for k in ("mid", "up", "lo", "atr"))
    vol, vavg, sq10, ok, last = (d[k].to_numpy() for k in ("volume", "vavg", "sq10", "ok", "last_of_day"))
    above = pd.Series(c > up).rolling(10).sum().to_numpy()
    below = pd.Series(c < lo).rolling(10).sum().to_numpy()
    mid5, mid10 = d.mid.shift(5).to_numpy(), d.mid.shift(10).to_numpy()
    rows, busy = [], -1
    for i in range(130, len(d) - 1):
        if i < busy or not ok[i] or last[i] or np.isnan(mid[i]):
            continue
        s = 0
        if version == "S":
            if sq10[i] and vol[i] > vavg[i]:
                s = 1 if c[i] > up[i] else -1 if c[i] < lo[i] else 0
            if s:
                stop, tp, em = mid[i] - s * 0.1 * atr[i], None, True
        elif version == "T":
            if above[i] >= 2 and mid[i] > mid5[i] and l[i] <= mid[i] < c[i]:
                s = 1
            elif below[i] >= 2 and mid[i] < mid5[i] and h[i] >= mid[i] > c[i]:
                s = -1
            if s:
                half = up[i] - mid[i]
                stop, tp, em = (lo[i], up[i] + half, False) if s > 0 else (up[i], lo[i] - half, False)
        else:  # R
            if abs(mid[i] - mid10[i]) < 0.5 * atr[i] and not sq10[i]:
                if h[i] >= up[i] > c[i]:
                    s = -1
                elif l[i] <= lo[i] < c[i]:
                    s = 1
            if s:
                stop = (h[i] + 0.5 * atr[i]) if s < 0 else (l[i] - 0.5 * atr[i])
                tp, em = mid[i], False
        if not s:
            continue
        r = simulate(d, i + 1, s, stop, tp, em)
        if r is None:
            continue
        rows.append(dict(bar=d.time.iat[i], side=s, pnl=r["pnl"], how=r["how"], risk=abs(o[i + 1] - stop)))
        busy = r["k"] + 1
    return pd.DataFrame(rows)


def stats(t):
    if t.empty:
        return dict(n=0, win=0.0, net=0.0, pf=0.0, yp=0, ny=0, risk=0.0, years={})
    pos, neg = t.pnl[t.pnl > 0].sum(), -t.pnl[t.pnl < 0].sum()
    yr = t.groupby(t.bar.dt.year).pnl.sum()
    return dict(n=len(t), win=100 * (t.pnl > 0).mean(), net=t.pnl.sum(), pf=pos / neg if neg else float("inf"), yp=int((yr > 0).sum()), ny=len(yr), risk=t.risk.median(), years=yr.to_dict())


def main():
    import learn
    m1 = learn.load()
    m1 = m1[(m1.time >= "2014-11-01") & (m1.time < "2023-01-01")][["time", "open", "high", "low", "close", "volume"]]
    rec = pd.read_parquet(ROOT / "work" / "vwap_recent_m1.parquet")[["time", "open", "high", "low", "close", "volume"]]
    L = ["# Bollinger Bands reel", "", "Rules and pass rule: research/bollinger_reel/PLAN.md (written before this run). 0.01 lot, costs included.", ""]
    keep = {}
    for tf, rule, mins in (("M15", "15min", 15), ("M5", "5min", 5)):
        h = prep(bars(m1, rule), mins)
        h = h[h.time >= "2014-12-01"].reset_index(drop=True)
        r = prep(bars(rec, rule), mins)
        rstart = r.time.iloc[0] + pd.Timedelta(days=3)
        if tf == "M15":
            p = part1(h)
            p = p[p.time >= "2015-01-01"]
            L += ["## Part 1: does a squeeze come before a bigger move? (M15, next 4 hours)", "",
                  "Next-16-candle range divided by the normal (median) ATR. Higher = bigger move.", "",
                  "| Period | All candles: avg range | Squeeze candles: avg range | Ratio | Squeezes | After a squeeze: 2-ATR move UP | 2-ATR move DOWN |", "|---|---|---|---|---|---|---|"]
            for name, x in (("2015-19", p[p.time.dt.year <= 2019]), ("2020-22", p[p.time.dt.year >= 2020])):
                a, sq = x.next_rng.mean(), x[x.sq].next_rng.mean()
                s_ = x[x.sq]
                L.append(f"| {name} | {a:.2f} | {sq:.2f} | {sq / a:.2f} | {len(s_)} | {100 * s_.big_up.mean():.0f}% | {100 * s_.big_dn.mean():.0f}% |")
            L.append("")
        L += [f"## Part 2: trades on {tf}", "", f"Recent = {rstart:%d %b} to {r.time.iloc[-1]:%d %b %Y}.", "",
              "| Version | 2015-22 trades | Win % | Net $ | PF | Years + | Typical stop $ | 2015-19 net | 2020-22 net | Recent trades | Recent net $ | Recent PF | WORKS? |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for v, name in (("S", "S. Squeeze breakout (close outside + volume)"), ("T", "T. Trend: pullback to the middle line"), ("R", "R. Sideways: sell upper / buy lower band")):
            a = run(h, v); a = a[a.bar >= "2015-01-01"] if len(a) else a
            b = run(r, v); b = b[b.bar >= rstart] if len(b) else b
            s, q = stats(a), stats(b)
            n1 = a[a.bar.dt.year <= 2019].pnl.sum() if len(a) else 0
            n2 = a[a.bar.dt.year >= 2020].pnl.sum() if len(a) else 0
            ok = s["net"] > 0 and s["pf"] >= 1.15 and s["yp"] >= 6 and s["n"] >= 200 and q["net"] > 0
            L.append(f"| {name} | {s['n']} | {s['win']:.0f} | {s['net']:+.0f} | {s['pf']:.2f} | {s['yp']} of {s['ny']} | {s['risk']:.2f} | {n1:+.0f} | {n2:+.0f} | {q['n']} | {q['net']:+.0f} | {q['pf']:.2f} | "
                     f"{('YES' if ok else 'no') if tf == 'M15' else '(check only)'} |")
            keep[(tf, v)] = (s, a, b)
            print(tf, v, "done", flush=True)
        L.append("")
    L += ["## Net $ by year (M15)", "", "| Version | " + " | ".join(str(y) for y in range(2015, 2023)) + " |", "|---|" + "---|" * 8]
    for v in "STR":
        s = keep[("M15", v)][0]
        L.append(f"| {v} | " + " | ".join(f"{s['years'].get(y, 0):+.0f}" for y in range(2015, 2023)) + " |")
    L += ["", "## Exits (M15, 2015-22)", ""]
    for v in "STR":
        a = keep[("M15", v)][1]
        L.append(f"- {v}: " + (", ".join(f"{k} {n}" for k, n in a.how.value_counts().items()) if len(a) else "none"))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
