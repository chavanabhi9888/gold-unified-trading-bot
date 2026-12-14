"""MA_M5 trail test. PLAN.md. Reuses research/ma_reel_m5_10d/run.py (Run class, data). READ-ONLY."""
import importlib.util
import sys
from pathlib import Path
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve()
spec = importlib.util.spec_from_file_location("reel", HERE.parents[1] / "ma_reel_m5_10d" / "run.py")
R = importlib.util.module_from_spec(spec); sys.modules["reel"] = R; spec.loader.exec_module(R)
sr, OUT = R.sr, HERE.parents[2] / "reports" / "ma_m5_trail_10d"
OUT.mkdir(parents=True, exist_ok=True)
CASES = {"A TODAY (start 4, gap 6)": (4.0, 6.0), "B start 3, gap 4": (3.0, 4.0), "C start 3, gap 3": (3.0, 3.0), "D start 5, gap 5": (5.0, 5.0)}

tk, d = pd.read_parquet(R.CACHE_T), pd.read_parquet(R.CACHE_C)
T = tk.time_msc.to_numpy() / 1000.0
last = int(d.time.iloc[-1]) + 60
pa = {1: (T, tk.bid.to_numpy(float), tk.ask.to_numpy(float))}; pa[-1] = pa[1]
runA = R.Run("A", R.to_frame(d), pa, last - 10 * 86400, last)
dl = pd.read_parquet(R.CACHE_L); dl = dl[dl.time >= int(dl.time.iloc[-1]) - 62 * 86400]
runB = R.Run("B", R.to_frame(dl), R.make_paths_from_candles(dl), int(dl.time.iloc[0]) + 20 * 86400, int(dl.time.iloc[-1]) + 60)
res = {}
for tname, run in (("Test A: 10 days, real ticks", runA), ("Test B: 27 Oct-8 Dec, rough candle path", runB)):
    for cname, (start, gap) in CASES.items():
        sr.M5_LOCK_START, sr.M5_CANDLE_GAP = start, gap
        run.cache = {}
        for slip in R.SLIPS:
            res[(tname, cname, slip)] = R.select(run, "new", slip)
L = ["# MA 5m: tighter candle trail, live entry rules", "", "Plan: research/ma_m5_trail_10d/PLAN.md (written before any result). Read-only; nothing changed. 0.01 lot.", ""]
for tname in ("Test A: 10 days, real ticks", "Test B: 27 Oct-8 Dec, rough candle path"):
    L += [f"## {tname}", ""]
    for slip in R.SLIPS:
        L += [f"### Slippage {slip}", "", "| Case | Trades | Win % | Avg $ | Total $ | Positive days | Worst day $ | Max drawdown $ | Total 95% range |", "|---|---|---|---|---|---|---|---|---|"]
        for cname in CASES:
            x = R.stats(res[(tname, cname, slip)])
            L.append(f"| {cname} | {x['n']} | {x['win']*100:.0f} | {x['avg']:.2f} | {x['total']:.1f} | {x['pos']}/{x['days']} | {x['worst']:.1f} | {x['dd']:.1f} | {x['lo']:.0f} to {x['hi']:.0f} |")
        L.append("")
    L += ["Exits (slippage 0.12):", "", "| Case | Exit | Trades | Avg $ | Total $ |", "|---|---|---|---|---|"]
    for cname in CASES:
        for w, g in res[(tname, cname, 0.12)].groupby("why"):
            L.append(f"| {cname} | {w} | {len(g)} | {g.pnl.mean():.2f} | {g.pnl.sum():.1f} |")
    L.append("")
base = "A TODAY (start 4, gap 6)"
for cname in list(CASES)[1:]:
    ok = all(R.stats(res[(t, cname, s)])["total"] > R.stats(res[(t, base, s)])["total"] for t in ("Test A: 10 days, real ticks", "Test B: 27 Oct-8 Dec, rough candle path") for s in R.SLIPS)
    L.append(f"- {cname}: **{'BETTER' if ok else 'NOT BETTER'}** than today (rule fixed in PLAN.md)")
L += ["", "Limits: few trades (see the 95% ranges); Test B uses an invented path inside candles; broker minimum stop distance and daily loss stop not simulated."]
(OUT / "REPORT.md").write_text("\n".join(L), encoding="utf-8")
print("\n".join(L))
