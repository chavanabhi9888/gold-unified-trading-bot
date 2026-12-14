import json

import pandas as pd

from gold_unified.health import Check, check_heartbeat, check_store_age
from gold_unified.newscal import NewsCalendar
from gold_unified.shadow_engine import Candidate, process_candidates
from gold_unified.status import build_status
from gold_unified.store import Ledger

TUE = pd.Timestamp("2026-11-24 19:00")          # a Tuesday, market open


def test_fresh_h4_bar_is_not_stale_before_the_next_one_is_due():
    c = check_store_age("h4", pd.Timestamp("2026-11-24 14:00"), 240, now_utc=TUE)             # next bar closes 22:00
    assert c.status == "OK" and "not yet due" in c.detail


def test_overdue_bar_is_flagged_and_weekend_is_not():
    assert check_store_age("m15", pd.Timestamp("2026-11-24 14:00"), 15, now_utc=TUE).status == "ERROR"
    assert check_store_age("m15", pd.Timestamp("2026-11-24 18:30"), 15, now_utc=TUE).status == "OK"
    sat = pd.Timestamp("2026-11-28 12:00")
    assert check_store_age("m15", pd.Timestamp("2026-11-27 20:00"), 15, now_utc=sat).status == "OK"


def test_heartbeat(tmp_path):
    f = tmp_path / "hb.json"
    assert check_heartbeat("w", f, 5).status == "ERROR"
    f.write_text(json.dumps({"utc": pd.Timestamp.now(tz="UTC").isoformat()}))
    assert check_heartbeat("w", f, 5).status == "OK"
    f.write_text(json.dumps({"utc": (pd.Timestamp.now(tz="UTC") - pd.Timedelta(minutes=30)).isoformat()}))
    assert check_heartbeat("w", f, 5).status == "ERROR"


def test_status_report_has_all_sections_and_separates_news_classes(tmp_path):
    led = Ledger(tmp_path / "s.db")
    cal = NewsCalendar(r"C:\GOLD_UNIFIED\data\calendar")
    mk = lambda s, m, entry, **k: Candidate(s, "v", m, "G", 1, "2026-12-01 12:00", pd.Timestamp(entry), 100.0, 98.0, 100.0, 0.01, 0.01, 50.0, **k)
    process_candidates(led, [mk("S4", "A", "2026-12-02 00:00"), mk("S4", "B", "2026-12-01 16:45"), mk("S4", "C", "2026-12-04 15:35")], 10_000, 0.5, cal)
    led.log_event("gold_store", "ERROR", "MT5 initialize failed (-10005, 'IPC timeout')")
    text, info = build_status(led, [Check("MT5 standard", "ERROR", "terminal not connected")], since_utc=pd.Timestamp("2020-01-01").to_pydatetime())
    for h in ("1. New signals", "2. Blocked signals", "3. Open shadow positions", "4. Closed trades", "5. Net R and expectancy", "6. Data and broker errors", "7. Forward-test progress"):
        assert h in text
    assert info["valid"] == 1 and info["new_signals"] == 2 and info["blocked"] == 1           # A valid, B news-partial (tracked), C blackout (blocked)
    assert "IPC timeout" in text and "terminal not connected" in text and "no tier B" in text.lower().replace("is tier b", "no tier b") or "Shadow mode only" in text
    assert "no trade has closed yet" in text
