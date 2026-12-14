"""h4b (M5 session breakout) demo tick, run by its own scheduled task GOLD_UNIFIED_H4B_Tick every minute, so it never waits for the slow strategies (owner, 3 Dec 2026).
Same configuration, approval file, ledger, account checks and order rules as the main gold demo tick; it only handles the M5 candles. Usage: python h4b_tick.py"""
import json
import sys
from pathlib import Path

ROOT = Path(r"C:\GOLD_UNIFIED")
sys.path.insert(0, str(ROOT))
from gold_unified.demo.pipeline import run_tick  # noqa: E402

if __name__ == "__main__":
    try:
        res = run_tick(lane="h4b")
    except Exception as e:
        print(json.dumps({"state": "error", "error": f"{type(e).__name__}: {e}"}))
        try:
            from gold_unified.demo.ledger import DemoLedger
            DemoLedger(ROOT / "data" / "demo_ledger.db").log("ERROR", "h4b_tick", f"{type(e).__name__}: {e}")
        except Exception:
            pass
        sys.exit(1)
    print(json.dumps(res, default=str))
