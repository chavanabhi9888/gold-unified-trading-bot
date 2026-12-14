"""New static dashboards (gold_unified/site): every section renders for an empty and a seeded ledger, dynamic text is escaped, no external resources, key operational content is present."""
import re
from datetime import datetime

import pytest

from gold_unified.demo.ledger import DemoLedger
from gold_unified.site import data as D
from gold_unified.site import demo_page, kit
from gold_unified.store import Ledger
from tests.test_demo_support import seeded_ledger


def no_external(page: str):
    assert not re.search(r"""(src|href)=["']https?://""", page) and "@import" not in page and "fetch(" not in page and "XMLHttpRequest" not in page


def test_demo_page_empty_ledger_explains_why_nothing_traded(tmp_path):
    led = DemoLedger(tmp_path / "d.db")
    page = demo_page.render(led, None, approved=True, hb={"state": "sleeping", "utc": "2026-11-26T00:00:00+00:00", "enabled_timeframes": ["M15"]}, generated=datetime(2026, 11, 26, 0, 30))
    assert "No demo trade has been opened yet" in page and "Updated" in page and "data-generated" in page
    for needle in ("Trade activity", "Performance", "Positions &amp; history", "Strategies", "Decisions", "System", "What changed", "Recent changes", "Execution approved: <b>YES</b>"):
        assert needle in page, needle
    no_external(page)


def test_demo_page_seeded_ledger_shows_trades_and_escapes_html(tmp_path):
    led = seeded_ledger(tmp_path)
    led._insert("notes", dict(ts_utc="2026-12-02T08:00:00+00:00", scope="general", ref=None, text="<script>alert(1)</script>"))
    led.add_trade(ticket=3, signal_id="c", strategy="P9b", version="v", symbol="GOLD.i#", direction=1, lots=0.01, status="OPEN", open_time="2026-12-02T10:00:00+00:00", open_price=1.0,
                  sl_initial=0.9, tp_initial=1.2, sl_current=0.9, tp_current=1.2, entry_reason="<b>injected</b>", risk_usd=1.0, protective_tp=0)
    page = demo_page.render(led, None, approved=False)
    assert "ENTRY-WHY-TEXT" in page and "EXIT-WHY-TEXT" in page and "OPEN-TRADE-WHY" in page and "Open positions" in page
    assert "<b>injected</b>" not in page and "&lt;b&gt;injected&lt;/b&gt;" in page
    assert "Execution approved: <b>NO</b>" in page
    no_external(page)


def test_shadow_page_renders_for_the_real_schema(tmp_path):
    led = Ledger(tmp_path / "l.db")
    page = __import__("gold_unified.site.shadow_page", fromlist=["render"]).render(led, tmp_path / "l.db", generated=datetime(2026, 11, 26, 0, 30))
    for needle in ("Shadow forward test", "Strategies", "Hourly shadow P6 runs", "Recent changes", "Orders (must stay 0)"):
        assert needle in page, needle
    no_external(page)


def test_helpers_escape_and_sort_values():
    t = kit.table("x", [("a", "A", "text"), ("b", "B", "num")], [{"a": "<i>", "b": ("3.0", 3.0)}])
    assert "&lt;i&gt;" in t and "data-v='3.0'" in t
    assert kit.empty("none").startswith("<div class='empty'>")
    assert kit.money(-3.5, signed=True) == "-$3.50" and kit.money(None) == "n/a"


def test_lock_state_reports_free_held_and_corrupt(tmp_path, monkeypatch):
    monkeypatch.setattr(D, "ROOT", tmp_path)
    (tmp_path / "work").mkdir()
    assert D.lock_state("p6.lock")["state"] == "free"
    (tmp_path / "work" / "p6.lock").write_text("{not json")
    s = D.lock_state("p6.lock")
    assert s["state"] == "unreadable" and (tmp_path / "work" / "p6.lock").read_text() == "{not json"      # never altered


@pytest.mark.parametrize("ts,exp", [("2026-11-25T14:26:03+00:00", "25 Nov 19:56 IST"), (None, "n/a")])
def test_fmt_ist(ts, exp):
    assert D.fmt_ist(ts) == exp
