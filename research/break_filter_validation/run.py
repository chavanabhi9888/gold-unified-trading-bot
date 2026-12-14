"""Yesterday high/low break filter: independent validation. READ-ONLY. Rules: reports/break_filter_validation/methodology.md (written first).
No MT5, no new data, no bot/config change. Outputs in reports/break_filter_validation/."""
import json
import math
import os
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports" / "break_filter_validation"
SCRATCH = Path(os.environ.get("BFV_SCRATCH", ROOT / "work"))
H_FILE = SCRATCH / "bfv_hist_scaled_m1.parquet"
R_FILE = ROOT / "work" / "sr_retest_m1.parquet"
DURS = [0, 15, 30, 45, 60, 90, 120]
RNG = np.random.default_rng(20261211)
DAY = 86400


# ============================================================ shared: breakout events from M1 (or M5) candles
def daily_table(t, o, h, l, c, per_day_min):
    m = pd.DataFrame(dict(t=t, o=o, h=h, l=l, c=c))
    m["day"] = m.t // DAY
    dd = m.groupby("day").agg(o=("o", "first"), h=("h", "max"), l=("l", "min"), c=("c", "last"), n=("c", "size"))
    full = dd[dd.n >= per_day_min].copy()
    pc = full.c.shift(1)
    tr = pd.concat([full.h - full.l, (full.h - pc).abs(), (full.l - pc).abs()], axis=1).max(axis=1)
    full["atr"] = tr.ewm(alpha=1 / 14, adjust=False).mean()
    full.loc[full.index[:14], "atr"] = np.nan
    up, dn = full.h.diff(), -full.l.diff()
    pdm = np.where((up > dn) & (up > 0), up, 0.0)
    ndm = np.where((dn > up) & (dn > 0), dn, 0.0)
    a = tr.ewm(alpha=1 / 14, adjust=False).mean()
    pdi = 100 * pd.Series(pdm, index=full.index).ewm(alpha=1 / 14, adjust=False).mean() / a
    ndi = 100 * pd.Series(ndm, index=full.index).ewm(alpha=1 / 14, adjust=False).mean() / a
    dx = 100 * (pdi - ndi).abs() / (pdi + ndi)
    full["adx"] = dx.ewm(alpha=1 / 14, adjust=False).mean()
    full.loc[full.index[:28], "adx"] = np.nan
    full["atr_med100"] = full.atr.rolling(100, min_periods=60).median()
    # map every calendar day to "yesterday" = last earlier full day
    rows, prev = {}, None
    for d in dd.index:
        if prev is not None:
            y = full.loc[prev]
            rows[d] = dict(pdh=y.h, pdl=y.l, atr_d=y.atr, adx_y=y.adx, vol_ratio=y.atr / y.atr_med100 if y.atr_med100 > 0 else np.nan, day_open=dd.at[d, "o"])
        if d in full.index:
            prev = d
    return pd.DataFrame.from_dict(rows, orient="index")


def m5_of(t, o, h, l, c):
    m = pd.DataFrame(dict(t=t, o=o, h=h, l=l, c=c))
    g = m.assign(b=m.t // 300 * 300).groupby("b").agg(o=("o", "first"), h=("h", "max"), l=("l", "min"), c=("c", "last")).reset_index()
    pc = g.c.shift(1)
    tr = pd.concat([g.h - g.l, (g.h - pc).abs(), (g.l - pc).abs()], axis=1).max(axis=1)
    g["atr5"] = tr.ewm(alpha=1 / 14, adjust=False).mean()
    return g


def find_events(t, o, h, l, c, per_day_min, label):
    """One row per qualifying event (methodology 2)."""
    dt = daily_table(t, o, h, l, c, per_day_min)
    g = m5_of(t, o, h, l, c)
    g["day"] = g.b // DAY
    g = g.join(dt, on="day")
    sod = g.b % DAY
    g = g[(sod >= 3600) & (sod <= 21 * 3600 + 55 * 60) & g.atr_d.notna()]
    ev = []
    for side, lv in ((1, "pdh"), (-1, "pdl")):
        x = g[(side * (g.day_open - g[lv]) < 0) & (side * (g.c - g[lv]) > 0)]
        x = x.groupby("day").head(1)
        for r in x.itertuples():
            level = getattr(r, lv)
            ev.append(dict(set=label, day=pd.Timestamp(r.day * DAY, unit="s").date(), side=side, level=level, t0=int(r.b) + 300, p0=r.c,
                           atr_d=r.atr_d, atr5=r.atr5, strength=side * (r.c - level) / r.atr5 if r.atr5 > 0 else np.nan,
                           adx_y=r.adx_y, vol_ratio=r.vol_ratio, gap_open=bool(not (r.pdl < r.day_open < r.pdh)),
                           hour=int((r.b % DAY) // 3600)))
    e = pd.DataFrame(ev).sort_values("t0").reset_index(drop=True)
    e["both_sides_same_day"] = e.groupby("day").side.transform("nunique") > 1
    e["session"] = np.where(e.hour < 9, "Asia", np.where(e.hour < 15, "London", "New York"))
    return e


def outcomes(e, t, h, l, c):
    """Barrier outcomes after t0 on the given candles (no candle before t0 is used)."""
    t = np.asarray(t, np.int64)
    res = {f"k{k}_h{H}": [] for k in (0.10, 0.25, 0.50) for H in (30, 60, 120)}
    old, failed, move60 = [], [], []
    m5 = m5_of(t, h, h, l, c)                                      # closes of 5m candles for the failed-break check
    m5t, m5c = m5.b.to_numpy() + 300, m5.c.to_numpy()
    for r in e.itertuples():
        j0 = int(np.searchsorted(t, r.t0))
        s = r.side
        for k in (0.10, 0.25, 0.50):
            for H in (30, 60, 120):
                res[f"k{k}_h{H}"].append(_barrier(t, h, l, j0, r.t0 + H * 60, s, r.p0, k * r.atr_d))
        old.append(_barrier(t, h, l, j0, r.t0 + 3600, s, r.level, 0.25 * r.atr_d))
        a, b = np.searchsorted(m5t, r.t0, side="right"), np.searchsorted(m5t, r.t0 + 3600, side="right")
        failed.append(bool((s * (m5c[a:b] - r.level) <= 0).any()))
        jj = int(np.searchsorted(t, r.t0 + 3600, side="right")) - 1
        move60.append(s * (c[jj] - r.p0) / r.atr_d if jj >= j0 else np.nan)
    for kname, v in res.items():
        e[kname] = v
    e["old_def"], e["failed_60"], e["move60_atr"] = old, failed, move60
    return e


def _barrier(t, h, l, j0, tend, s, ref, k):
    up, dn = ref + s * k, ref - s * k
    j = j0
    while j < len(t) and t[j] < tend:
        fav = s * ((h[j] if s > 0 else l[j]) - up) >= 0
        adv = s * ((l[j] if s > 0 else h[j]) - dn) <= 0
        if fav and adv:
            return "UNCLEAR"
        if fav:
            return "CONT"
        if adv:
            return "REV"
        j += 1
    return "NONE"


def wilson(c, n):
    if n == 0:
        return (np.nan, np.nan, np.nan)
    p, z = c / n, 1.96
    d = 1 + z * z / n
    m = (p + z * z / (2 * n)) / d
    w = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return p, m - w, m + w


def rate(df, col="k0.25_h60"):
    cont, rev = int((df[col] == "CONT").sum()), int((df[col] == "REV").sum())
    p, lo, hi = wilson(cont, cont + rev)
    return dict(events=len(df), cont=cont, rev=rev, unclear=int((df[col] == "UNCLEAR").sum()), none=int((df[col] == "NONE").sum()),
                rate=p, ci_lo=lo, ci_hi=hi)


# ============================================================ Level bounce replay (read-only copy of the existing engine)
def make_replay(m1_file):
    src = (ROOT / "research" / "sr_retest_touch4" / "run.py").read_text(encoding="utf-8")
    src = src.split("# ------------------------------------------------------------------ report")[0]
    for old, new in (('CACHE = ROOT / "work" / "sr_retest_m1.parquet"', 'CACHE = Path(M1_FILE)'),
                     ("if CACHE.exists() and time.time() - CACHE.stat().st_mtime < 3 * 3600:", "if True:                      # read-only: cached file only, never MT5"),
                     ('if x["signal"]:', 'if x["signal"] and not (HOLD and BLOCK(int(ce), x["side"])):'),
                     ("trades.append(dict(tr, exit=ex - s * slip, how=", "trades.append(dict(tr, slipped=1, exit=ex - s * slip, how="),
                     ('ROOT = Path(__file__).resolve().parents[2]', f'ROOT = Path(r"{ROOT}")')):
        assert src.count(old) == 1, old
        src = src.replace(old, new)
    ns = dict(__name__="sr_replay", M1_FILE=str(m1_file), HOLD=0, BLOCKED=[])
    exec(compile(src, "sr_replay", "exec"), ns)
    assert "MetaTrader5" not in sys.modules, "MT5 must not be loaded"
    W = windows(ns["t1"], ns["O"], ns["H"], ns["L"], ns["C"])

    def block(T, s):
        up, dn = W.get(T // DAY, (None, None))
        hold = ns["HOLD"] * 60
        hit = (s < 0 and up is not None and up <= T <= up + hold) or (s > 0 and dn is not None and dn <= T <= dn + hold)
        if hit:
            ns["BLOCKED"].append((T, s))
        return hit
    ns["BLOCK"] = block
    return ns


def windows(t, o, h, l, c):
    m = pd.DataFrame(dict(t=np.asarray(t, np.int64), o=o, h=h, l=l, c=c))
    m["day"] = m.t // DAY
    dd = m.groupby("day").agg(o=("o", "first"), h=("h", "max"), l=("l", "min"), n=("c", "size"))
    f = m.assign(b=m.t // 300 * 300).groupby("b").agg(day=("day", "first"), c=("c", "last")).reset_index()
    sod = f.b % DAY
    f = f[(sod >= 3600) & (sod <= 21 * 3600 + 55 * 60)]
    fu = {d: x for d, x in f.groupby("day")}
    out, prev = {}, None
    for day in dd.index:
        if prev is not None and day in fu:
            pdh, pdl, do = dd.at[prev, "h"], dd.at[prev, "l"], dd.at[day, "o"]
            x = fu[day]
            up = int(x.b[x.c > pdh].min()) + 300 if do < pdh and (x.c > pdh).any() else None
            dn = int(x.b[x.c < pdl].min()) + 300 if do > pdl and (x.c < pdl).any() else None
            out[day] = (up, dn)
        if dd.at[day, "n"] >= 600:
            prev = day
    return out


def replay_job(args):
    """(set name, duration) -> trades table (slippage 0.12, plus 0.30 derived) and the blocked signals."""
    name, hold = args
    ns = make_replay(H_FILE if name == "H" else R_FILE)
    ns["HOLD"] = hold
    T15, t1 = ns["T15"], ns["t1"]
    now = int(t1[-1]) + 60
    jobs = {"H": [("pivot", int(T15[0]) + 3 * DAY, now, ns["pivot_levels"])],
            "R": [("pivot", int(T15[0]) + 3 * DAY, now, ns["pivot_levels"]), ("owner", min(h["srv"] for h in ns["HIST"]), now, ns["owner_levels"])]}[name]
    out = []
    for lv, st, en, fn in jobs:
        ns["BLOCKED"] = []
        r = ns["run"](st, en, fn, 2.0, False, 0.12)
        if len(r):
            r["slipped"] = r.get("slipped", pd.Series(0, index=r.index)).fillna(0)
            r["pnl030"] = r.pnl - 0.18 * r.slipped
            r = r.rename(columns={"pnl": "pnl012"})
        r["set"], r["levels"], r["hold"] = name, lv, hold
        out.append((r, pd.DataFrame(ns["BLOCKED"], columns=["T", "side"]).assign(set=name, levels=lv, hold=hold)))
        print(f"replay {name} {lv} hold {hold}: {len(r)} trades, {len(ns['BLOCKED'])} blocked", flush=True)
    return out


def build_hist_file():
    sys.path.insert(0, str(ROOT / "research" / "ma_learn_m1"))
    import learn
    d = learn.load()
    d = d[(d.time >= "2014-10-01") & (d.time < "2023-01-01")]
    t = d.time.astype("datetime64[s]").astype("int64").to_numpy()
    scale = 3650.0 / float(d.close[d.time >= "2015-01-01"].median())
    raw = pd.DataFrame(dict(time=t, open=d.open.to_numpy(), high=d.high.to_numpy(), low=d.low.to_numpy(), close=d.close.to_numpy()))
    sc = raw.copy()
    for k in ("open", "high", "low", "close"):
        sc[k] = sc[k] * scale
    SCRATCH.mkdir(parents=True, exist_ok=True)
    sc.to_parquet(H_FILE)
    return raw, scale


# ============================================================ statistics helpers
def max_dd(p):
    if not len(p):
        return 0.0
    eq = np.cumsum(p)
    return float((np.maximum.accumulate(np.concatenate([[0], eq]))[1:] - eq).max())


def day_boot(base, filt, col, n=2000):
    """95% CI of (filtered total - base total), resampling trading days (by entry day)."""
    b = base.groupby(base.open // DAY)[col].sum() if len(base) else pd.Series(dtype=float)
    f = filt.groupby(filt.open // DAY)[col].sum() if len(filt) else pd.Series(dtype=float)
    days = sorted(set(b.index) | set(f.index))
    diff = (f.reindex(days).fillna(0) - b.reindex(days).fillna(0)).to_numpy()
    if not len(diff):
        return 0.0, 0.0, 0.0
    idx = RNG.integers(0, len(diff), size=(n, len(diff)))
    s = diff[idx].sum(axis=1)
    return float(diff.sum()), float(np.percentile(s, 2.5)), float(np.percentile(s, 97.5))


def compare(base, filt, col):
    kb = set(zip(base.open, base.side)) if len(base) else set()
    kf = set(zip(filt.open, filt.side)) if len(filt) else set()
    rem = base[[k not in kf for k in zip(base.open, base.side)]] if len(base) else base
    add = filt[[k not in kb for k in zip(filt.open, filt.side)]] if len(filt) else filt
    ch, lo, hi = day_boot(base, filt, col)
    return dict(trades_base=len(base), trades_filter=len(filt), removed=len(rem),
                removed_losers=int((rem[col] < 0).sum()) if len(rem) else 0, loss_avoided=float(-rem[col][rem[col] < 0].sum()) if len(rem) else 0.0,
                removed_winners=int((rem[col] > 0).sum()) if len(rem) else 0, profit_missed=float(rem[col][rem[col] > 0].sum()) if len(rem) else 0.0,
                added=len(add), added_net=float(add[col].sum()) if len(add) else 0.0,
                net_base=float(base[col].sum()) if len(base) else 0.0, net_filter=float(filt[col].sum()) if len(filt) else 0.0,
                change=ch, change_ci_lo=lo, change_ci_hi=hi,
                dd_base=max_dd(base[col].to_numpy()) if len(base) else 0.0, dd_filter=max_dd(filt[col].to_numpy()) if len(filt) else 0.0,
                removed_buy_net=float(rem[col][rem.side > 0].sum()) if len(rem) else 0.0, removed_buy=int((rem.side > 0).sum()) if len(rem) else 0,
                removed_sell_net=float(rem[col][rem.side < 0].sum()) if len(rem) else 0.0, removed_sell=int((rem.side < 0).sum()) if len(rem) else 0,
                buy_net_base=float(base[col][base.side > 0].sum()) if len(base) else 0.0, buy_net_filter=float(filt[col][filt.side > 0].sum()) if len(filt) else 0.0,
                sell_net_base=float(base[col][base.side < 0].sum()) if len(base) else 0.0, sell_net_filter=float(filt[col][filt.side < 0].sum()) if len(filt) else 0.0)


# ============================================================ main
def main():
    OUT.mkdir(parents=True, exist_ok=True)
    raw, scale = build_hist_file()
    print(f"history M1 rows {len(raw)}, price scale for the replay {scale:.3f}", flush=True)

    # ---------------- events
    eh = find_events(raw.time.to_numpy(), raw.open.to_numpy(), raw.high.to_numpy(), raw.low.to_numpy(), raw.close.to_numpy(), 600, "H")
    eh = outcomes(eh, raw.time.to_numpy(), raw.high.to_numpy(), raw.low.to_numpy(), raw.close.to_numpy())
    eh = eh[eh.day >= pd.Timestamp("2015-01-01").date()].copy()
    eh["period"] = np.where(pd.to_datetime(eh.day).dt.year <= 2019, "DEV 2015-19", "OOS 2020-22")
    rm = pd.read_parquet(R_FILE)
    er = find_events(rm.time.to_numpy(), rm.open.to_numpy(), rm.high.to_numpy(), rm.low.to_numpy(), rm.close.to_numpy(), 600, "R")
    er = outcomes(er, rm.time.to_numpy(), rm.high.to_numpy(), rm.low.to_numpy(), rm.close.to_numpy())
    er["period"] = "Recent XM Sep-Dec 2026"
    r5 = pd.read_parquet(ROOT / "work" / "h4b_rt_m5.parquet")
    t5 = r5.time.astype("datetime64[s]").astype("int64").to_numpy()
    e5 = find_events(t5, r5.open.to_numpy(), r5.high.to_numpy(), r5.low.to_numpy(), r5.close.to_numpy(), 120, "R5")
    e5 = outcomes(e5, t5, r5.high.to_numpy(), r5.low.to_numpy(), r5.close.to_numpy())
    e5["period"] = "Recent Standard Jul-Dec 2026 (M5 resolution)"
    ev = pd.concat([eh, er, e5], ignore_index=True)
    # bins fixed on DEV
    dev = eh[eh.period == "DEV 2015-19"]
    sq = dev.strength.quantile([1 / 3, 2 / 3]).to_numpy()
    vq = dev.vol_ratio.quantile([1 / 3, 2 / 3]).to_numpy()
    ev["strength_bin"] = pd.cut(ev.strength, [-np.inf, sq[0], sq[1], np.inf], labels=["small", "moderate", "strong"])
    ev["vol_bin"] = pd.cut(ev.vol_ratio, [-np.inf, vq[0], vq[1], np.inf], labels=["low vol", "mid vol", "high vol"])
    ev["trend_bin"] = pd.cut(ev.adx_y, [-np.inf, 20, 25, np.inf], right=False, labels=["sideways ADX<20", "mixed 20-25", "trending ADX>=25"])
    ev["t0_server"] = pd.to_datetime(ev.t0, unit="s")
    ev["t0_ist"] = ev.t0_server - pd.Timedelta(hours=2) + pd.Timedelta(hours=5, minutes=30)   # approximate (server UTC+2 in winter, +3 in summer)
    ev.drop(columns=["t0"]).to_csv(OUT / "breakout_events.csv", index=False)
    print("events:", ev.groupby("period").size().to_dict(), flush=True)

    # ---------------- replays (2 workers so the live bots keep their CPU)
    jobs = [(n, d) for n in ("H", "R") for d in DURS]
    with Pool(2) as p:
        got = p.map(replay_job, jobs)
    trades = pd.concat([t for g in got for t, _ in g], ignore_index=True)
    blocked = pd.concat([b for g in got for _, b in g], ignore_index=True)
    trades.to_csv(OUT / "replay_trades.csv", index=False)
    report(ev, trades, blocked, scale, sq, vq)


def period_of(tr):
    y = pd.to_datetime(tr.open, unit="s").dt.year
    out = np.where(tr.set == "R", np.where(tr.levels == "owner", "Owner levels 8-11 Dec 2026", "Recent pivots Sep-Dec 2026 (discovery)"),
                   np.where(y <= 2019, "DEV 2015-19", "OOS 2020-22"))
    return out


def report(ev, trades, blocked, scale, sq, vq):
    trades = trades[~((trades.set == "H") & (pd.to_datetime(trades.open, unit="s") < "2015-01-01"))].copy()
    trades["period"] = period_of(trades)
    periods = ["DEV 2015-19", "OOS 2020-22", "2015-22 all", "Recent pivots Sep-Dec 2026 (discovery)", "Owner levels 8-11 Dec 2026"]

    def sel(p, hold):
        x = trades[trades.hold == hold]
        if p == "2015-22 all":
            return x[x.set == "H"]
        return x[x.period == p]
    rows, bs = [], []
    for p in periods:
        base = sel(p, 0)
        for hold in DURS[1:]:
            f = sel(p, hold)
            for col, slip in (("pnl012", 0.12), ("pnl030", 0.30)):
                c = compare(base, f, col)
                rows.append(dict(period=p, block_minutes=hold, slippage=slip, **c))
    dc = pd.DataFrame(rows)
    dc.to_csv(OUT / "duration_comparison.csv", index=False)
    bsc = dc[["period", "block_minutes", "slippage", "removed_buy", "removed_buy_net", "removed_sell", "removed_sell_net", "buy_net_base", "buy_net_filter", "sell_net_base", "sell_net_filter"]]
    bsc.to_csv(OUT / "buy_sell_comparison.csv", index=False)

    # ---------------- yearly
    yr = []
    eh = ev[ev.set == "H"].copy()
    eh["year"] = pd.to_datetime(eh.day).dt.year
    th = trades[trades.set == "H"].copy()
    th["year"] = pd.to_datetime(th.open, unit="s").dt.year
    for y, x in eh.groupby("year"):
        r = rate(x)
        b, f = th[(th.year == y) & (th.hold == 0)], th[(th.year == y) & (th.hold == 60)]
        c = compare(b, f, "pnl012")
        yr.append(dict(year=y, events=len(x), up=int((x.side > 0).sum()), down=int((x.side < 0).sum()), cont=r["cont"], rev=r["rev"], none=r["none"],
                       cont_rate=r["rate"], ci_lo=r["ci_lo"], ci_hi=r["ci_hi"], failed_60_share=x.failed_60.mean(), median_daily_atr=x.atr_d.median(),
                       median_vol_ratio=x.vol_ratio.median(), lb_trades=c["trades_base"], lb_net_base_012=c["net_base"], lb_change_60_012=c["change"],
                       lb_removed_60=c["removed"]))
    yrs = pd.DataFrame(yr)
    yrs.to_csv(OUT / "yearly_statistics.csv", index=False)

    charts(ev, dc, yrs)
    write_report(ev, dc, yrs, blocked, scale, sq, vq, trades)


def charts(ev, dc, yrs):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    BLUE, ORANGE, INK, INK2, GRID = "#257de0", "#f47230", "#191919", "#666666", "#e7e7e7"
    plt.rcParams.update({"axes.edgecolor": "#c2c2c2", "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2, "font.size": 10})
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.2))
    x = yrs.year.to_numpy()
    ax[0].axhline(0.5, color="#c2c2c2", lw=1)
    ax[0].errorbar(x, yrs.cont_rate, yerr=[yrs.cont_rate - yrs.ci_lo, yrs.ci_hi - yrs.cont_rate], fmt="o", color=BLUE, ms=6, lw=2, capsize=0)
    ax[0].axvspan(2019.5, 2022.5, color="#f9f9f9", zorder=0)
    ax[0].text(2017, 0.86, "DEV", color=INK2, ha="center"); ax[0].text(2021, 0.86, "OOS", color=INK2, ha="center")
    ax[0].set_ylim(0.3, 0.9); ax[0].set_ylabel("continuation rate (95% CI)")
    ax[0].set_title("After a confirmed break: continuation by year\n(k = 0.25 x daily ATR from the close, 60 min)", color=INK, fontsize=10, loc="left")
    ax[0].grid(axis="y", color=GRID, lw=0.6); ax[0].set_axisbelow(True)
    for s in ("top", "right"):
        ax[0].spines[s].set_visible(False)
    for i, (p, col) in enumerate((("DEV 2015-19", BLUE), ("OOS 2020-22", ORANGE))):
        d = dc[(dc.period == p) & (dc.slippage == 0.12)]
        xx = d.block_minutes.to_numpy() + (i - 0.5) * 3
        ax[1].errorbar(xx, d.change, yerr=[d.change - d.change_ci_lo, d.change_ci_hi - d.change], fmt="o", color=col, ms=6, lw=2, capsize=0, label=p)
    ax[1].axhline(0, color="#c2c2c2", lw=1)
    ax[1].set_xticks(DURS[1:]); ax[1].set_xlabel("block minutes"); ax[1].set_ylabel("net $ change vs no filter (95% CI)")
    ax[1].set_title("Level bounce replay (pivot levels): change in net $ by block duration\n(slippage 0.12; 2015-22 prices scaled to today)", color=INK, fontsize=10, loc="left")
    ax[1].legend(frameon=False, labelcolor=INK2)
    ax[1].grid(axis="y", color=GRID, lw=0.6); ax[1].set_axisbelow(True)
    for s in ("top", "right"):
        ax[1].spines[s].set_visible(False)
    fig.tight_layout()
    fig.savefig(OUT / "charts.png", dpi=130)
    plt.close(fig)


def fmt_rate(r):
    return f"{100 * r['rate']:.1f}% ({100 * r['ci_lo']:.1f}-{100 * r['ci_hi']:.1f})" if r["cont"] + r["rev"] else "-"


def write_report(ev, dc, yrs, blocked, scale, sq, vq, trades):
    L = ["# Yesterday high/low break filter: independent validation", "",
         "READ-ONLY. Method and verdict rules: methodology.md (written before the run). No MT5 connection, no bot / config / approval change.", ""]
    # ---------- Q1
    L += ["## Q1. Continuation after a confirmed break", "",
          "Continuation = within 60 min of the confirming 5m close, price goes 0.25 x daily ATR further in the break direction (from that close) before going 0.25 x daily ATR against it. A random walk gives ~50%.", "",
          "| Period | Events | Up | Down | Continuation, all (95% CI) | Up | Down | No resolution in 60 min | Closed back inside within 60 min | Mean move after 60 min (daily ATR) |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    order = ["DEV 2015-19", "OOS 2020-22", "Recent XM Sep-Dec 2026", "Recent Standard Jul-Dec 2026 (M5 resolution)"]
    E = {}
    for p in order:
        x = ev[ev.period == p]
        a, u, d = rate(x), rate(x[x.side > 0]), rate(x[x.side < 0])
        E[p] = (a, u, d)
        L.append(f"| {p} | {len(x)} | {int((x.side > 0).sum())} | {int((x.side < 0).sum())} | {fmt_rate(a)} | {fmt_rate(u)} | {fmt_rate(d)} | "
                 f"{a['none']} ({100 * a['none'] / max(len(x), 1):.0f}%) | {100 * x.failed_60.mean():.0f}% | {x.move60_atr.mean():+.3f} |")
    hh = ev[ev.set == "H"]
    L += ["", "Sensitivity (2015-22, continuation rate):", "", "| Barrier k | 30 min | 60 min | 120 min |", "|---|---|---|---|"]
    for k in (0.10, 0.25, 0.50):
        L.append(f"| {k} x daily ATR | " + " | ".join(fmt_rate(rate(hh, f"k{k}_h{H}")) for H in (30, 60, 120)) + " |")
    o = rate(hh, "old_def")
    cb = hh[hh.strength > 0]
    L += ["", f"Earlier study's definition (barriers from the LEVEL, not from the close): {fmt_rate(o)} over all 2015-22 events. "
          "This reproduces the earlier '76%' (that study also measured from the level, for breaks whose 5m candle closed beyond it). "
          "Measured from the level, part of the move is already done at the close, so it overstates what is still available after confirmation.",
          f"Gap-open days (day opened outside yesterday's whole range): {int(hh.gap_open.sum())} of {len(hh)} events. Days with both an up and a down event: {int(hh.both_sides_same_day.sum())} events.", ""]
    # ---------- Q3/Q4
    L += ["## Q3. Breakout strength (close beyond the level / 5m ATR; bins = DEV terciles)", "",
          f"Bins: small < {sq[0]:.2f}, moderate {sq[0]:.2f}-{sq[1]:.2f}, strong > {sq[1]:.2f} x 5m ATR.", ""]
    L += grp_table(ev, "strength_bin", ["small", "moderate", "strong"])
    L += ["## Q4. Market conditions", "", f"Volatility = yesterday's daily ATR / its 100-day median; DEV terciles {vq[0]:.2f} / {vq[1]:.2f}. Trend = yesterday's daily ADX(14).", ""]
    L += grp_table(ev, "vol_bin", ["low vol", "mid vol", "high vol"])
    L += grp_table(ev, "trend_bin", ["sideways ADX<20", "mixed 20-25", "trending ADX>=25"])
    L += grp_table(ev, "session", ["Asia", "London", "New York"])
    # ---------- Q2/Q5
    L += ["## Q2 / Q5. Level bounce replay by block duration", "",
          f"Live bounce.py rules, pivot levels (no owner-level history before 8 Dec 2026). 2015-22 prices x {scale:.3f} so the fixed-dollar rules meet today's swing sizes; costs = spread 0.26 + stop slippage. "
          "Change = filtered net - unfiltered net (full replay: a blocked signal frees the bot for later signals). CI = day bootstrap 95%.", ""]
    for slip in (0.12, 0.30):
        L += [f"### Slippage {slip}", "", "| Period | Block min | Trades (base -> filter) | Removed: losers / $ avoided | Removed: winners / $ missed | Added later (net $) | Net base | Net filter | Change (95% CI) | Max DD base -> filter |",
              "|---|---|---|---|---|---|---|---|---|---|"]
        for p in ["DEV 2015-19", "OOS 2020-22", "2015-22 all", "Recent pivots Sep-Dec 2026 (discovery)", "Owner levels 8-11 Dec 2026"]:
            for r in dc[(dc.period == p) & (dc.slippage == slip)].itertuples():
                L.append(f"| {p} | {r.block_minutes} | {r.trades_base} -> {r.trades_filter} | {r.removed_losers} / {r.loss_avoided:.1f} | {r.removed_winners} / {r.profit_missed:.1f} | "
                         f"{r.added} ({r.added_net:+.1f}) | {r.net_base:+.1f} | {r.net_filter:+.1f} | {r.change:+.1f} ({r.change_ci_lo:+.1f} to {r.change_ci_hi:+.1f}) | {r.dd_base:.1f} -> {r.dd_filter:.1f} |")
        L.append("")
    L += ["### BUY vs SELL (signals removed by the filter, slippage 0.12)", "", "| Period | Block min | Removed BUY (net $) | Removed SELL (net $) | BUY net base -> filter | SELL net base -> filter |", "|---|---|---|---|---|---|"]
    for r in dc[(dc.slippage == 0.12) & dc.period.isin(["DEV 2015-19", "OOS 2020-22", "2015-22 all", "Recent pivots Sep-Dec 2026 (discovery)"])].itertuples():
        L.append(f"| {r.period} | {r.block_minutes} | {r.removed_buy} ({r.removed_buy_net:+.1f}) | {r.removed_sell} ({r.removed_sell_net:+.1f}) | {r.buy_net_base:+.1f} -> {r.buy_net_filter:+.1f} | {r.sell_net_base:+.1f} -> {r.sell_net_filter:+.1f} |")
    L += ["", "Note: a removed BUY is a BUY blocked by a fresh DOWN break; a removed SELL is a SELL blocked by a fresh UP break.", ""]
    # ---------- verdict
    def ok_e(p):
        a, u, d = E[p]
        return u["ci_lo"] > 0.5 and d["ci_lo"] > 0.5
    def bad_e(p):
        a, u, d = E[p]
        return u["ci_hi"] <= 0.5 or d["ci_hi"] <= 0.5
    ch = {(p, s): dc[(dc.period == p) & (dc.block_minutes == 60) & (dc.slippage == s)].iloc[0] for p in ("DEV 2015-19", "OOS 2020-22", "2015-22 all") for s in (0.12, 0.30)}
    e_holds = ok_e("DEV 2015-19") and ok_e("OOS 2020-22")
    pos_all = all(ch[(p, s)].change > 0 for p in ("DEV 2015-19", "OOS 2020-22") for s in (0.12, 0.30))
    ci_ok = all(ch[("2015-22 all", s)].change_ci_lo > 0 for s in (0.12, 0.30))
    sides = ch[("2015-22 all", 0.12)].removed_buy_net < 0 and ch[("2015-22 all", 0.12)].removed_sell_net < 0
    neg_both = all(ch[(p, s)].change <= 0 for p in ("DEV 2015-19", "OOS 2020-22") for s in (0.12, 0.30))
    verdict = "PASS" if (e_holds and pos_all and ci_ok and sides) else "FAIL" if (bad_e("DEV 2015-19") or bad_e("OOS 2020-22") or neg_both) else "INCONCLUSIVE"
    L += ["## Verdict (rules in methodology.md section 6)", "",
          f"- Event part E (CI lower bound > 50% for up and down, DEV and OOS): {'holds' if e_holds else 'does NOT hold'}.",
          f"- 60-min filter change > 0 in DEV and OOS at both slippages: {'yes' if pos_all else 'no'} "
          f"(DEV {ch[('DEV 2015-19', 0.12)].change:+.1f} / {ch[('DEV 2015-19', 0.30)].change:+.1f}, OOS {ch[('OOS 2020-22', 0.12)].change:+.1f} / {ch[('OOS 2020-22', 0.30)].change:+.1f}).",
          f"- 2015-22 change CI above 0 at both slippages: {'yes' if ci_ok else 'no'} (0.12: {ch[('2015-22 all', 0.12)].change_ci_lo:+.1f} to {ch[('2015-22 all', 0.12)].change_ci_hi:+.1f}; 0.30: {ch[('2015-22 all', 0.30)].change_ci_lo:+.1f} to {ch[('2015-22 all', 0.30)].change_ci_hi:+.1f}).",
          f"- Removed BUY and removed SELL both net losers over 2015-22: {'yes' if sides else 'no'} (BUY {ch[('2015-22 all', 0.12)].removed_buy_net:+.1f}, SELL {ch[('2015-22 all', 0.12)].removed_sell_net:+.1f}).",
          "", f"**VERDICT: {verdict}**", ""]
    (OUT / "REPORT.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    json.dump(dict(verdict=verdict), open(OUT / "verdict.json", "w"))
    print("\n".join(L))


def grp_table(ev, col, labels):
    L = [f"| {col} | " + " | ".join(f"{p}" for p in ("DEV 2015-19", "OOS 2020-22", "Recent XM Sep-Dec 2026")) + " |", "|---|---|---|---|"]
    for lab in labels:
        cells = []
        for p in ("DEV 2015-19", "OOS 2020-22", "Recent XM Sep-Dec 2026"):
            x = ev[(ev.period == p) & (ev[col].astype(str) == lab)]
            r = rate(x)
            cells.append(f"{fmt_rate(r)}, n={r['cont'] + r['rev']}")
        L.append(f"| {lab} | " + " | ".join(cells) + " |")
    return L + [""]


if __name__ == "__main__":
    main()
