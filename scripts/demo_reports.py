"""Writes the demo performance reports and the demo dashboard. Usage: python demo_reports.py [daily|weekly|monthly|auto|dashboard]
auto = daily every time, plus weekly on Sundays and monthly on the last day of the month (IST). Reads the demo ledger and (read-only) the shadow ledger."""
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(r"C:\GOLD_UNIFIED")
sys.path.insert(0, str(ROOT))
from gold_unified.demo.config import check_approval, load_config  # noqa: E402
from gold_unified.site import demo_page  # noqa: E402
from gold_unified.demo.ledger import DemoLedger  # noqa: E402
from gold_unified.demo.reports import IST, period_report  # noqa: E402

mode = sys.argv[1] if len(sys.argv) > 1 else "auto"
led = DemoLedger(ROOT / "data" / "demo_ledger.db")
shadow = ROOT / "data" / "ledger.db"
out = ROOT / "reports" / "demo"
out.mkdir(parents=True, exist_ok=True)
now = datetime.now(timezone.utc)
n = now.astimezone(IST)
todo = []
if mode in ("daily", "auto"):
    todo.append("daily")
if mode == "weekly" or (mode == "auto" and n.weekday() == 6):
    todo.append("weekly")
if mode == "monthly" or (mode == "auto" and (n + timedelta(days=1)).month != n.month):
    todo.append("monthly")
for p in todo:
    text = period_report(led, p, now, shadow)
    stamp = n.strftime("%Y%m%d") if p == "daily" else n.strftime("%Y-W%W") if p == "weekly" else n.strftime("%Y-%m")
    (out / f"DEMO_{p.upper()}_{stamp}.md").write_text(text, encoding="utf-8")
    (out / f"DEMO_{p.upper()}_latest.md").write_text(text, encoding="utf-8")
    print("written", p, stamp)
try:
    cfg = load_config()
    approved = check_approval(cfg)[0]
except Exception:
    approved = None
hb = ROOT / "reports" / "status" / "demo_heartbeat.json"
cfg = None
try:
    cfg = load_config()
except Exception:
    pass
(ROOT / "reports" / "demo_dashboard.html").write_text(demo_page.render(led, shadow, cfg=cfg, approved=approved, hb=json.loads(hb.read_text()) if hb.exists() else None, generated=datetime.now()), encoding="utf-8")
print("dashboard written: reports/demo_dashboard.html")
