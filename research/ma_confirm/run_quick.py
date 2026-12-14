"""PLAN.md addendum: the same entries with an approximate quick exit. python research/ma_confirm/run_quick.py"""
import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "research" / "ma_dynamic_exit"))
spec = importlib.util.spec_from_file_location("ma_sideways_run", ROOT / "research" / "ma_sideways" / "run.py")
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
OUT = ROOT / "reports" / "ma_confirm"


def trade(a, i, s):
    j, atr = i + 1, a["atr"][i]
    spread = 0.15 * atr
    entry = a["o"][j] + (spread if s > 0 else 0.0)
    add = 0.0 if s > 0 else spread
    stop, best, armed_at = -3.3 * atr, 0.0, None
    last = min(j + 60, len(a["c"])) - 1
    for k in range(j, last + 1):
        if s * ((a["l"][k] if s > 0 else a["h"][k]) + add - entry) <= stop:
            return min(s * (a["o"][k] + add - entry), stop) / atr
        best = max(best, s * ((a["h"][k] if s > 0 else a["l"][k]) + add - entry))
        close = s * (a["c"][k] + add - entry)
        if k == j + 1 and best < 0.55 * atr:
            return close / atr
        if best >= 2.8 * atr:
            use = "LINE" if s * a["er"][k] >= 0.35 and a["atr"][k] >= a["atrmed"][k] else "TV"
            new = 0.55 * atr
            if use == "TV":
                if armed_at is not None and not (s * (a["e9"][k] - a["e21"][k]) > 0 and s * (a["c"][k] - a["e21"][k]) > 0):
                    return close / atr
                level = a["e21"][k] - s * 0.25 * a["atr"][k] if a["loud"][k] else None
                move = s * (level - entry) if level is not None else best - 1.65 * atr
            else:
                move = s * ((a["e9"] if s > 0 else a["e21"])[k] - s * 1.7 * a["atr"][k] - entry)
            if armed_at is None:
                armed_at = k
            elif move < close:
                new = max(new, move)
            stop = max(stop, min(new, close))
        if k == last:
            return close / atr
    return 0.0


d = base.load()
a, _ = base.context(d)
o, h, l, c = a["o"], a["h"], a["l"], a["c"]
rows = []
for i in np.flatnonzero(a["cross"]):
    if i + 4 >= len(c) or a["time"][i] < np.datetime64("2015-01-01"):
        continue
    s = int(a["cross"][i])
    g1 = s * (c[i + 1] - o[i + 1]) > 0
    rows.append(dict(time=a["time"][i], base=trade(a, i, s) * 1.8,
                     C1=trade(a, i + 1, s) * 1.8 if g1 else np.nan,
                     C2=trade(a, i + 1, s) * 1.8 if (c[i + 1] > h[i] if s > 0 else c[i + 1] < l[i]) else np.nan,
                     C3=trade(a, i + 2, s) * 1.8 if g1 and s * (c[i + 2] - o[i + 2]) > 0 else np.nan))
x = pd.DataFrame(rows)
assert x.time.max() < pd.Timestamp("2023-01-01")
new = x.time >= "2020-01-01"
lines = ["# MA_M1 confirmed entry WITH an approximate quick exit, 2015-2022", "", "Rules: research/ma_confirm/PLAN.md addendum.", "",
         "| entry | trades | win % | $ per trade | 2015-19 | 2020-22 | total $ |", "|---|---|---|---|---|---|---|"]
for k, label in (("base", "at once"), ("C1", "C1 (MAIN)"), ("C2", "C2"), ("C3", "C3")):
    v = x[k].dropna()
    lines.append(f"| {label} | {len(v)} | {100 * (v > 0).mean():.1f} | {v.mean():+.3f} | {x[k][~new].mean():+.3f} | {x[k][new].mean():+.3f} | {v.sum():+,.0f} |")
ok = x.C1[~new].mean() > x.base[~new].mean() and x.C1[new].mean() > x.base[new].mean()
lines += ["", f"## Verdict: {'PASS' if ok else 'FAIL'} (C1 better per trade in both periods)"]
(OUT / "REPORT_QUICK.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(lines))
