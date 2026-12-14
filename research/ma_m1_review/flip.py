"""READ-ONLY: recent MA 1m trades, which were open on opposite sides together, and what closing the old trade at the opposite 9/21 crossover would have given. No order, no bot change."""
import sqlite3, sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
R = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(R))
import numpy as np, pandas as pd, MetaTrader5 as mt5
from gold_unified.lock import FileLock
IST, SRV = ZoneInfo("Asia/Kolkata"), ZoneInfo("Europe/Athens")
c = sqlite3.connect(f"file:{(R/'data'/'ma_demo_ledger.db').as_posix()}?mode=ro", uri=True); c.row_factory = sqlite3.Row
trades = [dict(r) for r in c.execute("select * from trades where strategy='MA_M1' order by open_time desc limit 20")][::-1]
with FileLock(R / "work" / "mt5.lock", wait_s=180, ttl_s=300):
    assert mt5.initialize(path="C:/Program Files/XMTrading MT5/terminal64.exe", timeout=30000), mt5.last_error()      # the signal feed
    try:
        d = pd.DataFrame(mt5.copy_rates_from_pos("GOLD", mt5.TIMEFRAME_M1, 1, 9000))
    finally:
        mt5.shutdown()
d["t"] = pd.to_datetime(d.time, unit="s")
state = np.sign(d.close.ewm(span=9, adjust=False).mean() - d.close.ewm(span=21, adjust=False).mean())
srv = lambda s: pd.Timestamp(datetime.fromisoformat(s).astimezone(SRV).replace(tzinfo=None))
ist = lambda s: datetime.fromisoformat(s).astimezone(IST).strftime("%d %H:%M")
tot_a = tot_b = 0.0
print(" opened   side  closed     actual  | opposite crossover came at | result if closed there")
for t in trades:
    o = srv(t["open_time"]); x = srv(t["close_time"]) if t["close_time"] else None
    after = d.index[(d.t >= o.floor("min")) & (state == -t["direction"])]
    line, alt = "none while open", t["net_pnl"]
    if len(after):
        i = after[0]; flip = d.t.iat[i] + pd.Timedelta(minutes=1)
        if x is None or flip < x:
            px = d.close.iat[i] + (0.26 if t["direction"] < 0 else 0.0)
            alt = round((px - t["open_price"]) * t["direction"], 2)
            line = f"{flip.tz_localize(SRV).tz_convert(IST):%H:%M}"
    if t["net_pnl"] is not None:
        tot_a += t["net_pnl"]; tot_b += alt
    print(f" {ist(t['open_time'])} {'BUY ' if t['direction'] > 0 else 'SELL'} {ist(t['close_time']) if t['close_time'] else 'open    '} {t['net_pnl'] if t['net_pnl'] is not None else '':>7} | {line:26} | {alt if alt is not None else ''}")
overlap = [(ist(a["open_time"]), ist(b["open_time"])) for i, a in enumerate(trades) for b in trades[i + 1:] if a["direction"] != b["direction"] and (a["close_time"] is None or b["open_time"] < a["close_time"])]
print(f"\npairs open on opposite sides at the same time: {len(overlap)} {overlap[-6:]}")
print(f"closed trades: actual {tot_a:+.2f} | with close-at-opposite-crossover {tot_b:+.2f}")
