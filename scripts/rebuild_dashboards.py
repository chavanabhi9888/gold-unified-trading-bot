"""Hourly rebuild of both static dashboards (reports/demo_dashboard.html and reports/dashboard.html). Read-only on every ledger: it sends no order, touches no MT5 terminal and holds no lock.
Each builder runs in its own process so one failure never blocks the other. One line per run is appended to reports/dashboard_rebuild.log."""
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(r"C:\GOLD_UNIFIED")
JOBS = [("demo", "demo_reports.py", ["dashboard"]), ("shadow", "make_dashboard.py", [])]
res = []
for name, script, args in JOBS:
    t0 = time.time()
    try:
        r = subprocess.run([sys.executable, "-I", str(ROOT / "scripts" / script), *args], capture_output=True, text=True, timeout=300)
        ok = r.returncode == 0
        note = "ok" if ok else (r.stderr or r.stdout)[-160:].replace("\n", " ")
    except subprocess.TimeoutExpired:
        ok, note = False, "timeout after 300 s"
    res.append(f"{name}={'OK' if ok else 'FAIL'} ({time.time() - t0:.1f}s{'' if ok else ': ' + note})")
line = f"{datetime.now():%Y-%m-%d %H:%M:%S} " + "; ".join(res)
with open(ROOT / "reports" / "dashboard_rebuild.log", "a", encoding="utf-8") as f:
    f.write(line + "\n")
print(line)
sys.exit(0 if all("=OK" in x for x in res) else 1)
