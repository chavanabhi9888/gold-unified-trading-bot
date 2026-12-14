"""MA_S1 tuning test, READ-ONLY (writes only reports/ma_scalp_s1_10d/). Tune on the first 4 trading days, test on the last 3 (never used for choosing).
Same replay as run.py. Owner asked 7 Dec 2026 to look for a positive version; the split guards against fitting noise."""
import itertools, sys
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
DAYS = 10
with FileLock(ROOT / "work" / "mt5.lock", wait_s=30, ttl_s=600):
    assert mt5.initialize(path=DEMO_TERMINAL, timeout=15000), mt5.last_error()
    try:
        d = pd.DataFrame(mt5.copy_rates_from_pos(SYM, mt5.TIMEFRAME_M1, 1, 20000))
        last = int(d.time.iloc[-1]) + 60
        first = last - (DAYS * 86400)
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
print("ticks", len(T), "crosses", len(idx), flush=True)


def run(allow=None, slip=0.12, arm=3.0, trail=2.0, stop=2.0, tp=4.0, delay=10.0, cap=40):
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
        ex, tex = None, end
        for j in range(k + 1, min(j1 + 1, len(T))):
            px = B[j] if s > 0 else A[j]
            if s * (px - sl) <= 0:
                ex = (sl - s * slip) if s * (px - sl) < -0.05 else (px - s * slip); tex = T[j]; break
            if s * (px - tpx) >= 0:
                ex = tpx; tex = T[j]; break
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
        out.append(dict(t=pd.Timestamp(T[k], unit="s"), pnl=s * (ex - fill)))
        openx.append((tex, s))
        perday[day] = perday.get(day, 0) + 1
    return pd.DataFrame(out)


atr = (dd.high - dd.low).rolling(14).mean().to_numpy()
hour = (tm // 3600) % 24
days = sorted({pd.Timestamp(tm[i] + 60, unit="s").date() for i in idx})
train_days, test_days = set(days[:4]), set(days[4:])
print("train", sorted(train_days), "test", sorted(test_days), flush=True)
med = float(np.nanmedian(atr[idx]))
filters = {"none": None, f"ATR>=median({med:.2f})": (lambda i: atr[i] >= med), "08-20 server hours": (lambda i: 8 <= hour[i] < 20), "ATR>=median and 08-20": (lambda i: atr[i] >= med and 8 <= hour[i] < 20)}
rows = []
for (st, tp), trail_on, (fn, f) in itertools.product([(2, 4), (3, 4), (3, 6), (4, 6), (4, 8), (6, 6), (6, 12)], [True, False], filters.items()):
    r = run(allow=f, stop=float(st), tp=float(tp), arm=(1.5 * st if trail_on else 1e9), trail=float(st))
    dday = r.t.dt.date
    a, b = r[dday.isin(train_days)], r[dday.isin(test_days)]
    rows.append(dict(stop=st, tp=tp, trail=trail_on, filt=fn, tr_n=len(a), tr_usd=float(a.pnl.sum()), te_n=len(b), te_usd=float(b.pnl.sum()), te_win=float((b.pnl > 0).mean()) if len(b) else 0.0))
    print(rows[-1], flush=True)
R = pd.DataFrame(rows).sort_values("tr_usd", ascending=False)
R.to_csv(OUT / "tuning_grid.csv", index=False)
L = ["# MA 1m scalp: can it be made positive? (tune on first 4 days, test on last 3)", "",
     f"Train days: {sorted(train_days)}. Test days: {sorted(test_days)}. {len(R)} rule sets tried (7 stop/target pairs, trail on/off, 4 entry filters). Same tick replay, slip 0.12. Trail on = starts at 1.5 x stop, trails stop-size behind.", "",
     "## Top 8 on the train days, and what they did on the unseen test days", "", "| Stop | Target | Trail | Filter | Train trades | Train $ | Test trades | Test $ | Test win % |", "|---|---|---|---|---|---|---|---|---|"]
for _, x in R.head(8).iterrows():
    L.append(f"| {x.stop} | {x.tp} | {'yes' if x.trail else 'no'} | {x.filt} | {x.tr_n} | {x.tr_usd:.1f} | {x.te_n} | {x.te_usd:.1f} | {x.te_win*100:.0f} |")
pos = R[R.tr_usd > 0]
L += ["", f"Rule sets positive on the train days: {len(pos)} of {len(R)}. Of those, positive on the test days too: {int((pos.te_usd > 0).sum())}.",
      f"Average test result of the 8 best-on-train: ${R.head(8).te_usd.mean():.1f}. Average test result of all rule sets: ${R.te_usd.mean():.1f}.", "",
      "## Best on the test days (information only; choosing by this would be cheating)", "", "| Stop | Target | Trail | Filter | Train $ | Test $ |", "|---|---|---|---|---|---|"]
for _, x in R.sort_values("te_usd", ascending=False).head(5).iterrows():
    L.append(f"| {x.stop} | {x.tp} | {'yes' if x.trail else 'no'} | {x.filt} | {x.tr_usd:.1f} | {x.te_usd:.1f} |")
(OUT / "TUNING_REPORT.md").write_text("\n".join(L), encoding="utf-8")
print("\n".join(L))
