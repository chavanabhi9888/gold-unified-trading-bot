"""Adds a manual observation / improvement note to the demo ledger (shown on the demo dashboard and in the reports).
Usage: python demo_note.py "text" [--scope trade|strategy|general] [--ref TICKET_OR_STRATEGY]"""
import sys
from pathlib import Path

ROOT = Path(r"C:\GOLD_UNIFIED")
sys.path.insert(0, str(ROOT))
from gold_unified.demo.ledger import DemoLedger  # noqa: E402

a = sys.argv[1:]
if not a or a[0].startswith("--"):
    sys.exit('usage: python demo_note.py "text" [--scope trade|strategy|general] [--ref REF]')
arg = lambda k, d=None: a[a.index(k) + 1] if k in a else d
DemoLedger(ROOT / "data" / "demo_ledger.db").add_note(arg("--scope", "general"), a[0], arg("--ref"))
print("note saved")
