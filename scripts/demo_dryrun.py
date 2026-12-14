"""DRY RUN of the demo pipeline's heavy path WITHOUT placing orders and WITHOUT needing approval: runs the frozen strategies for the chosen timeframes,
converts the signals, and evaluates every pre-trade gate against the live demo account quotes (read-only), printing what WOULD happen.
Uses a throw-away in-memory ledger; nothing is written to the demo ledger. Usage: python demo_dryrun.py [M15,H4,D1]"""
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(r"C:\GOLD_UNIFIED")
sys.path.insert(0, str(ROOT))
import MetaTrader5 as mt5  # noqa: E402
from gold_unified.demo.config import load_config, verify_account  # noqa: E402
from gold_unified.demo.ledger import DemoLedger  # noqa: E402
from gold_unified.demo.pipeline import _collect  # noqa: E402
from gold_unified.demo.safety import evaluate_gates  # noqa: E402
from gold_unified.newscal import NewsCalendar  # noqa: E402

tfs = (sys.argv[1] if len(sys.argv) > 1 else "H4,D1").split(",")
cfg = load_config()
led = DemoLedger(":memory:")
cal = NewsCalendar(ROOT / "data" / "calendar")
sigs = []
for tf in tfs:
    got = _collect(tf, cfg, cal, led)
    print(f"[{tf}] frozen strategies produced {len(got)} signal(s)")
    sigs += got
assert mt5.initialize(path=cfg.terminal_path), mt5.last_error()
print("account:", verify_account(mt5, cfg))
now = datetime.now(timezone.utc)
for s in sigs:
    checks, plan = evaluate_gates(mt5, cfg, led, s, now)
    bad = [c for c in checks if not c["ok"]]
    print(f"  {s.strategy} {s.symbol} {'BUY' if s.direction > 0 else 'SELL'} signal {s.bar_time}: " + ("WOULD PLACE" if not bad and plan else "WOULD REJECT: " + "; ".join(f"{c['check']} ({c['detail']})" for c in bad)))
mt5.shutdown()
print("dry run complete: no order was placed, nothing was recorded")
