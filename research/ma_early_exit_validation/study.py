"""reports/ma_early_exit_validation/methodology.md. READ-ONLY (reads MT5 ticks/candles and the ledger; writes only reports/ma_early_exit_validation/).
python study.py            -> everything (about 20-40 minutes, low priority)
"""
import sqlite3
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "dashboard_web"), str(ROOT / "research" / "ma_early_protection")]
import core  # noqa: E402
import MetaTrader5 as mt5  # noqa: E402
from core import COSTS, INITIAL, sim_m1  # noqa: E402
from extras import DEMO_SYMBOL, DEMO_TERMINAL  # noqa: E402
from gold_unified.lock import FileLock  # noqa: E402
from ma_demo import rules, sr  # noqa: E402

core.lower_priority()
OUT = ROOT / "reports" / "ma_early_exit_validation"
OUT.mkdir(parents=True, exist_ok=True)
SYM = DEMO_SYMBOL["GOLD"]
RULES = {"A": (3, 1, 2.0), "B": (3, 2, 2.0), "C": (3, 1, 1.5), "D": (3, 2, 1.5), "E": (4, 1, 2.0), "F": (4, 2, 2.0), "G": (5, 1, 2.0), "H": (5, 2, 2.0)}
TIMEX = {"T3/+1": (3, 1), "T3/+2": (3, 2), "T4/+1": (4, 1), "T4/+2": (4, 2), "T5/+1": (5, 1), "T5/+2": (5, 2)}
SLIP, DELAY = 0.12, 10
PERIODS = {"DEV": ("2026-08-26", "2026-10-10"), "OOS": ("2026-10-11", "2026-11-29")}
CHAIN = {}                                                                     # filled below


def session(h):
    return "Asia" if h < 9 else "London" if h < 16 else "NewYork"


# ------------------------------------------------------------------ rule evaluation on one trade
def evaluate(t, fl, sp, t_end, sl_dist, Tm, M, X, slip=SLIP, delay=DELAY, immediate=False):
    """t seconds from entry, fl executable profit, sp spread at each tick; ticks up to and incl. the baseline end tick. Returns None or (result, exit_second, spread_at_exit)."""
    if (not immediate and sl_dist <= X + 1e-9) or len(t) < 3:
        return None
    te = Tm * 60 + delay
    i = int(np.searchsorted(t, te, side="left"))
    if i >= len(t) - 1 or t[i] >= t_end:
        return None
    mfe = float(fl[:i].max()) if i > 0 else -1e9
    if mfe >= M:
        return None
    if immediate or fl[i] <= -X:
        return float(fl[i]) - slip, float(t[i]), float(sp[i])
    j = np.flatnonzero(fl[i + 1:-1] <= -X)
    if len(j):
        j = i + 1 + int(j[0])
        return float(fl[j]) - slip, float(t[j]), float(sp[j])
    return None


def all_rules(t, fl, sp, t_end, sl_dist):
    out = {}
    for name, (Tm, M, X) in RULES.items():
        out[("armed", name, "base")] = evaluate(t, fl, sp, t_end, sl_dist, Tm, M, X)
        out[("armed", name, "slip30")] = evaluate(t, fl, sp, t_end, sl_dist, Tm, M, X, slip=0.30)
        out[("armed", name, "delay40")] = evaluate(t, fl, sp, t_end, sl_dist, Tm, M, X, delay=40)
    for name, (Tm, M) in TIMEX.items():
        out[("time", name, "base")] = evaluate(t, fl, sp, t_end, sl_dist, Tm, M, 0.0, immediate=True)
    return out


# ------------------------------------------------------------------ dataset 1: the real ledger week
def real_week():
    with FileLock(ROOT / "work" / "mt5.lock", wait_s=60, ttl_s=200):
        assert mt5.initialize(path=DEMO_TERMINAL, timeout=15000), mt5.last_error()
        try:
            tk = mt5.copy_ticks_range(SYM, datetime(2026, 11, 29, tzinfo=timezone.utc), datetime.now(timezone.utc) + timedelta(hours=4), mt5.COPY_TICKS_ALL)
        finally:
            mt5.shutdown()
    tk = pd.DataFrame(tk)
    tk = tk[(tk.bid > 0) & (tk.ask > 0)].reset_index(drop=True)
    TMS, BID, ASK = tk.time_msc.to_numpy(np.int64), tk.bid.to_numpy(float), tk.ask.to_numpy(float)
    db = sqlite3.connect(f"file:{(ROOT / 'data' / 'ma_demo_ledger.db').as_posix()}?mode=ro", uri=True)
    T = pd.read_sql("select ticket,direction,open_time,open_price,sl_initial,close_time,exit_reason,net_pnl from trades where strategy like 'MA_M1%' and status='CLOSED' and open_time>='2026-11-30' and open_time<'2026-12-07 04:00' order by open_time", db)
    db.close()
    assert len(T) == 72, len(T)
    T["open_utc"] = pd.to_datetime(T.open_time, utc=True).dt.tz_convert(None)
    T["close_utc"] = pd.to_datetime(T.close_time, utc=True).dt.tz_convert(None)
    T["initial"] = T.exit_reason.str.contains("initial stop", case=False)
    ms = lambda ts: int(pd.Timestamp(ts).value // 1_000_000)
    H = 2
    rows = []
    for _, r in T.iterrows():
        d = float(r.direction)
        s = np.searchsorted(TMS, ms(r.open_utc) + H * 3600_000)
        e = np.searchsorted(TMS, ms(r.close_utc) + H * 3600_000)
        px = BID[s:e + 1] if d > 0 else ASK[s:e + 1]
        sp = (ASK - BID)[s:e + 1]
        fl = d * (px - r.open_price)
        sl = abs(r.open_price - r.sl_initial)
        if r.initial:
            thr = np.flatnonzero(fl <= -sl)
            if len(thr):
                k = int(thr[0]); fl, sp = fl[: k + 1], sp[: k + 1]; e = s + k
        t = (TMS[s: s + len(fl)] - TMS[s]) / 1000.0
        res = all_rules(t, fl, sp, t[-1], sl)
        hour = int((r.open_utc + timedelta(hours=H)).hour)
        rows.append(dict(dataset="REAL", id=int(r.ticket), entry=r.open_utc + timedelta(hours=H), side="BUY" if d > 0 else "SELL", session=session(hour), month="2026-11/12", base=float(r.net_pnl), base_exit="initial stop" if r.initial else str(r.exit_reason)[:30],
                         mfe=float(fl.max()), res=res))
    return rows


# ------------------------------------------------------------------ datasets 2 and 3: candle-simulated baseline, real tick decisions
def candles():
    parts = []
    start = datetime(2026, 1, 15, tzinfo=timezone.utc)
    while start < datetime(2026, 12, 1, tzinfo=timezone.utc):
        end = min(start + timedelta(days=20), datetime(2026, 12, 1, tzinfo=timezone.utc))
        with FileLock(ROOT / "work" / "mt5.lock", wait_s=60, ttl_s=200):
            assert mt5.initialize(path=DEMO_TERMINAL, timeout=15000), mt5.last_error()
            try:
                r = mt5.copy_rates_range(SYM, mt5.TIMEFRAME_M1, start, end)
            finally:
                mt5.shutdown()
        if r is not None and len(r):
            parts.append(pd.DataFrame(r))
        start = end
    d = pd.concat(parts).drop_duplicates("time").sort_values("time").rename(columns={"tick_volume": "volume"})
    d["time"] = pd.to_datetime(d["time"], unit="s")
    return d[["time", "open", "high", "low", "close", "volume"]].reset_index(drop=True)


def replay_entries(d):
    c = d.close.astype(float)
    e9, e21, cross = rules.averages(d, 9, 21)
    atr = sr.m1_atr(d)
    path = c.diff().abs().rolling(20).sum()
    vol = d.volume.astype(float)
    cross = np.asarray(cross).copy(); cross[:3000] = 0
    a = dict(time=d.time.to_numpy(), o=d.open.to_numpy(float), h=d.high.to_numpy(float), l=d.low.to_numpy(float), c=c.to_numpy(float), e9=e9.to_numpy(), e21=e21.to_numpy(), atr=atr.to_numpy(),
             er=np.nan_to_num(((c - c.shift(20)) / path.where(path > sr.TOL)).to_numpy()), atrmed=np.nan_to_num(atr.rolling(240).median().to_numpy(), nan=np.inf),
             loud=(vol >= vol.rolling(20, min_periods=1).mean()).to_numpy(), cross=cross)
    k = np.flatnonzero(a["cross"])
    keep = np.zeros(len(k), bool)
    for lo, hi in PERIODS.values():
        keep |= (a["time"][k] >= np.datetime64(lo)) & (a["time"][k] < np.datetime64(hi) + np.timedelta64(1, "D"))
    k = k[keep & (k + core.HOLD1 + 3 < len(a["c"]))]
    ent = dict(i=k, s=a["cross"][k].astype(float), unit=np.ones(len(k)), t=a["time"][k + 1])
    P = dict(m1=a)
    r = sim_m1(P, ent, dict(kind="base"), COSTS["base"], "delayed")
    return a, ent, r


def fetch_day(day, tries=3):
    """server-clock day as 'UTC-labelled' datetimes (the python API treats the broker clock as UTC)."""
    a = datetime.combine(day, datetime.min.time(), tzinfo=timezone.utc) - timedelta(hours=1)
    b = a + timedelta(hours=27 + 2)
    for _ in range(tries):
        with FileLock(ROOT / "work" / "mt5.lock", wait_s=120, ttl_s=200):
            ok = mt5.initialize(path=DEMO_TERMINAL, timeout=15000)
            if not ok:
                time.sleep(3); continue
            try:
                t = mt5.copy_ticks_range(SYM, a, b, mt5.COPY_TICKS_ALL)
            finally:
                mt5.shutdown()
        if t is not None and len(t):
            x = pd.DataFrame(t)
            x = x[(x.bid > 0) & (x.ask > 0)]
            return x.time_msc.to_numpy(np.int64), x.bid.to_numpy(float), x.ask.to_numpy(float)
        time.sleep(2)
    return None


def replay_dataset(a, ent, r, limit=None):
    rows = []
    n = len(ent["i"])
    j = ent["i"] + 1
    s = ent["s"]
    sp0, slip_in = COSTS["base"]["spread"], COSTS["base"]["slip_in"]
    entry_sim = a["o"][j] + np.where(s > 0, sp0, 0.0) + s * slip_in
    t_entry = ent["t"]                                                           # server clock, numpy datetime64[ns]
    day = t_entry.astype("datetime64[D]")
    days = np.unique(day)
    days = days if limit is None else days[:: max(len(days) // limit, 1)][:limit]
    done = 0
    t0 = time.time()
    for dd in days:
        idx = np.flatnonzero(day == dd)
        got = fetch_day(pd.Timestamp(dd).date())
        if got is None:
            continue
        TMS, BID, ASK = got
        for q in idx:
            d = s[q]
            ms0 = int(t_entry[q].astype("datetime64[ms]").astype(np.int64))
            i0 = np.searchsorted(TMS, ms0)
            if i0 >= len(TMS):
                continue
            exit_time = int(a["time"][r["exit_k"][q]].astype("datetime64[ms]").astype(np.int64))
            how = int(r["how"][q])
            if how in (INITIAL, core.BASE, core.EARLY, core.ATRSTOP):             # stopped inside candle exit_k: the whole candle is still possible
                exit_time += 60_000
            i1 = np.searchsorted(TMS, max(exit_time, ms0 + 1000), side="left")
            i1 = min(max(i1, i0 + 3), len(TMS) - 1)
            px = BID[i0:i1 + 1] if d > 0 else ASK[i0:i1 + 1]
            fl = d * (px - entry_sim[q])
            sp = (ASK - BID)[i0:i1 + 1]
            if how == INITIAL:
                thr = np.flatnonzero(fl <= -6.0)
                if len(thr):
                    kk = int(thr[0]); fl, sp = fl[: kk + 1], sp[: kk + 1]; i1 = i0 + kk
            t = (TMS[i0:i0 + len(fl)] - TMS[i0]) / 1000.0
            res = all_rules(t, fl, sp, t[-1], 6.0)
            hr = int(pd.Timestamp(t_entry[q]).hour)
            rows.append(dict(dataset="DEV" if pd.Timestamp(t_entry[q]) < pd.Timestamp("2026-10-11") else "OOS", id=int(j[q]), entry=pd.Timestamp(t_entry[q]), side="BUY" if d > 0 else "SELL", session=session(hr),
                             month=str(pd.Timestamp(t_entry[q]))[:7], base=float(r["net"][q]), base_exit={0: "initial stop", 2: "bot trailing/lock", 4: "target", 5: "market exit"}.get(how % 10, "other"), mfe=float(fl.max()), res=res))
        done += 1
        if done % 10 == 0:
            print(f"replay day {done}/{len(days)} ({time.time() - t0:.0f}s) trades so far {len(rows)}", flush=True)
    return rows


# ------------------------------------------------------------------ metrics
def metr(base, res, flag, spreads=None, big=-5.0):
    x = np.where(flag, res, base)
    pos, neg = x[x > 0].sum(), -x[x <= 0].sum()
    pb, nb = base[base > 0].sum(), -base[base <= 0].sum()
    c, cb = np.cumsum(x), np.cumsum(base)
    d = x - base
    cut = flag & (base > 0) & (d < 0)
    saved = flag & (base <= 0) & (d > 0)
    return dict(trades=len(x), early=int(flag.sum()), losses_avoided=int(saved.sum()), loss_dollars_avoided=float(d[saved].sum()), winners_wrongly_exited=int(cut.sum()), winners_actual=float(base[cut].sum()),
                winners_hypothetical=float(x[cut].sum()), net=float(x.sum()), base_net=float(base.sum()), gain=float(d.sum()), per_trade=float(x.mean()), base_per_trade=float(base.mean()),
                win=float((x > 0).mean() * 100), base_win=float((base > 0).mean() * 100), avg_win=float(x[x > 0].mean()) if (x > 0).any() else 0.0, avg_loss=float(x[x <= 0].mean()) if (x <= 0).any() else 0.0,
                base_avg_loss=float(base[base <= 0].mean()) if (base <= 0).any() else 0.0, pf=float(pos / neg) if neg > 0 else np.inf, base_pf=float(pb / nb) if nb > 0 else np.inf,
                dd=float((np.maximum.accumulate(c) - c).max()), base_dd=float((np.maximum.accumulate(cb) - cb).max()), largest_winner_missed=float(base[cut].max()) if cut.any() else 0.0,
                big_losses=int((x <= big).sum()), base_big_losses=int((base <= big).sum()), slip_cost=float(SLIP * flag.sum()), spread_cost=float(np.nansum(spreads[flag])) if spreads is not None else 0.0)


def boot_gain(d, days, draws=3000, seed=11):
    ud, inv = np.unique(days, return_inverse=True)
    s, c = np.bincount(inv, d), np.bincount(inv)
    rng = np.random.default_rng(seed)
    pick = rng.integers(0, len(ud), (draws, len(ud)))
    m = s[pick].sum(1) / c[pick].sum(1)
    return float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))


def frame(rows, key):
    base = np.array([r["base"] for r in rows])
    flag = np.array([r["res"].get(key) is not None for r in rows])
    res = np.array([r["res"][key][0] if r["res"].get(key) is not None else np.nan for r in rows])
    when = np.array([r["res"][key][1] if r["res"].get(key) is not None else np.nan for r in rows])
    spr = np.array([r["res"][key][2] if r["res"].get(key) is not None else np.nan for r in rows])
    return base, res, flag, when, spr


def main():
    t0 = time.time()
    real = real_week()
    print("real week done", len(real), flush=True)
    d = candles()
    a, ent, r = replay_entries(d)
    print("replay entries", len(ent["i"]), flush=True)
    rep = replay_dataset(a, ent, r)
    print("replay evaluated", len(rep), f"{time.time() - t0:.0f}s", flush=True)
    D = {"REAL": real, "DEV": [x for x in rep if x["dataset"] == "DEV"], "OOS": [x for x in rep if x["dataset"] == "OOS"]}
    for k, v in D.items():
        v.sort(key=lambda x: x["entry"])
    # ---- summary
    S, comp, missed, saved_rows = [], [], [], []
    keys = [("armed", n, "base") for n in RULES] + [("time", n, "base") for n in TIMEX]
    for ds, rows in D.items():
        base0 = np.array([x["base"] for x in rows])
        days = np.array([np.datetime64(x["entry"], "D") for x in rows])
        big_i = int(np.argmax(base0))
        for key in keys + [("armed", n, "slip30") for n in RULES] + [("armed", n, "delay40") for n in RULES]:
            base, res, flag, when, spr = frame(rows, key)
            m = metr(base, res, flag, spr)
            lo, hi = boot_gain(np.where(flag, res, base) - base, days)
            keep = np.arange(len(rows)) != big_i
            mx = metr(base[keep], res[keep], flag[keep], spr[keep])
            row = dict(dataset=ds, variant=key[0], rule=key[1], setting=key[2], **m, gain_ci_lo_per_trade=lo, gain_ci_hi_per_trade=hi, gain_excl_largest_winner=mx["gain"], per_trade_excl_largest_winner=mx["per_trade"])
            for side in ("BUY", "SELL"):
                sel = np.array([x["side"] == side for x in rows])
                row[f"gain_{side}"] = float((np.where(flag, res, base) - base)[sel].sum()); row[f"n_{side}"] = int(sel.sum())
            for ses in ("Asia", "London", "NewYork"):
                sel = np.array([x["session"] == ses for x in rows])
                row[f"gain_{ses}"] = float((np.where(flag, res, base) - base)[sel].sum()); row[f"n_{ses}"] = int(sel.sum())
            S.append(row)
            if key[2] == "base":
                for q, x in enumerate(rows):
                    if flag[q]:
                        rec = dict(dataset=ds, variant=key[0], rule=key[1], id=x["id"], entry=x["entry"], side=x["side"], session=x["session"], actual_result=x["base"], actual_exit=x["base_exit"], hypothetical_result=res[q],
                                   difference=res[q] - x["base"], early_exit_after_sec=when[q], best_profit_before=x["mfe"])
                        (missed if x["base"] > 0 else saved_rows).append(rec) if (x["base"] > 0 or res[q] > x["base"]) else None
                    if ds == "REAL":
                        comp.append(dict(dataset=ds, variant=key[0], rule=key[1], id=x["id"], entry=x["entry"], side=x["side"], actual_result=x["base"], actual_exit=x["base_exit"], early_exit=bool(flag[q]),
                                         hypothetical_result=res[q] if flag[q] else x["base"], difference=(res[q] - x["base"]) if flag[q] else 0.0, early_exit_after_sec=when[q]))
    S = pd.DataFrame(S)
    S.to_csv(OUT / "summary.csv", index=False)
    pd.DataFrame(comp).to_csv(OUT / "comparison.csv", index=False)
    pd.DataFrame(missed).to_csv(OUT / "missed_winners.csv", index=False)
    pd.DataFrame(saved_rows).to_csv(OUT / "saved_losses.csv", index=False)
    # month table for the replays
    month = []
    for ds in ("DEV", "OOS"):
        for key in keys:
            if key[0] != "armed":
                continue
            base, res, flag, when, spr = frame(D[ds], key)
            mm = np.array([x["month"] for x in D[ds]])
            for mo in np.unique(mm):
                sel = mm == mo
                month.append(dict(dataset=ds, rule=key[1], month=mo, trades=int(sel.sum()), early=int(flag[sel].sum()), gain=float((np.where(flag, res, base) - base)[sel].sum()), base_net=float(base[sel].sum())))
    pd.DataFrame(month).to_csv(OUT / "by_month.csv", index=False)
    write_report(D, S, pd.DataFrame(month))
    print("done", f"{time.time() - t0:.0f}s", flush=True)


def verdicts(S):
    out = {}
    g = lambda ds, rule, setting="base", variant="armed": S[(S.dataset == ds) & (S.rule == rule) & (S.setting == setting) & (S.variant == variant)].iloc[0]
    for rule in RULES:
        rl, dv, oo = g("REAL", rule), g("DEV", rule), g("OOS", rule)
        c = {"1 real week gain > 0": rl.gain > 0, "2 DEV gain > 0": dv.gain > 0, "3 OOS gain > 0": oo.gain > 0, "4 OOS 95% range above 0": oo.gain_ci_lo_per_trade > 0, "5 OOS profit factor above baseline": oo.pf > oo.base_pf,
             "6 OOS max drawdown not worse": oo.dd <= oo.base_dd + 1e-9, "7 OOS large losses not higher": oo.big_losses <= oo.base_big_losses, "8 OOS gain > 0 with slippage 0.30": g("OOS", rule, "slip30").gain > 0,
             "9 OOS gain > 0 with bot 40 s late": g("OOS", rule, "delay40").gain > 0, "10 real week gain > 0 without its largest winner": rl.gain_excl_largest_winner > 0, "11 OOS BUY and SELL both > 0": oo.gain_BUY > 0 and oo.gain_SELL > 0}
        out[rule] = (("FAIL" if oo.gain <= 0 else "PASS" if all(c.values()) else "INCONCLUSIVE"), c)
    return out


def write_report(D, S, M):
    V = verdicts(S)
    f = lambda v, p=1: f"{v:+.{p}f}"
    L = ["# MA 1m early loss exit: historical validation on real MT5 ticks (read-only)", "",
         "Method and the verdict rule were written before the run: `methodology.md` (same folder). Code: `research/ma_early_exit_validation/study.py`. **Nothing in the bot, configuration, strategy parameters, approval files, live folder or any order was modified, placed or generated, and nothing was committed.**", "",
         "Datasets: **REAL** = the 72 real ledger trades (30 Nov - 7 Dec). **DEV** = replay 26 Aug - 10 Oct 2026. **OOS** = replay 11 Oct - 29 Nov 2026, untouched until this run. Replays: every EMA 9/21 cross judged alone, baseline from the candle simulator of the bot rules, early rule decided on real ticks.", "",
         "Trades per dataset: " + ", ".join(f"{k} {len(v)}" for k, v in D.items()) + ".", "",
         "## 1. Verdict per rule (primary reading: armed stop at the exit level)", "", "| rule | wait | not moved more than | exit | REAL week gain | DEV gain | OOS gain | OOS gain per trade (95% range) | verdict |", "|---|---|---|---|---|---|---|---|---|"]
    g = lambda ds, rule, setting="base", variant="armed": S[(S.dataset == ds) & (S.rule == rule) & (S.setting == setting) & (S.variant == variant)].iloc[0]
    for rule, (Tm, M_, X) in RULES.items():
        oo = g("OOS", rule)
        L.append(f"| {rule} | {Tm} min | +${M_} | -${X:g} | {f(g('REAL', rule).gain)} | {f(g('DEV', rule).gain)} | {f(oo.gain)} | {f(oo.per_trade - oo.base_per_trade, 3)} ({f(oo.gain_ci_lo_per_trade, 3)} .. {f(oo.gain_ci_hi_per_trade, 3)}) | **{V[rule][0]}** |")
    L += ["", "Gain = result with the rule minus the baseline result, summed over the trades of the dataset, $ at 0.01 lot.", "", "Checks behind each verdict (yes/NO):", "", "| rule | " + " | ".join(c.split(" ", 1)[0] for c in next(iter(V.values()))[1]) + " |", "|---|" + "---|" * 11]
    for rule, (v, c) in V.items():
        L.append(f"| {rule} | " + " | ".join("yes" if x else "NO" for x in c.values()) + " |")
    L += ["", "Key: " + "; ".join(next(iter(V.values()))[1].keys()), ""]
    L += ["## 2. Metrics per rule and dataset (primary reading, base costs)", ""]
    for ds in ("REAL", "DEV", "OOS"):
        L += [f"### {ds} ({len(D[ds])} trades)", "", "| rule | early exits | stop-losses avoided | $ avoided | winners wrongly exited | their actual -> hypothetical $ | largest winner missed | baseline net | net with rule | per trade (base -> rule) | win % | avg winner | avg loser (base -> rule) | PF (base -> rule) | max DD (base -> rule) | losses <= -5 (base -> rule) | slippage $ | spread paid at exits $ |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for rule in RULES:
            m = g(ds, rule)
            L.append(f"| {rule} | {m.early} | {m.losses_avoided} | {f(m.loss_dollars_avoided)} | {m.winners_wrongly_exited} | {m.winners_actual:+.1f} -> {m.winners_hypothetical:+.1f} | {m.largest_winner_missed:.2f} | {m.base_net:+.1f} | {m.net:+.1f} | {m.base_per_trade:+.3f} -> {m.per_trade:+.3f} | {m.base_win:.1f} -> {m.win:.1f} | {m.avg_win:.2f} | {m.base_avg_loss:.2f} -> {m.avg_loss:.2f} | {m.base_pf:.2f} -> {m.pf:.2f} | {m.base_dd:.0f} -> {m.dd:.0f} | {m.base_big_losses} -> {m.big_losses} | {m.slip_cost:.1f} | {m.spread_cost:.1f} |")
        L.append("")
    L += ["## 3. Does one trade dominate? (REAL week, gain with and without its largest winner)", "", "| rule | gain | gain without the largest baseline winner |", "|---|---|---|"]
    for rule in RULES:
        m = g("REAL", rule)
        L.append(f"| {rule} | {f(m.gain)} | {f(m.gain_excl_largest_winner)} |")
    L += ["", "## 4. Small-profit objective: consistency, direction, session, month (OOS, primary reading)", ""]
    L += ["| rule | BUY gain (n) | SELL gain (n) | Asia gain | London gain | New York gain |", "|---|---|---|---|---|---|"]
    for rule in RULES:
        m = g("OOS", rule)
        L.append(f"| {rule} | {f(m.gain_BUY)} ({m.n_BUY}) | {f(m.gain_SELL)} ({m.n_SELL}) | {f(m.gain_Asia)} ({m.n_Asia}) | {f(m.gain_London)} ({m.n_London}) | {f(m.gain_NewYork)} ({m.n_NewYork}) |")
    L += ["", "Same for DEV:", "", "| rule | BUY gain | SELL gain | Asia | London | New York |", "|---|---|---|---|---|---|"]
    for rule in RULES:
        m = g("DEV", rule)
        L.append(f"| {rule} | {f(m.gain_BUY)} | {f(m.gain_SELL)} | {f(m.gain_Asia)} | {f(m.gain_London)} | {f(m.gain_NewYork)} |")
    L += ["", "Gain by month (replays), rule A / C / E / G (the +$1 rules):", "", "| dataset | month | trades | baseline net | gain A | gain C | gain E | gain G |", "|---|---|---|---|---|---|---|---|"]
    for ds in ("DEV", "OOS"):
        for mo in sorted(M[M.dataset == ds].month.unique()):
            sub = M[(M.dataset == ds) & (M.month == mo)].set_index("rule")
            L.append(f"| {ds} | {mo} | {int(sub.trades.iloc[0])} | {sub.base_net.iloc[0]:+.0f} | {sub.loc['A'].gain:+.1f} | {sub.loc['C'].gain:+.1f} | {sub.loc['E'].gain:+.1f} | {sub.loc['G'].gain:+.1f} |")
    L += ["", "## 5. Secondary reading: close at market at the decision time if the movement was not reached (exit level ignored)", "",
          "| wait / movement | REAL gain | DEV gain | OOS gain | OOS early exits | OOS winners wrongly exited |", "|---|---|---|---|---|---|"]
    for name in TIMEX:
        a, b, c = g("REAL", name, variant="time"), g("DEV", name, variant="time"), g("OOS", name, variant="time")
        L.append(f"| {name} | {f(a.gain)} | {f(b.gain)} | {f(c.gain)} | {c.early} | {c.winners_wrongly_exited} |")
    ov = [v[0] for v in V.values()]
    overall = "PASS" if "PASS" in ov else "FAIL" if all(x == "FAIL" for x in ov) else "INCONCLUSIVE"
    L += ["", "## 6. Final decision", "", f"Rule verdicts: " + ", ".join(f"{k}={v[0]}" for k, v in V.items()) + f".  **Overall: {overall}.**", "",
          "- PASS would only mean 'suitable for further shadow testing'. No live deployment is recommended from this study.",
          "- Read the checks table: a rule that gains in the real week but not in the untouched OOS replay is INCONCLUSIVE/FAIL, whatever its total.", "",
          "## 7. Files", "", "`summary.csv` (every metric, every dataset, rule and cost setting), `comparison.csv` (trade-by-trade, real week, every rule), `missed_winners.csv`, `saved_losses.csv` (all datasets), `by_month.csv`, `methodology.md`.", "",
          "## 8. Limits (details in methodology.md)", "",
          "- The REAL week is exact (real fills and ticks) but only 72 trades and the rules were seen on it before. DEV/OOS use a candle-simulated baseline; only the early-exit decision uses real ticks, so baseline and rule share one entry price model, not the broker's actual fills.",
          "- Every cross is judged alone. The live bot takes fewer trades and an earlier exit would also free it to take later entries; that is not simulated.",
          "- Slippage 0.12 (0.30 / bot 40 s late shown) and zero commission are assumptions; the broker's real stop fills in fast ticks may differ.",
          "- Tick data covers 2026 only (2015-2022 has no ticks), so there is no multi-year test.",
          "- Per-month results show whether the effect is stable; a handful of volatile days can still dominate."]
    (OUT / "REPORT.md").write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
