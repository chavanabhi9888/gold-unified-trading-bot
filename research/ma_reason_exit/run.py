"""PLAN.md. Research only. python research/ma_reason_exit/run.py"""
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
OUT = ROOT / "reports" / "ma_reason_exit"


def trade(a, i, s, early):
    """research/ma_dynamic_exit/switch.trade (mode S1, cost today) plus the early check before arming."""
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
        if early and armed_at is None and best < 2.8 * atr:
            body = s * (a["c"][k] - a["o"][k])
            if early == "R5" and k > j and body < 0 and s * (a["c"][k - 1] - a["o"][k - 1]) < 0:
                return close / atr
            if early == "R3" and body <= -a["atr"][k]:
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
idx = [int(i) for i in np.flatnonzero(a["cross"]) if i + 2 < len(a["c"]) and a["time"][i] >= np.datetime64("2015-01-01")]
x = pd.DataFrame(dict(time=a["time"][idx]))
assert x.time.max() < pd.Timestamp("2023-01-01")
for e in (None, "R5", "R3"):
    x[str(e)] = [trade(a, i, int(a["cross"][i]), e) * 1.8 for i in idx]
new = x.time >= "2020-01-01"
lines = ["# MA_M1 early 'reason' exit, 2015-2022", "", "Rules: research/ma_reason_exit/PLAN.md. $ at ATR $1.8, today-like cost, 0.01 lot.", "",
         "| exit | trades | win % | avg loss $ | $ per trade | 2015-19 | 2020-22 | total $ |", "|---|---|---|---|---|---|---|---|"]
for e, label in (("None", "today's model, no check"), ("R5", "R5 two closes against (MAIN)"), ("R3", "R3 big candle against")):
    v = x[e]
    lines.append(f"| {label} | {len(v)} | {100 * (v > 0).mean():.1f} | {v[v <= 0].mean():+.2f} | {v.mean():+.3f} | {v[~new].mean():+.3f} | {v[new].mean():+.3f} | {v.sum():+,.0f} |")
ok = x.R5[~new].mean() > x["None"][~new].mean() and x.R5[new].mean() > x["None"][new].mean()
lines += ["", f"## Verdict: {'PASS' if ok else 'FAIL'} (R5 better per trade in both periods)"]
OUT.mkdir(parents=True, exist_ok=True)
(OUT / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(lines))
