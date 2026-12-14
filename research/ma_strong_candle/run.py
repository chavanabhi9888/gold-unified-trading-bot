"""PLAN.md. Research only. python research/ma_strong_candle/run.py"""
import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("ma_sideways_run", ROOT / "research" / "ma_sideways" / "run.py")
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
OUT = ROOT / "reports" / "ma_strong_candle"

d = base.load()
a, _ = base.context(d)
body = (d.close - d.open).to_numpy()
rows = []
for i in np.flatnonzero(a["cross"]):
    if i + 2 >= len(a["c"]) or a["time"][i] < np.datetime64("2015-01-01"):
        continue
    s = int(a["cross"][i])
    rows.append(dict(time=a["time"][i], k=s * body[i] / a["atr"][i], r=base.trade(a, i, s, "S1", "today")[1]))
x = pd.DataFrame(rows)
assert x.time.max() < pd.Timestamp("2023-01-01")
new = x.time >= "2020-01-01"
lines = ["# MA_M1 strong signal candle, 2015-2022", "", "Rules: research/ma_strong_candle/PLAN.md. $ per trade at ATR $1.8, today-like cost, 0.01 lot.", "",
         "| rule | trades | kept % | win % | $ per trade | 2015-19 | 2020-22 | total $ |", "|---|---|---|---|---|---|---|---|"]
for label, m in [("no filter", x.k == x.k)] + [(f"body >= {k} ATR{' (MAIN)' if k == 0.5 else ''}", x.k >= k) for k in (0.3, 0.5, 0.7)] + [("body < 0.5 ATR (skipped ones)", x.k < 0.5)]:
    t = x[m]
    lines.append(f"| {label} | {len(t)} | {100 * len(t) / len(x):.0f} | {100 * (t.r > 0).mean():.1f} | {t.r.mean() * 1.8:+.3f} | {x.r[m & ~new].mean() * 1.8:+.3f} | {x.r[m & new].mean() * 1.8:+.3f} | {t.r.sum() * 1.8:+,.0f} |")
m = x.k >= 0.5
p1, p2 = x.r[m & ~new].mean(), x.r[m & new].mean()
b1, b2 = x.r[~new].mean(), x.r[new].mean()
lines += ["", f"## Verdict: {'PASS' if p1 > 0 and p2 > 0 else 'FAIL'} (K = 0.5 above 0 in both periods: {p1 * 1.8:+.3f} / {p2 * 1.8:+.3f})",
          f"Better than no filter in both periods: {'yes' if p1 > b1 and p2 > b2 else 'no'}"]
OUT.mkdir(parents=True, exist_ok=True)
(OUT / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(lines))
