"""READ-ONLY. One owner case (7 Dec 2026): stop 4, target 4, from +3 the stop trails 2 behind the best price. Same tick replay as tune.py."""
import sys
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
with FileLock(ROOT / "work" / "mt5.lock", wait_s=30, ttl_s=600):
    assert mt5.initialize(path=DEMO_TERMINAL, timeout=15000), mt5.last_error()
    try:
        d = pd.DataFrame(mt5.copy_rates_from_pos(SYM, mt5.TIMEFRAME_M1, 1, 20000))
        last = int(d.time.iloc[-1]) + 60
        first = last - 10 * 86400
        parts = []
        for s in range(first - 3600, last, 86400 // 2):
            tk = mt5.copy_ticks_range(SYM, datetime.fromtimestamp(s, tz=timezone.utc), datetime.fromtimestamp(min(s + 86400 // 2, last + 4000), tz=timezone.utc), mt5.COPY_TICKS_ALL)
            if tk is not None and len(tk):
                parts.append(pd.DataFrame(tk)[["time_msc", "bid", "ask"]])
    finally:
        mt5.shutdown()
tk = pd.concat(parts).drop_duplicates("time_msc", keep="last").sort_values("time_msc")
tk = tk[(tk.bid > 0) & (tk.ask > 0)]
T = tk.time_msc.to_numpy() / 1000.0; B = tk.bid.to_numpy(float); A = tk.ask.to_numpy(float)
dd = d[["time", "open", "high", "low", "close", "tick_volume"]].rename(columns={"tick_volume": "volume"}).copy()
dd["time"] = pd.to_datetime(dd["time"], unit="s")
e9, e21, cross = rules.averages(dd, 9, 21)
cross = np.asarray(cross); tm = d.time.to_numpy(np.int64)
idx = [i for i in np.flatnonzero(cross) if tm[i] + 60 >= first and tm[i] + 60 <= last - 3700 and i > 300]
hour = (tm // 3600) % 24


def run(allow=None, slip=0.12, arm=3.0, trail=2.0, stop=4.0, tp=4.0, delay=10.0, cap=40):
    out, openx, perday = [], [], {}
    for i in idx:
        s = int(cross[i]); tc = tm[i] + 60
        day = pd.Timestamp(tc, unit="s").date()
        if perday.get(day, 0) >= cap or (allow is not None and not allow(i)):
            continue
        k = int(np.searchsorted(T, tc + delay))
        if k >= len(T) - 2 or any(x > T[k] and sd != s for x, sd in openx):
            continue
        fill = A[k] if s > 0 else B[k]
        sl = fill - s * stop; best = fill; tpx = fill + s * tp; end = T[k] + 3600
        j1 = int(np.searchsorted(T, end))
        ex, tex, why = None, end, "time"
        for j in range(k + 1, min(j1 + 1, len(T))):
            px = B[j] if s > 0 else A[j]
            if s * (px - sl) <= 0:
                ex = (sl - s * slip) if s * (px - sl) < -0.05 else (px - s * slip); tex = T[j]; why = "stop" if s * (sl - fill) < 0 else "trail stop"; break
            if s * (px - tpx) >= 0:
                ex = tpx; tex = T[j]; why = "target"; break
            if s * (px - best) > 0:
                best = px
                if s * (best - fill) >= arm - 1e-9:
                    ns = round(best - s * trail, 2)
                    if s * (ns - sl) > 0.005:
                        sl = ns
            if T[j] >= end:
                ex = px; break
        if ex is None:
            ex = B[min(j1, len(T) - 1)] if s > 0 else A[min(j1, len(T) - 1)]
        out.append(dict(t=pd.Timestamp(T[k], unit="s"), pnl=s * (ex - fill), why=why))
        openx.append((tex, s))
        perday[day] = perday.get(day, 0) + 1
    return pd.DataFrame(out)


days = sorted({pd.Timestamp(tm[i] + 60, unit="s").date() for i in idx})
L = ["# MA 1m scalp variant: stop 4, target 4, trail 2 behind best from +3", "", "Read-only tick replay (same as the other scalp tests, slip 0.12). Train = first 4 days, test = last 3.", "",
     "| Filter | Slip | Trades | Win % | Total $ | Train $ | Test $ | Stop hits (n / $) | Target hits (n / $) | Trail hits (n / $) |", "|---|---|---|---|---|---|---|---|---|---|"]
for fn, f in (("none", None), ("08-20 server hours", lambda i: 8 <= hour[i] < 20)):
    for slip in (0.12, 0.30):
        r = run(allow=f, slip=slip)
        dday = r.t.dt.date
        tr, te = r[dday.isin(set(days[:4]))].pnl.sum(), r[dday.isin(set(days[4:]))].pnl.sum()
        g = {w: (len(x), x.pnl.sum()) for w, x in r.groupby("why")}
        z = lambda w: f"{g.get(w, (0, 0.0))[0]} / {g.get(w, (0, 0.0))[1]:.1f}"
        L.append(f"| {fn} | {slip} | {len(r)} | {(r.pnl > 0).mean()*100:.0f} | {r.pnl.sum():.1f} | {tr:.1f} | {te:.1f} | {z('stop')} | {z('target')} | {z('trail stop')} |")
(OUT / "CASE_S4_T4_TRAIL.md").write_text("\n".join(L), encoding="utf-8")
print("\n".join(L))
