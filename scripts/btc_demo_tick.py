"""BTCUSD demo tick (S4 only). Scheduled every 5 minutes by GOLD_UNIFIED_BTC_Demo_Tick. Sleeps unless a BTC H4 bar just closed or a BTC demo position is open. Demo only; needs config\\BTC_DEMO_APPROVAL.txt.
Usage: python btc_demo_tick.py [--force]"""
import json
import sys
from pathlib import Path

ROOT = Path(r"C:\GOLD_UNIFIED")
sys.path.insert(0, str(ROOT))
from btc_demo.tick import run_tick  # noqa: E402

if __name__ == "__main__":
    print(json.dumps(run_tick(force="--force" in sys.argv), default=str))
