"""PLAN.md, data set 3."""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("ma_sideways_run", ROOT / "research" / "ma_sideways" / "run.py")
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
spec = importlib.util.spec_from_file_location("ticks", ROOT / "research" / "ma_any_of_three" / "ticks.py")
tk = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tk)
OUT = ROOT / "reports" / "ma_any_of_three"

d = base.load()
a, _ = base.context(d)
m1 = pd.DataFrame(dict(time=d.time.astype("datetime64[s]").astype("int64"), open=d.open, high=d.high, low=d.low, close=d.close, tick_volume=d.volume))
A, up, dn, V = tk.features(m1)
rows = []
for i in np.flatnonzero(a["cross"]):
    if i + 2 >= len(a["c"]) or a["time"][i] < np.datetime64("2015-01-01"):
        continue
    s = int(a["cross"][i])
    rows.append(dict(time=a["time"][i], A=A[i] >= 25, B=bool(up[i] if s > 0 else dn[i]), V=V[i] >= 1.5, usd=base.trade(a, i, s, "S1", "today")[1] * 1.8))
pd.DataFrame(rows).to_csv(OUT / "history.csv", index=False)
