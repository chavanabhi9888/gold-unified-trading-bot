"""Equivalence: the S4 adapter (frozen code, local store) reproduces the signals behind the stored backtest trades, as of each trade's own signal instant."""
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(r"C:\GOLD_UNIFIED")
STORED = Path(r"C:\Users\user\OneDrive\Desktop\fresh development\reports\strategy_reports\S4_all_trades.csv")


def test_adapter_reproduces_stored_s4_signals_at_their_own_instants(tmp_path):
    tr = pd.read_csv(STORED)
    st = pd.to_datetime(tr["signal_time"], utc=True)
    rng = np.random.default_rng(3)
    for T in st.iloc[np.sort(rng.choice(len(st), size=6, replace=False))]:
        out = tmp_path / "o.json"
        subprocess.run([sys.executable, "-I", str(ROOT / "adapters" / "s4_adapter.py"), "signals", "--end", str(T), "--out", str(out)],
                       env={**os.environ, "GOLD_S4_FORWARD_START": "2001-01-01 00:00"}, check=True, capture_output=True, timeout=600)
        got = json.loads(out.read_text())["candidates"]
        times = {pd.Timestamp(c["signal_time_utc"]) for c in got}
        assert T in times, f"adapter missed the stored S4 signal at {T}"
        c = [c for c in got if pd.Timestamp(c["signal_time_utc"]) == T][0]
        row = tr[st == T].iloc[0]
        assert abs(c["sig"]["sl"] - row["sl"]) < 1e-6 and int(c["sig"]["dir"]) == int(row["direction"])


def test_adapter_refuses_modified_frozen_code(tmp_path, monkeypatch):
    f = ROOT / "legacy" / "s4" / "strategy" / "candidates.py"
    orig = f.read_bytes()
    try:
        f.write_bytes(orig + b"\n# tampered\n")
        r = subprocess.run([sys.executable, "-I", str(ROOT / "adapters" / "s4_adapter.py"), "signals", "--out", str(tmp_path / "x.json")], capture_output=True, text=True, timeout=300)
        assert r.returncode != 0 and "FROZEN CODE CHANGED" in (r.stderr + r.stdout)
    finally:
        f.write_bytes(orig)
