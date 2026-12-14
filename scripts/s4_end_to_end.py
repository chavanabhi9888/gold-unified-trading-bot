"""End-to-end check on REAL S4 signals inside the 60-day M1 store: adapter (frozen S4) -> engine -> ledger -> frozen run_backtest settlement vs the stored backtest R."""
import sys, tempfile
from pathlib import Path
import pandas as pd
ROOT = Path(r"C:\GOLD_UNIFIED"); sys.path.insert(0, str(ROOT))
from gold_unified import adapters_runner as ar
from gold_unified.newscal import NewsCalendar
from gold_unified.shadow_engine import process_candidates
from gold_unified.store import Ledger
tr = pd.read_csv(r"C:\Users\user\OneDrive\Desktop\fresh development\reports\strategy_reports\S4_all_trades.csv")
tr["st"] = pd.to_datetime(tr.signal_time, utc=True)
tr = tr[tr.st >= "2026-10-01"]
cal = NewsCalendar(ROOT / "data" / "calendar")
led = Ledger(Path(tempfile.mkdtemp(dir=ROOT / "work")) / "s4e2e.db")
ok = 0
for _, t in tr.iterrows():
    cands, gated, res = ar.s4_candidates(args=("--end", str(t["st"])), env={"GOLD_S4_FORWARD_START": "2001-01-01 00:00"})
    mine = [c for c in cands if c.strategy == "S4" and pd.Timestamp(c.payload["signal_time_utc"]) == t["st"]]
    assert mine, f"adapter missed the stored S4 signal at {t['st']}"
    out = process_candidates(led, mine, 10_000, 0.5, cal)
    assert len(out.new) == 1, out
    stt = ar.settle_s4(led)
    assert stt["closed"] == 1, stt
    r = led.shadow_results()[-1]
    print(f"  {t['st']} dir {int(t['direction']):+d} settled R {r['r_net']:+.3f} | stored R {t['r']:+.3f} | exit {r['exit_time']} vs stored {t['exit_time']} | {out.new[0][2]}/{out.new[0][3]}")
    assert abs(r["r_net"] - t["r"]) < 1e-6, "settled R differs from the stored backtest"
    ok += 1
assert ok == len(tr) and led.count("shadow_results") == ok
print(f"END-TO-END OK: {ok} of {len(tr)} real S4 trades match the stored backtest exactly")
