"""Static shadow dashboard (reports/dashboard.html) from the ledger and the latest health results. No server, no secrets, no orders.
The previous version of this script is kept in work/make_dashboard_v1_backup.py."""
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(r"C:\GOLD_UNIFIED")
sys.path.insert(0, str(ROOT))
from gold_unified.site import shadow_page  # noqa: E402
from gold_unified.store import Ledger  # noqa: E402

led = Ledger(ROOT / "data" / "ledger.db")
doc = shadow_page.render(led, ROOT / "data" / "ledger.db", generated=datetime.now())
(ROOT / "reports" / "dashboard.html").write_text(doc, encoding="utf-8")
print("dashboard written")
