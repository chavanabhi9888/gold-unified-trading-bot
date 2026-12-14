"""End-to-end check on REAL signals: replay stored P6 trades through the adapter (frozen code), the shared engine (news class, caps, ledger) and settlement
(frozen simulate), then compare the settled R with the stored backtest R. Uses a temporary ledger."""
import sys, tempfile
from pathlib import Path
import pandas as pd
ROOT = Path(r"C:\GOLD_UNIFIED"); sys.path.insert(0, str(ROOT))
from gold_unified import adapters_runner as ar
from gold_unified.newscal import NewsCalendar
from gold_unified.shadow_engine import process_candidates
from gold_unified.store import Ledger
B = Path(r"C:\Users\user\OneDrive\Desktop\scalping project_backup_P6_P9b_combined_2026-11-22\results\P6_P9b_verification")
tr = pd.read_csv(B / "trades_P6.csv", parse_dates=["time", "exit_time"])
tr = tr[(tr.time >= "2026-08-15") & (tr.time <= "2026-11-15")]     # inside the settlement window (last 9000 M15 bars)
wins, losses = tr[tr.R > 0], tr[tr.R < 0]
pick = pd.concat([wins.iloc[[0, -1]], losses.iloc[[len(losses) // 2]]]).sort_values('time')
assert len(wins) >= 2, 'need winners in the window'
cal = NewsCalendar(ROOT / "data" / "calendar")
led = Ledger(Path(tempfile.mkdtemp(dir=ROOT / "work")) / "e2e.db")
ok = 0
for _, t in pick.iterrows():
    end = str(t["time"] + pd.Timedelta(minutes=15))
    cands, res = ar.p6_candidates(args=("--end", end))
    mine = [c for c in cands if c.strategy == "P6" and pd.Timestamp(c.bar_time) == t["time"]]
    assert mine, f"adapter did not produce the stored P6 signal at {t['time']}"
    out = process_candidates(led, mine, 10_000, 0.5, cal)
    assert len(out.new) == 1, f"engine did not record the signal: {out}"
    st = ar.settle_p6(led)                                  # settle before the next trade, as the pipeline does
    assert st["closed"] == 1, f"settlement did not close the trade: {st}"
    r = [x for x in led.shadow_results() if x["entry_time"] == str(t["time"])][0]
    print(f"  {t['time']} {t['side']:<4} settled R {r['r_net']:+.2f} | stored backtest R {t['R']:+.2f} | exit {r['exit_time']} vs stored {t['exit_time']} | class {out.new[0][2]}/{out.new[0][3]}")
    assert abs(r["r_net"] - t["R"]) < 1e-6 and pd.Timestamp(r["exit_time"]) == t["exit_time"], "settled result differs from the stored backtest trade"
    ok += 1
assert ok == 3 and led.count("shadow_results") == 3
print("END-TO-END OK: 3 of 3 real P6 trades went adapter -> engine -> ledger -> frozen settlement and match the stored backtest exactly")
