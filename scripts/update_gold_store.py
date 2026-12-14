"""Gold (standard feed 'GOLD') candle store for the P6/P9b adapter: data/gold/{M15,H1,H4,D1}.parquet, naive server time, CLOSED bars only.
Seed (first run): gold_edge_scanner CSVs. Then appended read-only from the standard terminal (XMTrading MT5). Usage: python update_gold_store.py"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, r"C:\GOLD_UNIFIED")
from gold_unified import atomic  # noqa: E402

ROOT = Path(r"C:\GOLD_UNIFIED")
STORE = ROOT / "data" / "gold"
STORE.mkdir(parents=True, exist_ok=True)
RAW = Path(r"C:\Users\user\OneDrive\Desktop\gold_edge_scanner\data\raw")
COLS = ["time", "open", "high", "low", "close", "tick_volume"]
TFS = {"M15": 15, "H1": 60, "H4": 240, "D1": 1440}
errors = []

for tf in TFS:
    f = STORE / f"{tf}.parquet"
    if not f.exists():
        d = pd.read_csv(RAW / f"{tf}.csv.gz")
        d["time"] = pd.to_datetime(d["time"])
        atomic.to_parquet(d[COLS], f)
        print("seeded", tf, len(d), d["time"].iloc[-1])

try:
    import MetaTrader5 as mt5
    sys.path.insert(0, str(ROOT))
    from gold_unified.guard import load_env_file
    env = load_env_file(ROOT / ".env")
    path = dict(x.split("=", 1) for x in env.get("GOLD_WATCH_TERMINALS", "").split(";") if "=" in x).get("standard_622", "C:/Program Files/XMTrading MT5/terminal64.exe")
    if not mt5.initialize(path=path):
        raise RuntimeError(f"MT5 initialize failed: {mt5.last_error()}")
    mt5.symbol_select("GOLD", True)
    added = 0
    for tf, minutes in TFS.items():
        code = getattr(mt5, f"TIMEFRAME_{tf}")
        r = mt5.copy_rates_from_pos("GOLD", code, 0, 1500 if tf == "M15" else 400)
        if r is None:
            raise RuntimeError(f"no GOLD {tf} data: {mt5.last_error()}")
        new = pd.DataFrame(r)
        new["time"] = pd.to_datetime(new["time"], unit="s")
        new = new.iloc[:-1]                                         # forming bar is never stored
        new = new[new["time"] + pd.Timedelta(minutes=minutes) <= pd.Timestamp.utcnow().tz_localize(None) + pd.Timedelta(hours=3)]
        f = STORE / f"{tf}.parquet"
        old = pd.read_parquet(f)
        add = new[new["time"] > old["time"].iloc[-1]][COLS]
        if len(add):
            atomic.to_parquet(pd.concat([old, add], ignore_index=True), f)               # never a half-written store: readers (P6, digest, dashboard charts) see the old or the new file
            added += len(add)
    mt5.shutdown()
    print("bars added:", added)
except Exception as e:                                               # never crash the pipeline: report and let the caller log it
    errors.append(str(e))
    print("ERROR:", e)
for tf in TFS:
    print(tf, "last bar", pd.read_parquet(STORE / f"{tf}.parquet")["time"].iloc[-1])
sys.exit(1 if errors else 0)
