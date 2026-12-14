"""MA 1m / MA 1m scalp: new entry check vs current rules, last 10 days. PLAN.md (written before any result). READ-ONLY: reads MT5 candles and ticks of the demo terminal; writes only reports/ma_entry_check_10d/ and a tick cache in work/."""
import ctypes
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / "work" / "ma_scalp"                                                      # the work copy holds the new check (ma_demo/sr.py)
sys.path[:0] = [str(WORK), str(ROOT), str(ROOT / "dashboard_web")]
from ma_demo import rules, sr  # noqa: E402

try:
    ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)      # below normal: the live bot ticks every minute
except Exception:
    pass
OUT = ROOT / "reports" / "ma_entry_check_10d"
OUT.mkdir(parents=True, exist_ok=True)
CACHE_T, CACHE_C = ROOT / "work" / "ma_entry_check_ticks.parquet", ROOT / "work" / "ma_entry_check_candles.parquet"
DAYS, DELAY, CAP = 10, 10.0, 40

# ------------------------------------------------------------------ data
if CACHE_T.exists() and CACHE_C.exists():
    tk, d = pd.read_parquet(CACHE_T), pd.read_parquet(CACHE_C)
else:
    import MetaTrader5 as mt5
    from extras import DEMO_SYMBOL, DEMO_TERMINAL
    from gold_unified.lock import FileLock
    SYM = DEMO_SYMBOL["GOLD"]
    with FileLock(ROOT / "work" / "mt5.lock", wait_s=30, ttl_s=900):
        assert mt5.initialize(path=DEMO_TERMINAL, timeout=15000), mt5.last_error()
        try:
            d = pd.DataFrame(mt5.copy_rates_from_pos(SYM, mt5.TIMEFRAME_M1, 1, 20000))
            last = int(d.time.iloc[-1]) + 60
            first = last - DAYS * 86400
            parts = []
            for s in range(first - 3600, last, 86400 // 2):                                # 12-hour chunks
                t = mt5.copy_ticks_range(SYM, datetime.fromtimestamp(s, tz=timezone.utc), datetime.fromtimestamp(min(s + 86400 // 2, last + 4000), tz=timezone.utc), mt5.COPY_TICKS_ALL)
                if t is not None and len(t):
                    parts.append(pd.DataFrame(t)[["time_msc", "bid", "ask"]])
        finally:
            mt5.shutdown()
    tk = pd.concat(parts).drop_duplicates("time_msc", keep="last").sort_values("time_msc")
    tk = tk[(tk.bid > 0) & (tk.ask > 0)]
    tk.to_parquet(CACHE_T); d.to_parquet(CACHE_C)
T = tk.time_msc.to_numpy() / 1000.0
B, A = tk.bid.to_numpy(float), tk.ask.to_numpy(float)
tm = d.time.to_numpy(np.int64)
last, first = int(tm[-1]) + 60, int(tm[-1]) + 60 - DAYS * 86400
dd = d[["time", "open", "high", "low", "close", "tick_volume"]].copy()
dd["volume"] = dd["tick_volume"]
dd["time"] = pd.to_datetime(dd["time"], unit="s")
dd = dd.reset_index(drop=True)
print("ticks", len(T), pd.to_datetime(T[0], unit="s"), "to", pd.to_datetime(T[-1], unit="s"), "| candles", len(dd))
e9, e21, cross = rules.averages(dd, 9, 21)
cross = np.asarray(cross)
close = dd.close.to_numpy(float)
fast, slow = dd.close.ewm(span=9, adjust=False).mean().to_numpy(), dd.close.ewm(span=21, adjust=False).mean().to_numpy()
trend_up = (fast > slow) & (close > slow)
trend_dn = (fast < slow) & (close < slow)
trend_up[:30] = trend_dn[:30] = False
m5 = dd.set_index("time").resample("5min", label="left", closed="left").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna().reset_index()
idx = [i for i in np.flatnonzero(cross) if tm[i] + 60 >= first and tm[i] + 60 <= last - 3700 and i > 300]
print("crosses", len(idx))

# ------------------------------------------------------------------ entry flags for every cross (the live code, unchanged)
flags = {}
for i in idx:
    s = int(cross[i])
    sub = dd.iloc[max(0, i - 599):i + 1]
    lows, highs = sr.levels(m5, dd.time.iat[i] + pd.Timedelta(minutes=1))
    sup, res = sr.nearest(lows, highs, float(close[i]))
    flags[i] = dict(near=sr.near_level(s, float(close[i]), sup, res), trend=sr.m1_against_trend(sub, s), pattern=sr.m1_pattern(sub, s, sup, res),
                    quiet=bool(sr.s1_quiet(sub.iloc[-25:])["block"]))
print("flags: near", sum(bool(f["near"]) for f in flags.values()), "trend", sum(bool(f["trend"]) for f in flags.values()), "pattern", sum(bool(f["pattern"]) for f in flags.values()),
      "quiet", sum(f["quiet"] for f in flags.values()))


# ------------------------------------------------------------------ one simulation per cross and bot
def closed_idx(t, c):
    while c + 1 < len(tm) and tm[c + 1] + 60 <= t:
        c += 1
    return c


def sim(i, bot, slip):
    s = int(cross[i]); tc = tm[i] + 60
    k = int(np.searchsorted(T, tc + DELAY))
    if k >= len(T) - 2:
        return None
    fill = A[k] if s > 0 else B[k]
    end = T[k] + 3600                                                                    # 60 candles
    j1 = int(np.searchsorted(T, end))
    best, ex, why, tex = fill, None, "time", end
    c = closed_idx(T[k], int(np.searchsorted(tm + 60, T[k], side="right")) - 1)
    stop_d = 2.5 if bot == "S1" else 6.0
    sl = fill - s * stop_d
    tp = fill + s * 4.0 if bot == "S1" else None
    armed, seen = False, None
    for j in range(k + 1, min(j1 + 1, len(T))):
        px = B[j] if s > 0 else A[j]
        t = T[j]
        c = closed_idx(t, c)
        if s * (px - sl) <= 0:
            gap = s * (px - sl) < -0.05
            ex, tex = (px if gap else sl) - s * slip, t
            why = "stop" if s * (sl - fill) < 0 else "trail stop"
            break
        if tp is not None and s * (px - tp) >= 0:
            ex, why, tex = tp, "target", t
            break
        if s * (px - best) > 0:
            best = px
        gain = s * (best - fill)
        new_sl = None
        if bot == "S1":
            lock = sr.s1_lock_gain(gain)
            if lock is not None:
                if (trend_up[c] if s > 0 else trend_dn[c]):
                    lock = min(lock, sr.s1_trend_lock(gain))
                new_sl = fill + s * lock
        else:
            ladder = sr.m1_ladder_gain(gain)
            armed = gain >= sr.M1_ARM
            if ladder is not None or armed:
                lock = max(sr.M1_FIRST_LOCK if armed else -1e9, -1e9 if ladder is None else ladder)
                new_sl = fill + s * lock
                if armed:
                    if seen is None:
                        seen = c
                    elif seen != c:
                        step = sr.m1_exit_step(dd.iloc[max(0, c - 499):c + 1], s, fill, best)
                        seen = c
                        if step["exit"]:
                            ex, why, tex = px, "trend exit", t
                            break
                        if s * (step["stop"] - new_sl) > 0 and s * (px - step["stop"]) > 0:
                            new_sl = step["stop"]
        if new_sl is not None and s * (new_sl - sl) > 0.005:
            if s * (px - new_sl) <= 0:
                ex, why, tex = px, "closed at market (stop already passed)", t
                break
            sl = new_sl
        if t >= end:
            ex, why, tex = px, "time", t
            break
    if ex is None:
        px = B[min(j1, len(T) - 1)] if s > 0 else A[min(j1, len(T) - 1)]
        ex, why, tex = px, "time", end
    return dict(i=i, s=s, tfill=T[k], tex=tex, fill=fill, ex=ex, pnl=s * (ex - fill), why=why, day=pd.Timestamp(tc, unit="s").date())


SIM = {}
for slip in (0.12, 0.30):
    for bot in ("S1", "M1"):
        SIM[(bot, slip)] = {i: sim(i, bot, slip) for i in idx}
        print("simulated", bot, slip, sum(v is not None for v in SIM[(bot, slip)].values()))


# ------------------------------------------------------------------ which crosses each case takes (time order)
def select(bot, slip, case):
    out, openx, perday = [], [], {}
    for i in idx:
        r = SIM[(bot, slip)][i]
        if r is None:
            continue
        f = flags[i]
        if perday.get(r["day"], 0) >= CAP:
            continue
        live = [(x, sd) for x, sd in openx if x > r["tfill"]]
        if any(sd != r["s"] for _, sd in live):                                          # one side at a time
            continue
        if f["quiet"] and live:                                                          # quiet-market block (another trade of this strategy is open)
            continue
        if bot == "M1" and f["near"]:                                                    # MA 1m only: the 4.00 support / resistance block (live today)
            continue
        if case in ("new", "trend") and f["trend"]:
            continue
        if case in ("new", "pattern") and f["pattern"]:
            continue
        out.append(r); openx.append((r["tex"], r["s"])); perday[r["day"]] = perday.get(r["day"], 0) + 1
    return pd.DataFrame(out)


def stats(r):
    if not len(r):
        return dict(n=0, win=0, avg=0, total=0, pos=0, days=0, worst=0, dd=0, lo=0, hi=0)
    ds = r.groupby("day").pnl.sum(); eq = r.pnl.cumsum()
    v = ds.to_numpy(); pick = np.random.default_rng(7).integers(0, len(v), (4000, len(v))); bs = v[pick].sum(1)
    return dict(n=len(r), win=(r.pnl > 0).mean(), avg=r.pnl.mean(), total=r.pnl.sum(), pos=int((ds > 0).sum()), days=len(ds), worst=ds.min(), dd=float((eq.cummax() - eq).max()), lo=float(np.percentile(bs, 2.5)), hi=float(np.percentile(bs, 97.5)))


CASES = [("current", "CURRENT rules"), ("new", "NEW = current + trend check + pattern check"), ("trend", "current + trend check only"), ("pattern", "current + pattern check only")]
L = ["# MA 1m and MA 1m scalp: new entry check vs current rules, last 10 days", "", "Plan: research/ma_entry_check_10d/PLAN.md (written before any result). Read-only. Real broker ticks; nothing was changed, deployed or approved.", "",
     f"Period: {pd.to_datetime(T[0], unit='s')} to {pd.to_datetime(T[-1], unit='s')} (server clock). EMA 9/21 crosses found: {len(idx)}. Every cross is judged by the live code; both bots use today's exits in every case. 0.01 lot, $ per trade; stop-outs add slippage.", ""]
verdicts = {}
for bot, bname in (("S1", "MA 1m scalp (MA_S1)"), ("M1", "MA 1m (MA_M1)")):
    L += [f"## {bname}", ""]
    for slip in (0.12, 0.30):
        L += [f"### Slippage {slip}", "", "| Case | Trades | Win % | Avg $ | Total $ | Positive days | Worst day $ | Max drawdown $ | Total 95% range (by day) |", "|---|---|---|---|---|---|---|---|---|"]
        res = {}
        for key, name in CASES:
            r = select(bot, slip, key); res[key] = r; x = stats(r)
            L.append(f"| {name} | {x['n']} | {x['win']*100:.0f} | {x['avg']:.2f} | {x['total']:.1f} | {x['pos']}/{x['days']} | {x['worst']:.1f} | {x['dd']:.1f} | {x['lo']:.0f} to {x['hi']:.0f} |")
        cur = res["current"]
        gone = cur[[bool(flags[i]["trend"] or flags[i]["pattern"]) for i in cur.i]] if len(cur) else cur
        both = cur[[bool(flags[i]["trend"]) and bool(flags[i]["pattern"]) for i in cur.i]] if len(cur) else cur
        L += ["", f"Trades the new check would remove from the current set: {len(gone)} (of which refused by both parts: {len(both)}); their total ${gone.pnl.sum():.1f}, win rate {((gone.pnl > 0).mean()*100 if len(gone) else 0):.0f}%, average ${(gone.pnl.mean() if len(gone) else 0):.2f}.", ""]
        verdicts[(bot, slip)] = (stats(res["new"])["total"] - stats(res["current"])["total"], gone.pnl.sum() if len(gone) else 0.0)
    (d12, g12), (d30, g30) = verdicts[(bot, 0.12)], verdicts[(bot, 0.30)]
    v = "BETTER" if d12 > 0 and d30 > 0 and g12 < 0 else "WORSE" if d12 < 0 and d30 < 0 and g12 > 0 else "INCONCLUSIVE"
    L += [f"**Verdict for {bname}: {v}** (total change with the new check: {d12:+.1f} at slippage 0.12, {d30:+.1f} at 0.30; the removed trades made {g12:+.1f}).", ""]
    base = select(bot, 0.12, "current")
    L += ["How the current-rule trades ended (slippage 0.12):", "", "| Exit | Trades | Avg $ | Total $ |", "|---|---|---|---|"]
    for w, g in base.groupby("why"):
        L.append(f"| {w} | {len(g)} | {g.pnl.mean():.2f} | {g.pnl.sum():.1f} |")
    L.append("")
# every cross simulated alone (no one-side / 40-a-day rules): how many each rule refuses and what those crosses would have made
L += ["## What each rule refuses (every cross simulated on its own, slippage 0.12)", "", "| Bot | Rule | Crosses refused | Win % | Total $ | Avg $ |", "|---|---|---|---|---|---|"]
for bot, bname in (("S1", "MA 1m scalp"), ("M1", "MA 1m")):
    recs = [(i, SIM[(bot, 0.12)][i]) for i in idx if SIM[(bot, 0.12)][i] is not None]
    rows = [("all crosses", lambda f: True)] + ([("4.00 support / resistance block (live since 7 Dec)", lambda f: bool(f["near"]))] if bot == "M1" else []) + [
        ("trend check (big candle / drift)", lambda f: bool(f["trend"])), ("pattern check (hammer / W / M)", lambda f: bool(f["pattern"])), ("new check, either part", lambda f: bool(f["trend"] or f["pattern"]))]
    if bot == "M1":
        rows.append(("new check, among crosses the 4.00 block lets through", lambda f: bool((f["trend"] or f["pattern"]) and not f["near"])))
    for name, fn in rows:
        pn = np.array([r["pnl"] for i, r in recs if fn(flags[i])])
        L.append(f"| {bname} | {name} | {len(pn)} | {((pn > 0).mean()*100 if len(pn) else 0):.0f} | {pn.sum():.1f} | {(pn.mean() if len(pn) else 0):.2f} |")
L.append("")
c = sqlite3.connect(f"file:{ROOT/'data'/'ma_demo_ledger.db'}?mode=ro", uri=True)
st = str(pd.to_datetime(T[0], unit="s") - pd.Timedelta(hours=2))
real = pd.read_sql("SELECT strategy, net_pnl FROM trades WHERE status!='OPEN' AND strategy IN ('MA_M1','MA_S1') AND open_time>=?", c, params=(st,))
L += ["## For context: the real demo in the same period", ""] + [f"- {k}: {len(g)} closed trades, total ${g.net_pnl.sum():.1f}" for k, g in real.groupby("strategy")] + [
    "", "The real demo used different rules on different days (the ladder, stops and filters were changed on 3-8 Dec), so it is not the same test as the replay above.", "",
    "## Limits", "",
    "- 10 days is a small sample; read the 95% range column. Many 'trades removed' are a handful of events.",
    "- Daily loss stop, spread and price-drift checks, health checks and the broker's real stop fills are not simulated. The trend check inside the scalp exit is computed from the full candle history, not the last 100 candles.",
    "- The new check was written on 8 Dec and not tuned on this data; its numbers (1.5 x ATR, 3 x ATR, zone 3.00, ...) are the live ones. Even so, a change picked after seeing a loss is easy to fit by luck.",
    "- Stop-outs that gap through the stop are filled at the worse price here (the 7 Dec study filled them at the stop minus slippage), so the current-rule numbers are slightly lower than in that study."]
(OUT / "REPORT.md").write_text("\n".join(L), encoding="utf-8")
print("\n".join(L))
