"""One demo-execution tick (run by Task Scheduler every 5 minutes). Sleeps (exits in well under a second, standard library only) unless an approved
configuration exists AND (a demo position is open, a strategy bar just closed, or the kill switch needs honouring).
Usage: python demo_tick.py [--force M15,H4,D1]"""
import json
import sys
from pathlib import Path

ROOT = Path(r"C:\GOLD_UNIFIED")
sys.path.insert(0, str(ROOT))
from gold_unified.demo.pipeline import run_tick  # noqa: E402

force = sys.argv[sys.argv.index("--force") + 1].split(",") if "--force" in sys.argv else None
try:
    res = run_tick(force_tfs=force, lane=None if force else "main")       # h4b (M5) has its own task: scripts/h4b_tick.py
except Exception as e:
    print(json.dumps({"state": "error", "error": f"{type(e).__name__}: {e}"}))
    try:
        from gold_unified.demo.ledger import DemoLedger
        DemoLedger(ROOT / "data" / "demo_ledger.db").log("ERROR", "tick", f"{type(e).__name__}: {e}")
    except Exception:
        pass
    sys.exit(1)
print(json.dumps(res, default=str))
