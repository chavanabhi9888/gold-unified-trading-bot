import json, subprocess, sys, os
from pathlib import Path
import pandas as pd
ROOT = Path(r"C:\GOLD_UNIFIED"); B = Path(r"C:\Users\user\OneDrive\Desktop\scalping project_backup_P6_P9b_combined_2026-11-22\results\P6_P9b_verification")
tr = pd.read_csv(B / "trades_P9b.csv", parse_dates=["time"])
times = ["2022-04-18 01:00:00", "2023-01-19 17:15:00"]
(ROOT/"work"/"dm_in.json").write_text(json.dumps([str(pd.Timestamp(t)+pd.Timedelta(minutes=15)) for t in times]))
env = dict(os.environ, GOLD_P6_BARS="6000")
subprocess.run([sys.executable, "-I", str(ROOT/"adapters"/"p6_adapter.py"), "replay", "--in", str(ROOT/"work"/"dm_in.json"), "--out", str(ROOT/"work"/"dm_out.json")], env=env, check=True)
res = json.loads((ROOT/"work"/"dm_out.json").read_text())
for t, k in zip(times, res):
    s = tr[tr.time == pd.Timestamp(t)].iloc[0]
    print("stored :", {c: s[c] for c in ("side","mode","tf","level","entry","sl","tp","rr","touches","target_tf")})
    print("adapter:", [{c: g.get(c) for c in ("side","mode","tf","level","entry","sl","tp","rr","touches","target_tf")} for g in res[k]["P9b"]])
