"""Equivalence check: adapter (frozen code, live-style window) vs the stored backtest trades, at the instants of the backtest's own signals."""
import json, subprocess, sys
from pathlib import Path
import numpy as np
import pandas as pd
ROOT = Path(r"C:\GOLD_UNIFIED")
B = Path(r"C:\Users\user\OneDrive\Desktop\scalping project_backup_P6_P9b_combined_2026-11-22\results\P6_P9b_verification")
n = int(sys.argv[1]) if len(sys.argv) > 1 else 40
after = pd.Timestamp(sys.argv[2]) if len(sys.argv) > 2 else pd.Timestamp("2018-01-01")
rng = np.random.default_rng(7)
summary = {}
for key in ("P6", "P9b"):
    tr = pd.read_csv(B / f"trades_{key}.csv", parse_dates=["time"])
    tr = tr[tr["time"] >= after].reset_index(drop=True)
    pick = tr.iloc[np.sort(rng.choice(len(tr), size=min(n, len(tr)), replace=False))]
    times = [str(t + pd.Timedelta(minutes=15)) for t in pick["time"]]
    inp, out = ROOT / "work" / f"eq_in_{key}.json", ROOT / "work" / f"eq_out_{key}.json"
    inp.write_text(json.dumps(times))
    r = subprocess.run([sys.executable, "-I", str(ROOT / "adapters" / "p6_adapter.py"), "replay", "--in", str(inp), "--out", str(out)], capture_output=True, text=True)
    if r.returncode:
        print(r.stderr[-800:]); sys.exit(1)
    res = json.loads(out.read_text())
    ok = bad = 0
    miss = []
    for (_, t), ts in zip(pick.iterrows(), times):
        got = res[ts].get(key, [])
        m = [g for g in got if abs(g["entry"] - t["entry"]) < 0.011 and abs(g["sl"] - t["sl"]) < 0.011 and abs(g["tp"] - t["tp"]) < 0.011 and g["side"] == t["side"]]
        ok += bool(m); bad += not m
        if not m: miss.append((str(t["time"]), t["side"], t["entry"], [(g["side"], g["entry"]) for g in got]))
    summary[key] = (ok, bad)
    print(key, "matched", ok, "of", ok + bad); [print("   MISS", x) for x in miss[:6]]
