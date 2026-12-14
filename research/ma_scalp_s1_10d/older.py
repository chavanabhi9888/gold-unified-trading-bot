"""OLDER_PLAN.md. READ-ONLY (MT5 candles/ticks only; writes reports/ma_scalp_s1_10d/OLDER_REPORT.md). Low priority, small chunks, pauses."""
import calendar, sys, time
from datetime import datetime, timezone
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "dashboard_web"), str(ROOT / "research" / "ma_early_protection")]
import core
import MetaTrader5 as mt5
from extras import DEMO_SYMBOL, DEMO_TERMINAL
from gold_unified.lock import FileLock
from ma_demo import rules
core.lower_priority()
OUT = ROOT / "reports" / "ma_scalp_s1_10d"
SYM = DEMO_SYMBOL["GOLD"]
ep = lambda y, m, d: calendar.timegm((y, m, d, 0, 0, 0))
T0, T1, DEVEND = ep(2026, 8, 27), ep(2026, 11, 27), ep(2026, 10, 11)
CH = 6 * 3600
utc = lambda s: datetime.fromtimestamp(s, tz=timezone.utc)

with FileLock(ROOT / "work" / "mt5.lock", wait_s=60, ttl_s=3000):
    assert mt5.initialize(path=DEMO_TERMINAL, timeout=20000), mt5.last_error()
    try:
        fr = []
        for s in range(ep(2026, 8, 20), T1 + 7200, 15 * 86400):
            r = mt5.copy_rates_range(SYM, mt5.TIMEFRAME_M1, utc(s), utc(min(s + 15 * 86400, T1 + 7200)))
            if r is not None and len(r):
                fr.append(pd.DataFrame(r))
            time.sleep(0.5)
        d = pd.concat(fr).drop_duplicates("time").sort_values("time").reset_index(drop=True)
        print("candles", len(d), pd.to_datetime(d.time.iloc[0], unit="s"), pd.to_datetime(d.time.iloc[-1], unit="s"), flush=True)
        dd = d[["time", "open", "high", "low", "close", "tick_volume"]].rename(columns={"tick_volume": "volume"}).copy()
        dd["time"] = pd.to_datetime(dd["time"], unit="s")
        e9, e21, cross = rules.averages(dd, 9, 21)
        cross = np.asarray(cross); tm = d.time.to_numpy(np.int64)
        atr = (dd.high - dd.low).rolling(14).mean().to_numpy(); hour = (tm // 3600) % 24
        tc_all = tm + 60
        cand = [i for i in np.flatnonzero(cross) if T0 <= tc_all[i] < T1 and i > 300]
        print("crosses", len(cand), flush=True)
        VARS = {"A 6/12": (6, 12, None), "B 6/12 hrs": (6, 12, lambda i: 8 <= hour[i] < 20), "C 6/12 ATR>=1.88": (6, 12, lambda i: atr[i] >= 1.88),
                "C2 6/12 ATR>=1.5": (6, 12, lambda i: atr[i] >= 1.5), "C3 6/12 ATR>=2.5": (6, 12, lambda i: atr[i] >= 2.5),
                "D 4/8 hrs": (4, 8, lambda i: 8 <= hour[i] < 20), "E 4/6 hrs": (4, 6, lambda i: 8 <= hour[i] < 20), "ref 6/6": (6, 6, None)}
        SL = {"base": 0.12, "slip30": 0.30}
        state = {(v, sk): dict(openx=[], perday={}, out=[]) for v in VARS for sk in SL}
        ci = 0
        for s in range(T0, T1, CH):
            todo = [i for i in cand if s <= tc_all[i] + 10 < s + CH]
            if not todo:
                continue
            tk = mt5.copy_ticks_range(SYM, utc(s), utc(s + CH + 3700), mt5.COPY_TICKS_ALL)
            time.sleep(0.4)
            if tk is None or len(tk) == 0:
                continue
            tk = pd.DataFrame(tk)[["time_msc", "bid", "ask"]]
            tk = tk[(tk.bid > 0) & (tk.ask > 0)].drop_duplicates("time_msc", keep="last").sort_values("time_msc")
            T = tk.time_msc.to_numpy() / 1000.0; B = tk.bid.to_numpy(float); A = tk.ask.to_numpy(float)
            for i in todo:
                sd = int(cross[i]); tcl = tc_all[i]
                k = int(np.searchsorted(T, tcl + 10))
                if k >= len(T) - 2 or T[k] - (tcl + 10) > 120:
                    continue
                end = T[k] + 3600
                j1 = int(np.searchsorted(T, end))
                fillp = A[k] if sd > 0 else B[k]
                px = (B if sd > 0 else A)[k + 1:j1 + 1]
                if len(px) == 0:
                    continue
                day = pd.Timestamp(T[k], unit="s").date()
                for vn, (st, tp, flt) in VARS.items():
                    if flt is not None and not flt(i):
                        continue
                    for sk, slip in SL.items():
                        S = state[(vn, sk)]
                        if S["perday"].get(day, 0) >= 40 or any(x > T[k] and o != sd for x, o in S["openx"]):
                            continue
                        rel = sd * (px - fillp)
                        hs = np.flatnonzero(rel <= -st); ht = np.flatnonzero(rel >= tp)
                        a = hs[0] if len(hs) else 10**9; b = ht[0] if len(ht) else 10**9
                        if a == 10**9 and b == 10**9:
                            pnl, tex = rel[-1], end
                        elif a <= b:
                            pnl = (-st - slip) if rel[a] < -st - 0.05 else (rel[a] - slip); tex = T[k + 1 + a]
                        else:
                            pnl, tex = tp, T[k + 1 + b]
                        S["out"].append(dict(t=pd.Timestamp(T[k], unit="s"), pnl=float(pnl)))
                        S["openx"].append((tex, sd)); S["perday"][day] = S["perday"].get(day, 0) + 1
            ci += 1
            if ci % 20 == 0:
                print("chunk", ci, pd.to_datetime(s, unit="s"), flush=True)
    finally:
        mt5.shutdown()


def boot(v, draws=4000):
    rng = np.random.default_rng(7); pick = rng.integers(0, len(v), (draws, len(v)))
    m = v[pick].mean(1); return float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))


L = ["# Older-data check: wide-stop scalp ideas (plan: OLDER_PLAN.md)", "", f"Read-only. {len(cand)} crosses 27 Aug - 26 Nov 2026. DEV = 27 Aug - 10 Oct, OOS = 11 Oct - 26 Nov. Dollars for 0.01 lot, slip 0.12 unless stated.", "",
     "| Rule | DEV trades | DEV $ | OOS trades | OOS $ | OOS win % | OOS mean $/day 95% range | OOS slip 0.30 $ | Verdict |", "|---|---|---|---|---|---|---|---|---|"]
weekly = {}
for vn in VARS:
    r = pd.DataFrame(state[(vn, "base")]["out"]); r30 = pd.DataFrame(state[(vn, "slip30")]["out"])
    if r.empty:
        L.append(f"| {vn} | 0 | | | | | | | no trades |"); continue
    ts = r.t.astype("int64") // 10**9; dev = r[ts < DEVEND]; oos = r[ts >= DEVEND]
    ds = oos.groupby(oos.t.dt.date).pnl.sum().to_numpy(); lo, hi = boot(ds)
    o30 = r30[(r30.t.astype("int64") // 10**9) >= DEVEND].pnl.sum()
    verdict = "FAIL" if oos.pnl.sum() <= 0 else ("PASS" if lo > 0 and dev.pnl.sum() > 0 else "INCONCLUSIVE")
    L.append(f"| {vn} | {len(dev)} | {dev.pnl.sum():.0f} | {len(oos)} | {oos.pnl.sum():.0f} | {(oos.pnl > 0).mean()*100:.0f} | {lo:.2f} to {hi:.2f} | {o30:.0f} | **{verdict}** |")
    weekly[vn] = r.groupby(r.t.dt.to_period("W")).pnl.sum()
W = pd.DataFrame(weekly).fillna(0).round(0)
L += ["", "## Weekly total $ (DEV and OOS together, slip 0.12)", "", W.to_markdown() if hasattr(W, "to_markdown") else W.to_string(),
      "", "## Limits", "", "- Replay only: no daily loss stop, no spread filter, no trail (the wide-stop idea was tested without trail).", "- ATR threshold 1.88 came from the 10 recent days; C2 and C3 show how sensitive it is.", "- Nothing was changed, deployed or approved."]
(OUT / "OLDER_REPORT.md").write_text("\n".join(L), encoding="utf-8")
print("\n".join(L))
