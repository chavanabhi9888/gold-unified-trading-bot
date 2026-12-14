"""PLAN.md. Research only. python research/ma_confirm/run.py"""
import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("ma_sideways_run", ROOT / "research" / "ma_sideways" / "run.py")
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
OUT = ROOT / "reports" / "ma_confirm"

d = base.load()
a, _ = base.context(d)
o, h, l, c = a["o"], a["h"], a["l"], a["c"]
rows = []
for i in np.flatnonzero(a["cross"]):
    if i + 4 >= len(c) or a["time"][i] < np.datetime64("2015-01-01"):
        continue
    s = int(a["cross"][i])
    row = dict(time=a["time"][i], base=base.trade(a, i, s, "S1", "today")[1] * 1.8)
    g1 = s * (c[i + 1] - o[i + 1]) > 0
    row["C1"] = base.trade(a, i + 1, s, "S1", "today")[1] * 1.8 if g1 else np.nan
    row["C2"] = base.trade(a, i + 1, s, "S1", "today")[1] * 1.8 if (c[i + 1] > h[i] if s > 0 else c[i + 1] < l[i]) else np.nan
    row["C3"] = base.trade(a, i + 2, s, "S1", "today")[1] * 1.8 if g1 and s * (c[i + 2] - o[i + 2]) > 0 else np.nan
    rows.append(row)
x = pd.DataFrame(rows)
assert x.time.max() < pd.Timestamp("2023-01-01")
new = x.time >= "2020-01-01"
lines = ["# MA_M1 confirmed entry, 2015-2022", "", "Rules: research/ma_confirm/PLAN.md. $ at ATR $1.8, today-like cost, 0.01 lot.", "",
         "| entry | trades | kept % | win % | $ per trade | 2015-19 | 2020-22 | total $ |", "|---|---|---|---|---|---|---|---|"]
for k, label in (("base", "at once (today)"), ("C1", "C1 next candle closes its way (MAIN)"), ("C2", "C2 next candle closes beyond the signal candle"), ("C3", "C3 two candles close its way")):
    v = x[k].dropna()
    lines.append(f"| {label} | {len(v)} | {100 * len(v) / len(x):.0f} | {100 * (v > 0).mean():.1f} | {v.mean():+.3f} | {x[k][~new].mean():+.3f} | {x[k][new].mean():+.3f} | {v.sum():+,.0f} |")
ok = x.C1[~new].mean() > x.base[~new].mean() and x.C1[new].mean() > x.base[new].mean()
edge = x.C1[~new].mean() > 0 and x.C1[new].mean() > 0
lines += ["", f"## Verdict: {'PASS' if ok else 'FAIL'} (C1 better per trade in both periods); edge above 0 in both: {'yes' if edge else 'no'}"]
OUT.mkdir(parents=True, exist_ok=True)
(OUT / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(lines))
