"""MA demo tick (MA 1m and MA 5m). Scheduled every minute by GOLD_UNIFIED_MA_Demo_Tick. Demo only; sends nothing until config/MA_DEMO_APPROVAL.txt matches the configuration and the locked rule files.
Usage: python ma_demo_tick.py [--force]"""
import json
import sys
from pathlib import Path

ROOT = Path(r"C:\GOLD_UNIFIED")
sys.path.insert(0, str(ROOT))
from ma_demo.tick import run_tick  # noqa: E402

if __name__ == "__main__":
    print(json.dumps(run_tick(force="--force" in sys.argv), default=str))
