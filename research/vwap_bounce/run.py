"""VWAP bounce scalping test (PLAN.md). Research only. Writes reports/vwap_bounce/REPORT.md."""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "research" / "ma_learn_m1")]
OUT = ROOT / "reports" / "vwap_bounce" / "REPORT.md"
CACHE = ROOT / "work" / "vwap_recent_m1.parquet"
SERVER = ZoneInfo("Europe/Athens")
SPREAD, SLIP, RR, BUF, CROSS_MAX = 0.26, 0.10, 2.0, 0.1, 4
NEWS = ("CPI", "NFP", "FOMC_STATEMENT", "FOMC_PRESS_CONFERENCE")


def recent():
    if CACHE.exists():
        return pd.read_parquet(CACHE)
    import MetaTrader5 as mt5
    from gold_unified.lock import FileLock
    parts, start = [], datetime(2026, 7, 10, tzinfo=timezone.utc)
    with FileLock(ROOT / "work" / "mt5.lock", wait_s=180):
        mt5.initialize(path="C:/Program Files/XM Global MT5/terminal64.exe")
        while start < datetime(2026, 12, 12, tzinfo=timezone.utc):
            r = mt5.copy_rates_range("GOLD.i#", mt5.TIMEFRAME_M1, start, start + timedelta(days=15))
            if r is not None and len(r):
                parts.append(pd.DataFrame(r))
            start += timedelta(days=15)
        mt5.shutdown()
    d = pd.concat(parts).drop_duplicates("time").sort_values("time")
    d["time"] = pd.to_datetime(d.time, unit="s")
    d = d.rename(columns={"tick_volume": "volume"})[["time", "open", "high", "low", "close", "volume"]].reset_index(drop=True)
    d.to_parquet(CACHE)
    return d


def news_block():
    b = pd.read_csv(ROOT / "data" / "calendar" / "us_news_calendar_base.csv")
    e = pd.read_csv(ROOT / "data" / "calendar" / "us_news_calendar_extension.csv")
    t = pd.concat([b[["event_type", "datetime_utc"]], e[[c for c in ("event_type", "datetime_utc") if c in e.columns]]])
    t = t[t.event_type.isin(NEWS)]
    return np.sort(pd.to_datetime(t.datetime_utc, utc=True).dt.tz_localize(None).dropna().unique().to_numpy())


def prepare(d):
    d = d.sort_values("time").reset_index(drop=True)
    d["volume"] = d.volume.astype(float).clip(lower=1)
    d["sday"] = d.time.dt.normalize()
    tp = (d.high + d.low + d.close) / 3
    d["vwap"] = (tp * d.volume).groupby(d.sday).cumsum() / d.volume.groupby(d.sday).cumsum()
    pc = d.close.shift(1)
    d["atr"] = pd.concat([d.high - d.low, (d.high - pc).abs(), (d.low - pc).abs()], axis=1).max(axis=1).ewm(alpha=1 / 14, adjust=False).mean()
    utc = d.time.dt.tz_localize(SERVER, ambiguous="NaT", nonexistent="NaT").dt.tz_convert("UTC").dt.tz_localize(None)
    d["utc"] = utc
    cu = utc + pd.Timedelta(minutes=1)                                       # candle close, UTC
    m = cu.dt.hour * 60 + cu.dt.minute
    d["window"] = (m >= 13 * 60) & (m <= 17 * 60)
    # last CLOSED 5-minute candle: its close and the VWAP at that minute
    five_close = (d.time.dt.minute % 5 == 4)
    d["c5"] = d.close.where(five_close).ffill()
    d["v5"] = d.vwap.where(five_close).ffill()
    side5 = np.sign(d.c5 - d.v5).where(five_close)
    flips = (side5.ffill() != side5.ffill().shift(1)) & five_close & side5.notna() & side5.ffill().shift(1).notna()
    d["crosses"] = flips.astype(int).groupby(d.sday).cumsum()
    return d


def run(d, sideways: bool, news):
    o, h, l, c = (d[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    vw, atr, c5, v5 = d.vwap.to_numpy(), d.atr.to_numpy(), d.c5.to_numpy(), d.v5.to_numpy()
    win, crosses, utc, t = d.window.to_numpy(), d.crosses.to_numpy(), d.utc.to_numpy(), d.time.to_numpy()
    day = d.sday.to_numpy()
    rows, i, n = [], 0, len(d)
    while i < n - 1:
        if not win[i] or np.isnan(vw[i]) or np.isnan(c5[i]) or (sideways and crosses[i] >= CROSS_MAX):
            i += 1
            continue
        s = 1 if c5[i] > v5[i] else -1 if c5[i] < v5[i] else 0
        body = abs(c[i] - o[i])
        rng = h[i] - l[i]
        wick = (min(o[i], c[i]) - l[i]) if s > 0 else (h[i] - max(o[i], c[i]))
        touch = (l[i] <= vw[i] < c[i]) if s > 0 else (h[i] >= vw[i] > c[i])
        if s == 0 or not touch or rng <= 0 or wick < 2 * body or wick < 0.5 * rng:
            i += 1
            continue
        if news is not None:
            k = np.searchsorted(news, utc[i] - np.timedelta64(60, "m"))
            if k < len(news) and news[k] <= utc[i] + np.timedelta64(30, "m"):
                i += 1
                continue
        fill = c[i] + s * SLIP + (SPREAD if s > 0 else 0.0)
        stop = (l[i] if s > 0 else h[i]) - s * BUF * atr[i]
        risk = s * (fill - stop)
        if risk <= 0.05:
            i += 1
            continue
        tp = fill + s * RR * risk
        res, k = None, i + 1
        while k < n and day[k] == day[i]:
            ex = 0.0 if s > 0 else SPREAD
            worst, fav = (l[k] if s > 0 else h[k]) + ex, (h[k] if s > 0 else l[k]) + ex
            if s * (worst - stop) <= 0:
                px = (min(o[k] + ex, stop) if s > 0 else max(o[k] + ex, stop)) - s * SLIP
                res = (s * (px - fill), "stop"); break
            if s * (fav - tp) >= 0:
                res = (s * (tp - fill), "target"); break
            if not win[k]:
                res = (s * (c[k - 1] + ex - fill), "22:30 close"); break
            k += 1
        if res is None:
            res = (s * (c[k - 1] + (0.0 if s > 0 else SPREAD) - fill), "day end")
        rows.append(dict(bar=pd.Timestamp(t[i]), pnl=res[0], r=res[0] / risk, risk=risk, how=res[1], side=s))
        i = k + 1                                                            # one trade at a time
    return pd.DataFrame(rows)


def stats(t):
    if t.empty:
        return dict(n=0, win=0.0, net=0.0, avg_r=0.0, pf=0.0, yp=0, ny=0, dd=0.0, risk=0.0, years=pd.Series(dtype=float), perday=0.0)
    pos, neg = t.pnl[t.pnl > 0].sum(), -t.pnl[t.pnl < 0].sum()
    yr = t.groupby(t.bar.dt.year).pnl.sum()
    eq = t.pnl.cumsum()
    return dict(n=len(t), win=100 * (t.pnl > 0).mean(), net=t.pnl.sum(), avg_r=t.r.mean(), pf=pos / neg if neg else float("inf"), yp=int((yr > 0).sum()), ny=len(yr),
                dd=(eq.cummax() - eq).max(), risk=t.risk.median(), years=yr, perday=len(t) / max(t.bar.dt.date.nunique(), 1))


def main():
    import learn
    news = news_block()
    m1 = learn.load()
    hist = prepare(m1[(m1.time >= "2014-12-20") & (m1.time < "2023-01-01")][["time", "open", "high", "low", "close", "volume"]])
    rec = prepare(recent())
    rec = rec[rec.time >= "2026-07-16"]
    L = ["# VWAP bounce scalping (Instagram reel)", "", "Rules and pass rule: research/vwap_bounce/PLAN.md (written before this run). 1-minute entries, 0.01 lot ($1 per $1 move), costs included.", "",
         f"Recent: {rec.time.iloc[0]:%d %b} to {rec.time.iloc[-1]:%d %b %Y}.", "",
         "| Version | 2015-22 trades | Win % | Net $ | Avg R | Profit factor | Years positive | Worst drop $ | Typical stop $ | Recent trades | Recent win % | Recent net $ | Recent PF | WORKS? |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    keep = {}
    for name, sw in (("MAIN (all reel rules)", True), ("No sideways rule", False)):
        a = run(hist, sw, news)
        a = a[a.bar >= "2015-01-01"]
        b = run(rec, sw, news)
        s, r = stats(a), stats(b)
        ok = s["net"] > 0 and s["pf"] >= 1.15 and s["yp"] >= 6 and s["n"] >= 200 and r["net"] > 0
        L.append(f"| {name} | {s['n']} | {s['win']:.0f} | {s['net']:+.0f} | {s['avg_r']:+.3f} | {s['pf']:.2f} | {s['yp']} of {s['ny']} | {s['dd']:.0f} | {s['risk']:.2f} | "
                 f"{r['n']} | {r['win']:.0f} | {r['net']:+.0f} | {r['pf']:.2f} | {'YES' if ok else 'no'} |")
        keep[name] = (s, a, b)
        print(name, "done", flush=True)
    L += ["", "## Net $ by year", "", "| Version | " + " | ".join(str(y) for y in range(2015, 2023)) + " |", "|---|" + "---|" * 8]
    for name, (s, _, _) in keep.items():
        L.append(f"| {name} | " + " | ".join(f"{s['years'].get(k, 0):+.0f}" for k in range(2015, 2023)) + " |")
    L += ["", "## Exits", ""]
    for name, (_, a, b) in keep.items():
        L.append(f"- {name}: 2015-22 " + (", ".join(f"{k} {v}" for k, v in a.how.value_counts().items()) if len(a) else "none") + "; recent " + (", ".join(f"{k} {v}" for k, v in b.how.value_counts().items()) if len(b) else "none") + ".")
    blocked = {nm: (dd.groupby("sday").crosses.max() >= CROSS_MAX).mean() * 100 for nm, dd in (("2015-22", hist), ("recent", rec))}
    L += ["", f"Days that reach {CROSS_MAX}+ VWAP crosses (5-minute closes, counted from 00:00 server time): 2015-22 {blocked['2015-22']:.0f}%, recent {blocked['recent']:.0f}%.",
          "Recent 1-minute data starts on 1 Sep 2026: the terminal keeps only about 100,000 one-minute candles."]
    L += ["", "A 1:2 target needs a win rate above about 34% (plus costs) to make money."]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
