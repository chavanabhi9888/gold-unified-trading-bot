"""Break of yesterday's high/low: measurement + one trading rule (PLAN.md). Research only.
Writes reports/liquidity_breaks/REPORT.md."""
import importlib.util
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "research" / "ma_learn_m1")]
OUT = ROOT / "reports" / "liquidity_breaks" / "REPORT.md"
_spec = importlib.util.spec_from_file_location("ls_run", ROOT / "research" / "liquidity_sweep" / "run.py")
ls = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ls)


def news_days():
    cal = pd.concat([pd.read_csv(ROOT / "data" / "calendar" / f) for f in ("us_news_calendar_base.csv", "us_news_calendar_extension.csv")])
    t = pd.to_datetime(cal.time_utc, utc=True).dt.tz_convert("Europe/Athens").dt.tz_localize(None).dt.normalize()
    return set(t)


def prep(d, news):
    d = d.sort_values("time").reset_index(drop=True)[["time", "open", "high", "low", "close"]].copy()
    d["day"] = d.time.dt.normalize()
    day = d.groupby("day").agg(O=("open", "first"), H=("high", "max"), L=("low", "min"), C=("close", "last"))
    pc = day.C.shift(1)
    tr = pd.concat([day.H - day.L, (day.H - pc).abs(), (day.L - pc).abs()], axis=1).max(axis=1)
    lv = pd.DataFrame({"PDH": day.H.shift(1), "PDL": day.L.shift(1), "ATRD": tr.ewm(alpha=1 / 14, adjust=False).mean().shift(1), "DO": day.O})
    lv.loc[lv.index[:15], "ATRD"] = np.nan
    d = d.join(lv, on="day")
    hm = d.time.dt.hour * 60 + d.time.dt.minute
    d["ok"] = (hm >= 60) & (hm <= 21 * 60 + 55)
    d["sess"] = np.where(d.time.dt.hour < 9, "Asia", np.where(d.time.dt.hour < 15, "London", "New York"))
    d["news"] = d.day.isin(news)
    return d


def measure(d):
    H, L, C, day = d.high.to_numpy(), d.low.to_numpy(), d.close.to_numpy(), d.day.to_numpy()
    rows, seen = [], set()
    for i in np.flatnonzero(d.ok.to_numpy()):
        for s, lvl_name in ((1, "PDH"), (-1, "PDL")):
            key = (day[i], s)
            if key in seen:
                continue
            lvl, atrd, do = d[lvl_name].iat[i], d.ATRD.iat[i], d.DO.iat[i]
            if np.isnan(lvl) or np.isnan(atrd) or s * (do - lvl) >= 0:
                continue
            if s * ((H[i] if s > 0 else L[i]) - lvl) <= 0:
                continue
            seen.add(key)
            k = 0.25 * atrd
            up, dn = lvl + s * k, lvl - s * k
            out = "NEITHER"
            for j in range(i + 1, min(i + 13, len(d))):
                if day[j] != day[i]:
                    break
                fav = s * ((H[j] if s > 0 else L[j]) - up) >= 0
                adv = s * ((L[j] if s > 0 else H[j]) - dn) <= 0
                if fav and adv:
                    out = "UNCLEAR"; break
                if fav:
                    out = "CONTINUE"; break
                if adv:
                    out = "RETURN"; break
            rnd = abs(lvl - 50 * round(lvl / 50)) <= 0.1 * atrd
            rows.append(dict(bar=d.time.iat[i], side=s, out=out, sess=d.sess.iat[i], rnd=rnd, news=bool(d.news.iat[i]),
                             closed_beyond=s * (C[i] - lvl) > 0))
    return pd.DataFrame(rows)


def trade(d):
    C, day = d.close.to_numpy(), d.day.to_numpy()
    rows, seen, busy = [], set(), -1
    for i in np.flatnonzero(d.ok.to_numpy()):
        if i + 1 >= len(d) or day[i + 1] != day[i]:
            continue
        for s, lvl_name in ((1, "PDH"), (-1, "PDL")):
            key = (day[i], s)
            if key in seen:
                continue
            lvl, atrd, do = d[lvl_name].iat[i], d.ATRD.iat[i], d.DO.iat[i]
            if np.isnan(lvl) or np.isnan(atrd) or s * (do - lvl) >= 0 or s * (C[i] - lvl) <= 0:
                continue
            seen.add(key)                                         # first close beyond counts, even if skipped
            if i < busy:
                continue
            j, k = i + 1, 0.25 * atrd
            stop = lvl - s * k
            entry_est = d.open.iat[j]
            if s * (entry_est - stop) > 0.75 * atrd:
                continue
            fill = entry_est + s * ls.SLIP + (ls.SPREAD if s > 0 else 0.0)
            risk = s * (fill - stop)
            res = ls.simulate(d, j, s, stop, [(fill + s * 1.5 * risk, 1.0)])
            if res is None:
                continue
            res.update(bar=d.time.iat[i], side=s)
            rows.append(res)
            busy = exit_index(d, j, s, stop, fill + s * 1.5 * risk)
    return pd.DataFrame(rows)


def exit_index(d, j, s, stop, tp):
    H, L, day = d.high.to_numpy(), d.low.to_numpy(), d.day.to_numpy()
    k = j
    while k < len(d):
        ex = 0.0 if s > 0 else ls.SPREAD
        if s * (((L[k] if s > 0 else H[k]) + ex) - stop) <= 0 or s * (((H[k] if s > 0 else L[k]) + ex) - tp) >= 0:
            return k + 1
        if k + 1 >= len(d) or day[k + 1] != day[j]:
            return k + 1
        k += 1
    return k


def share(df):
    c, r = int((df.out == "CONTINUE").sum()), int((df.out == "RETURN").sum())
    n = c + r
    if n == 0:
        return "-", 0, "-"
    p = c / n
    z = (c - n / 2) / math.sqrt(n / 4)
    pval = math.erfc(abs(z) / math.sqrt(2))
    return f"{100 * p:.0f}%", n, ("<0.001" if pval < 0.001 else f"{pval:.3f}")


def main():
    import learn
    news = news_days()
    m1 = learn.load()
    m1 = m1[(m1.time >= "2014-11-01") & (m1.time < "2023-01-01")]
    h5 = prep(ls.bars(m1, "5min"), news)
    r5 = prep(pd.read_parquet(ROOT / "work" / "h4b_rt_m5.parquet"), news)
    start = r5.time.iloc[0] + pd.Timedelta(days=3)

    mh = measure(h5); mh = mh[mh.bar >= "2015-01-01"]
    mr = measure(r5); mr = mr[mr.bar >= start]
    L = ["# Break of yesterday's high / low", "", "Rules and pass rule: research/liquidity_breaks/PLAN.md (written before this run).", "",
         f"Recent: {start:%d %b} to {r5.time.iloc[-1]:%d %b %Y}. k = 0.25 x daily ATR. Window 60 minutes after the break candle.", "",
         "## Part 1: after a break, does price continue or come back?", "",
         "| Group | Breaks | Continue | Return | Unclear | Neither | Continue share | p-value vs 50% |", "|---|---|---|---|---|---|---|---|"]

    def row(name, df):
        sh, n, p = share(df)
        vc = df.out.value_counts()
        L.append(f"| {name} | {len(df)} | {vc.get('CONTINUE', 0)} | {vc.get('RETURN', 0)} | {vc.get('UNCLEAR', 0)} | {vc.get('NEITHER', 0)} | {sh} | {p} |")

    row("**2015-22, all breaks**", mh)
    row("**Recent, all breaks**", mr)
    for nm, df in (("2015-22", mh), ("Recent", mr)):
        for s, lab in ((1, "high break (up)"), (-1, "low break (down)")):
            row(f"{nm}: {lab}", df[df.side == s])
        for ss in ("Asia", "London", "New York"):
            row(f"{nm}: {ss}", df[df.sess == ss])
        row(f"{nm}: level near round $50", df[df.rnd]); row(f"{nm}: level not near round", df[~df.rnd])
        row(f"{nm}: news day", df[df.news]); row(f"{nm}: no news", df[~df.news])
        row(f"{nm}: break candle closed beyond", df[df.closed_beyond]); row(f"{nm}: break candle closed back inside", df[~df.closed_beyond])
    L += ["", "### Continue share by year (2015-22)", "", "| " + " | ".join(str(y) for y in range(2015, 2023)) + " |", "|" + "---|" * 8]
    L.append("| " + " | ".join(share(mh[mh.bar.dt.year == y])[0] for y in range(2015, 2023)) + " |")

    th = trade(h5); th = th[th.bar >= "2015-01-01"] if len(th) else th
    tr = trade(r5); tr = tr[tr.bar >= start] if len(tr) else tr
    s, r = ls.stats(th), ls.stats(tr)
    ok = s["net"] > 0 and s["pf"] >= 1.15 and s["yp"] >= 6 and s["n"] >= 200 and r["net"] > 0
    L += ["", "## Part 2: trade the break (enter after a 5m close beyond, stop 0.25 daily ATR back inside, target 1.5x)", "",
          "| Period | Trades | Win % | Net $ | Profit factor | Years positive | Typical stop $ |", "|---|---|---|---|---|---|---|",
          f"| 2015-22 | {s['n']} | {s['win']:.0f} | {s['net']:+.0f} | {s['pf']:.2f} | {s['yp']} of {s['ny']} | {s['risk']:.2f} |",
          f"| Recent | {r['n']} | {r['win']:.0f} | {r['net']:+.0f} | {r['pf']:.2f} | - | {r['risk']:.2f} |", "",
          "Net $ by year: " + ", ".join(f"{k} {v:+.0f}" for k, v in s["years"].items()), "",
          "Exits 2015-22: " + (", ".join(f"{k} {v}" for k, v in th.how.value_counts().items()) if len(th) else "none") +
          "; recent: " + (", ".join(f"{k} {v}" for k, v in tr.how.value_counts().items()) if len(tr) else "none"), "",
          f"**PASSES the plan's rule: {'YES' if ok else 'NO'}**"]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
