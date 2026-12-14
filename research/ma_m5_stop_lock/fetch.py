"""Cache M1 candles (1 Aug - 10 Dec) and real ticks (1 Sep - 10 Dec) of GOLD.i# in work/. Read-only on MT5."""
import importlib.util
from datetime import datetime, timedelta, timezone
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("tt", ROOT / "research" / "ma_tick_test" / "run.py")
T = importlib.util.module_from_spec(spec); spec.loader.exec_module(T)
mt5 = T.mt5
W = ROOT / "work"

parts, start = [], datetime(2026, 8, 1, tzinfo=timezone.utc)
while start < datetime(2026, 12, 11, tzinfo=timezone.utc):
    end = start + timedelta(days=20)
    r = T.mt5_call(lambda: mt5.copy_rates_range(T.SYM, mt5.TIMEFRAME_M1, start, end))
    if r is not None and len(r):
        parts.append(pd.DataFrame(r))
    start = end
d = pd.concat(parts).drop_duplicates("time").sort_values("time").reset_index(drop=True)
d[["time", "open", "high", "low", "close", "tick_volume"]].to_parquet(W / "ma_m5_3m_candles.parquet")
print("candles", len(d), pd.to_datetime(d.time.iloc[0], unit="s"), pd.to_datetime(d.time.iloc[-1], unit="s"), flush=True)

for month in ("2026-09", "2026-10", "2026-11", "2026-12"):
    out = W / f"ma_m5_3m_ticks_{month}.parquet"
    if out.exists():
        continue
    a = datetime.fromisoformat(month + "-01").replace(tzinfo=timezone.utc)
    b = (a + timedelta(days=32)).replace(day=1)
    ps = []
    day = a
    while day < b:
        tk = T.mt5_call(lambda: mt5.copy_ticks_range(T.SYM, day, day + timedelta(days=1), mt5.COPY_TICKS_ALL))
        if tk is not None and len(tk):
            x = pd.DataFrame({"time_msc": tk["time_msc"].astype(np.int64), "bid": tk["bid"].astype(np.float64), "ask": tk["ask"].astype(np.float64)})
            ps.append(x[(x.bid > 0) & (x.ask > 0)])
        day += timedelta(days=1)
    m = pd.concat(ps).drop_duplicates("time_msc", keep="last").sort_values("time_msc").reset_index(drop=True)
    m.to_parquet(out)
    print(month, len(m), flush=True)
