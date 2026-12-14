"""GB4 rule C demo tick. Scheduled every minute by GOLD_UNIFIED_GB4_Demo_Tick. Demo only; sends nothing until config/GB4_DEMO_APPROVAL.txt matches the configuration and the locked rule files.
Usage: python gb4_demo_tick.py [--force]"""
import json
import sys
from pathlib import Path

ROOT = Path(r"C:\GOLD_UNIFIED")
sys.path.insert(0, str(ROOT))
from gb4_demo.tick import run_tick  # noqa: E402

if __name__ == "__main__":
    print(json.dumps(run_tick(force="--force" in sys.argv), default=str))
