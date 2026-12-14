"""Telegram digest: time helpers, strategy states, and the message layout (pure rendering is tested with synthetic snapshots; no network, no ledger writes)."""
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import pytest

from gold_unified import digest

ROOT = Path(r"C:\GOLD_UNIFIED")
IST = digest.IST
NOW = pd.Timestamp("2026-11-26 11:03", tz=IST)
KEYS = digest.STRATS


def utc(s):
    return datetime.fromisoformat(s).replace(tzinfo=timezone.utc)


def sig(side=-1, age_min=900, **kw):
    t = NOW - pd.Timedelta(minutes=age_min)
    d = dict(side=side, close_ist=t, age_min=age_min, entry=3476.37, stop=3587.74, detected_ist=t + pd.Timedelta(minutes=3), klass="VALID", portfolio="ACCEPTED", blocked=False, why="x", signal_id="s")
    d.update(kw)
    return d


def sv(key, status="WAITING", last=None, demo=None, lines=None, nxt="11:15"):
    return dict(key=key, label=digest.LABEL[key], status=status, last=last, demo=demo or dict(kind="none", text=""), lines=lines or [("Next scan", f"{nxt} IST")], next=nxt)


def snap(overrides=None, **kw):
    strategies = [sv(k) for k in KEYS]
    for o in (overrides or []):
        strategies[KEYS.index(o["key"])] = o
    d = dict(now_ist=NOW, price=3591.5, trend=(-1, -1, -1), account_last3="325", equity=9982.0, open_positions=0, health_ok=14, health_total=14, health_issues=[], strategies=strategies, next_update="12:00")
    d.update(kw)
    return d


def text(s):
    return "\n\n".join(digest.render(s))


# ---- helpers
def test_next_close_in_ist():
    assert digest.next_close_ist(utc("2026-11-26 05:16"), 15).strftime("%H:%M") == "11:00"
    assert digest.next_close_ist(utc("2026-11-26 05:16"), 240).strftime("%d %H:%M") == "26 11:30"


def test_next_update_follows_the_midnight_and_noon_schedule():
    assert digest.next_update_ist(pd.Timestamp("2026-11-26 11:03", tz=IST)) == "12:00"
    assert digest.next_update_ist(pd.Timestamp("2026-11-26 23:10", tz=IST)) == "00:00"
    assert digest.next_update_ist(pd.Timestamp("2026-11-26 12:00", tz=IST)) == "00:00"
    assert digest.next_update_ist(pd.Timestamp("2026-11-26 00:00", tz=IST)) == "12:00"


def test_h4b_phases_follow_the_frozen_session_rules():
    m = None
    assert digest.h4b_state(m, utc("2026-11-26 07:30"), set())["phase"] == "range"
    assert digest.h4b_state(m, utc("2026-11-26 09:00"), set())["phase"] == "window"
    assert digest.h4b_state(m, utc("2026-11-26 11:30"), set())["phase"] == "closed"
    assert digest.h4b_state(m, utc("2026-11-26 14:00"), set())["phase"] == "range"
    nxt = digest.h4b_state(m, utc("2026-11-26 18:00"), set())
    assert nxt["session"] == "London" and str(nxt["next_utc"]).startswith("2026-11-27 07:00")


def test_h4b_window_text_reports_range_position_and_volume():
    t = pd.date_range("2026-11-26 09:00", periods=60, freq="5min")
    d = pd.DataFrame(dict(time=t, open=100.0, high=101.0, low=99.0, close=100.0, spread=20, tick_volume=1000))
    d.loc[len(d) - 1, ["close", "tick_volume"]] = [102.0, 2500]
    m = digest.Market(None, None, None, None, d, 102.0, -1, -1, -1)
    txt = digest.h4b_window_text(m, dict(session="London", a=7 * 60, b=8 * 60))
    assert "99-101" in txt and "above" in txt and "x (needs >1.5x)" in txt
    assert "unavailable" in digest.h4b_window_text(digest.Market(None, None, None, None, None, 1.0, 0, 0, 0), dict(session="London", a=0, b=1))


# ---- status rules
def test_status_rules():
    none = dict(kind="none", text="")
    assert digest.status_of(None, none, False) == "WAITING"
    assert digest.status_of(None, none, True) == "ARMED"
    assert digest.status_of(sig(age_min=30), none, False) == "SIGNAL"                                            # fresh and not skipped
    assert digest.status_of(sig(age_min=30), dict(kind="skipped", text="x"), False) == "SKIPPED"                  # a skipped signal is never fresh/actionable
    assert digest.status_of(sig(age_min=900), dict(kind="skipped", text="x"), False) == "SKIPPED"                 # still on the board within 24 h
    assert digest.status_of(sig(age_min=3000), dict(kind="skipped", text="x"), False) == "WAITING"                # older than 24 h: history only
    assert digest.status_of(sig(age_min=60, blocked=True), none, False) == "BLOCKED"
    assert digest.status_of(sig(age_min=60), dict(kind="open", text="x"), False) == "OPEN"
    assert digest.status_of(sig(age_min=600), dict(kind="closed", text="x"), False) == "CLOSED"
    assert digest.status_of(sig(age_min=300), none, False) == "WAITING"                                           # older than 3 h and nothing else: not "fresh"


def test_readable_reason_rewords_the_freshness_gate_and_keeps_unknown_text():
    assert digest.readable_reason("signal is fresh: 23.4 min old, limit 20 min") == "signal exceeded the 20-minute freshness limit (23 min old when checked)"
    assert digest.readable_reason("news class acceptable: BLOCKED_NEWS") == "news class acceptable: BLOCKED_NEWS"


# ---- layout
NAMES = ("P6", "P9b", "S4", "S4N", "h4b", "h4pb")


def has_card(t, *labels, status=None):
    head = " · ".join(labels)
    return f"<b>{head} — {status}</b>" in t if status else f"<b>{head} — " in t


def test_order_header_alerts_overview_details_then_footer_under_the_chart():
    demo = dict(kind="skipped", text="skipped - signal exceeded the 20-minute freshness limit")
    s = snap([sv("S4", "SKIPPED", sig(), demo), sv("S4N", "SKIPPED", sig(), demo)])
    t = text(s)
    order = [t.index(x) for x in ("GOLD LIQUIDITY ALERTS", "IMPORTANT", "<pre>", "S4 · S4N — SKIPPED")]
    assert order == sorted(order)
    assert "Next update" not in t and "Shadow = recorded only" not in t                 # the footer sits under the charts, not in the text
    cap = digest.chart_caption(s)
    assert cap.startswith("📈 <b>H4</b> (top) · <b>M15</b> (bottom) · 11:03 IST") and cap.rstrip().endswith("Next update: 12:00 IST") and "Shadow = recorded only" in cap and "Demo = demo-account orders" in cap
    assert len(cap) <= 1000 and cap.count("\n") <= 3                                    # no explanatory paragraphs under the chart


def test_all_six_strategies_in_the_overview_and_the_details_with_no_signal():
    t = text(snap())
    pre = t.split("<pre>")[1].split("</pre>")[0].splitlines()
    assert [r.split()[0] for r in pre[1:]] == list(NAMES)
    assert has_card(t, "P6", "P9b", status="WAITING") and has_card(t, "S4", "S4N", status="WAITING") and has_card(t, "h4b", status="WAITING") and has_card(t, "h4pb", status="WAITING")
    assert "✅ No new signals or alerts." in t and "IMPORTANT" not in t
    assert t.startswith("📊 <b>GOLD LIQUIDITY ALERTS</b>\n26 Nov 2026 | 11:03 IST")
    assert "Trend: D1 ▼ | H1 ▼ | H4 ▼" in t and "Demo: Account …325 | 0.01 lot" in t and "Open positions: 0 | Equity: $9,982" in t and "System health: 14/14 checks OK" in t


def test_shared_details_are_not_repeated_for_p6_p9b_and_s4_s4n():
    lines = {"P6": [("Trend filter", "SELL only"), ("Requirements", "SL >= 1.5 ATR"), ("Last scan", "11:12"), ("Next scan", "11:30 IST")],
             "P9b": [("Trend filter", "SELL only"), ("Requirements", "SL >= 2.5 ATR"), ("Last scan", "11:12"), ("Next scan", "11:30 IST")],
             "S4": [("Condition", "SELL needs below 3426"), ("Other side", "BUY: above 4148"), ("Next H4 close", "11:30")],
             "S4N": [("Condition", "SELL needs below 3426"), ("Other side", "BUY: above 4148"), ("News now", "no blackout"), ("Next H4 close", "11:30")]}
    s = snap([sv(k, lines=v) for k, v in lines.items()])
    t = text(s)
    assert t.count("Trend filter: SELL only") == 1 and t.count("Last scan: 11:12") == 1 and t.count("Next scan: 11:30 IST") == 1
    assert t.count("Condition: SELL needs below 3426") == 1 and t.count("Other side:") == 1 and t.count("Next H4 close:") == 1
    assert "P6 Requirements: SL &gt;= 1.5 ATR" in t and "P9b Requirements: SL &gt;= 2.5 ATR" in t and t.count("S4N News now: no blackout") == 1


def test_a_family_is_split_when_its_members_are_in_different_states():
    s = snap([sv("P6", "SIGNAL", sig(age_min=10), dict(kind="none", text="no demo record")), sv("P9b", "WAITING")])
    t = text(s)
    assert has_card(t, "P6", status="SIGNAL") and has_card(t, "P9b", status="WAITING") and "P6 · P9b" not in t


def test_fresh_signal_is_green_and_actionable_with_the_four_facts_apart():
    s = snap([sv("S4", "SIGNAL", sig(age_min=12), dict(kind="none", text="no demo record"))])
    s["strategies"][2]["demo_limit"] = 20
    t = text(s)
    assert "🟢 <b>S4</b> SELL — FRESH SIGNAL" in t and "12 min ago" in t and has_card(t, "S4", status="SIGNAL") and "🟢 <b>S4 — SIGNAL</b>" in t
    card = t.split("<b>S4 — SIGNAL</b>")[1].split("\n\n")[0]
    for line in ("Signal: SELL | 26 Nov, 10:51 IST (12 min ago)", "Detected: 26 Nov, 10:54 IST", "Entry: 3476 | SL: 3588", "Shadow: valid, recorded", "Demo: no demo record", "Freshness: 12 min old, demo limit 20 min"):
        assert line in card, line


def test_expired_skipped_signal_is_red_not_actionable_and_s4_s4n_share_one_card():
    demo = dict(kind="skipped", text="skipped - signal exceeded the 20-minute freshness limit (23 min old when checked)")
    s = snap([sv("S4", "SKIPPED", sig(age_min=933), demo), sv("S4N", "SKIPPED", sig(age_min=933), demo)])
    for x in s["strategies"]:
        x["demo_limit"] = 20
    t = text(s)
    assert t.count("skipped by demo") == 1 and "<b>S4, S4N</b>" in t and "Not actionable." in t and "FRESH SIGNAL" not in t and "🟢" not in t
    assert "🔴 <b>S4 · S4N — SKIPPED</b>" in t and t.count("Last signal: SELL | 25 Nov, 19:30 IST (15 h ago)") == 1 and t.count("Detected:") == 1
    assert "Demo: skipped - signal exceeded the 20-minute freshness limit" in t and "Freshness: expired - 15 h old, demo limit 20 min" in t and "Shadow: valid, recorded" in t
    assert t.index("S4 · S4N — SKIPPED") < t.index("P6 · P9b — WAITING")
    assert "S4    SKIPPED SELL 25 Nov" in t and "S4N   SKIPPED SELL 25 Nov" in t


def test_cap_blocked_signal_is_orange():
    s = snap([sv("P6", "BLOCKED", sig(age_min=100, blocked=True, portfolio="CAP_BLOCKED"))])
    t = text(s)
    assert "🟠 <b>P6</b> SELL blocked (CAP_BLOCKED)" in t and "Shadow record only" in t and "🟠 <b>P6 — BLOCKED</b>" in t and "Shadow: valid, recorded, CAP_BLOCKED" in t


def test_armed_setup_is_yellow_and_not_a_signal():
    s = snap([sv("forward_h4pb_native", "ARMED", None, None, [("Setup", "open H4 candle touched EMA20 (3584)"), ("Condition", "SELL triggers only if this H4 candle closes below EMA20")], "11:30")])
    t = text(s)
    assert "🟡 <b>h4pb</b> armed: SELL triggers only if this H4 candle closes below EMA20. This is not a signal." in t
    assert "Pending SELL" in t and "FRESH SIGNAL" not in t and "🟡 <b>h4pb — ARMED</b>" in t and "🟢" not in t


def test_open_and_closed_trades():
    s = snap([sv("S4", "OPEN", sig(age_min=100), dict(kind="open", text="order OPEN | entry 3476 | SL 3588 | TP 3200")),
              sv("P6", "CLOSED", sig(age_min=600), dict(kind="closed", text="order CLOSED (TP) | +25.00 USD"))], open_positions=1)
    t = text(s)
    assert "🔵 <b>S4 — OPEN</b>" in t and "demo order OPEN" in t and "Open positions: 1" in t
    assert "✅ <b>P6 — CLOSED</b>" in t and "Demo: order CLOSED (TP) | +25.00 USD" in t
    assert "CLOSED" not in t.split("IMPORTANT")[1].split("<pre>")[0]                # a closed trade is history, not an alert


def test_system_health_warning_and_error():
    s = snap(health_ok=13, health_total=14, health_issues=[("GOLD_UNIFIED_P6_Hourly", "WARN")])
    t = text(s)
    assert "System health: 13/14 checks OK" in t and "⚠️ Issue: GOLD_UNIFIED_P6_Hourly" in t and "IMPORTANT" not in t          # a warning stays in the header only
    e = text(snap(health_ok=13, health_total=14, health_issues=[("ledger", "ERROR")]))
    assert "❌ Issue: ledger" in e and "❌ <b>System ERROR</b>: ledger" in e


def test_missing_optional_data_still_renders_everything():
    s = snap(equity=None, open_positions=None, health_ok=None, health_total=None, account_last3="n/a")
    s["strategies"][2]["lines"] = [("Data", "n/a (KeyError)")]
    t = text(s)
    assert "Equity: n/a" in t and "Open positions: n/a" in t and "System health: n/a" in t and "Account …n/a" in t and "Data: n/a (KeyError)" in t
    assert has_card(t, "P6", "P9b") and has_card(t, "S4", "S4N") and has_card(t, "h4b") and has_card(t, "h4pb")
    pre = t.split("<pre>")[1].split("</pre>")[0].splitlines()
    assert len(pre) == 7


def test_html_special_characters_are_escaped():
    bad = "<script>alert(1)</script> & 'x' > 3"
    s = snap([sv("S4", "SKIPPED", sig(), dict(kind="skipped", text="skipped - " + bad), lines=[("Cond<", bad)])], health_issues=[("name<b>", "WARN")])
    t = text(s)
    assert "<script>" not in t and "&lt;script&gt;" in t and "&amp;" in t and "name&lt;b&gt;" in t and "Cond&lt;" in t
    import re
    assert not re.search(r"<(?!/?(b|i|pre)>)", t)


def test_mobile_width_and_length_handling():
    t = text(snap())
    pre = t.split("<pre>")[1].split("</pre>")[0].splitlines()
    assert all(len(r) <= 34 for r in pre) and len(pre) == 7
    assert max(len(line) for line in t.splitlines() if "<pre>" not in line and "</pre>" not in line and "IMPORTANT" not in line) <= 100
    big = snap([sv("forward_h4b_native", "WAITING", None, None, [("Check", "x" * 300 + str(i)) for i in range(30)])])
    parts = digest.render(big)
    assert len(parts) >= 2 and all(len(p) <= digest.LIMIT for p in parts)
    joined = "\n\n".join(parts)
    assert has_card(joined, "P6", "P9b") and has_card(joined, "S4", "S4N") and has_card(joined, "h4b") and has_card(joined, "h4pb")
    assert all(f"{'x' * 300}{i}" in joined for i in range(30))
    assert joined.count("GOLD LIQUIDITY ALERTS") == 1                                # the header is not repeated in every message
    assert digest.pack(["a" * 50, "b" * 50, "c" * 50], limit=60) == ["a" * 50, "b" * 50, "c" * 50]
    assert digest.pack(["l1\nl2\nl3\nl4"], limit=5) == ["l1\nl2", "l3\nl4"]


def test_a_duplicate_chart_is_never_sent_twice():
    a, b = b"\x89PNG-one", b"\x89PNG-two"
    assert digest.unique_images([a, a, b, a, b]) == [a, b]
    assert digest.unique_images([]) == []


def test_chart_inputs_are_unchanged():
    if not (digest.ROOT / "data" / "gold" / "D1.parquet").exists():
        pytest.skip("needs the local market data (data/gold), which git does not keep")
    m = digest.load_market()
    s = digest.s4_levels(m)
    assert s["hh"] == float(m.h4.high.iloc[-80:].max()) and s["ll"] == float(m.h4.low.iloc[-80:].min())              # Donchian-80 levels as before
    p1, _ = digest.render_chart(m, datetime.now(timezone.utc))
    p2, _ = digest.render_chart(m, datetime.now(timezone.utc))
    assert p1 == p2 and p1[:8] == b"\x89PNG\r\n\x1a\n"                                                               # deterministic: the same picture for the same data


def test_the_live_digest_builds_and_each_part_fits_telegram():
    if not (digest.ROOT / "data" / "gold" / "D1.parquet").exists():
        pytest.skip("needs the local market data (data/gold), which git does not keep")
    parts, png, cap = digest.build()
    assert all(len(p) < 4096 for p in parts) and len(cap) <= 1000 and png[:8] == b"\x89PNG\r\n\x1a\n"
    t = "\n\n".join(parts)
    assert has_card(t, "P6", "P9b") and has_card(t, "S4", "S4N") and has_card(t, "h4b") and has_card(t, "h4pb")
    assert has_card(t, "S4BTC") and "BTC: " in t                                                            # the BTC demo is part of the live message
    assert "Next update" in cap


def test_demo_info_reads_the_real_ledger_spellings_and_missing_values(tmp_path):
    import sqlite3
    db = tmp_path / "d.db"
    c = sqlite3.connect(db)
    c.executescript("""CREATE TABLE decisions (id INTEGER PRIMARY KEY AUTOINCREMENT, ts_utc TEXT, signal_id TEXT, strategy TEXT, decision TEXT, reasons TEXT, checks TEXT);
    CREATE TABLE trades (ticket INTEGER, signal_id TEXT, status TEXT, open_price REAL, sl_current REAL, tp_current REAL, net_pnl REAL, exit_reason TEXT);""")
    c.execute("INSERT INTO trades VALUES (1,'open1','OPEN',3575.2,3614.33,3457.56,NULL,NULL)")
    c.execute("INSERT INTO trades VALUES (2,'closed1','CLOSED',3500,3550,3300,NULL,NULL)")
    c.execute("INSERT INTO trades VALUES (3,'closed2','CLOSED',3500,3550,3300,25.5,'TP')")
    c.execute("INSERT INTO decisions (signal_id, decision, reasons) VALUES ('acc1','ACCEPT','[\"all pre-trade checks passed\"]')")
    c.execute("INSERT INTO decisions (signal_id, decision, reasons) VALUES ('rej1','REJECT','[\"signal is fresh: 23.4 min old, limit 20 min\"]')")
    c.commit()
    c.close()
    assert digest.demo_info("open1", db) == dict(kind="open", text="order OPEN | entry 3575 | SL 3614 | TP 3458")
    assert digest.demo_info("closed1", db)["text"] == "order CLOSED (n/a) | n/a USD"                           # a missing P&L never breaks the message
    assert digest.demo_info("closed2", db)["text"] == "order CLOSED (TP) | +25.50 USD"
    assert digest.demo_info("rej1", db)["kind"] == "skipped" and "20-minute freshness limit" in digest.demo_info("rej1", db)["text"]
    assert digest.demo_info("acc1", db)["kind"] == "none" and digest.demo_info("nothing", db)["text"] == "no demo record"


def test_open_trade_card_has_no_false_expiry_and_labels_the_next_setup():
    s = snap([sv("forward_h4pb_native", "OPEN", sig(age_min=22), dict(kind="open", text="order OPEN | entry 3575 | SL 3614 | TP 3458"), [("Setup", "waiting for EMA20"), ("Condition", "close below")], "15:30")])
    s["strategies"][5]["demo_limit"] = 20
    t = text(s)
    card = t.split("<b>h4pb — OPEN</b>")[1].split("\n\n")[0]
    assert "Freshness" not in card and "expired" not in card and "Next setup: waiting for EMA20" in card and "Next condition: close below" in card and "\nSetup:" not in card


# ---- BTC (demo S4) in the digest
def btc_sv(status="WAITING", last=None, demo=None, lines=None):
    return dict(key="S4_BTC", label="S4BTC", status=status, last=last, demo=demo or dict(kind="none", text=""), lines=lines or [("Price", "60,917 (H4 close)"), ("Condition", "SELL breakout needs an H4 close below 55,162 (-5,756)")],
                next="19:30", demo_limit=20, no_shadow=True, since="26 Nov")


def test_btc_is_listed_after_the_gold_strategies_with_its_own_card():
    s = snap(btc_price=60917.0, btc_open=0)
    s["strategies"].append(btc_sv())
    t = text(s)
    pre = t.split("<pre>")[1].split("</pre>")[0].splitlines()
    assert [r.split()[0] for r in pre[1:]] == list(NAMES) + ["S4BTC"] and all(len(r) <= 34 for r in pre)
    assert has_card(t, "S4BTC", status="WAITING") and "Signal: none since 26 Nov" in t and "BTC: 60,917 (H4 close, demo S4 only)" in t
    assert "Shadow" not in t.split("<b>S4BTC — WAITING</b>")[1].split("\n\n")[0]                           # BTC has no shadow ledger


def test_a_btc_open_trade_is_an_alert_and_counts_in_open_positions():
    last = sig(side=-1, age_min=45)
    s = snap([], btc_price=60917.0, btc_open=1, open_positions=1)
    s["strategies"].append(btc_sv("OPEN", last, dict(kind="open", text="order OPEN | entry 60900 | SL 63000 | TP 39900")))
    t = text(s)
    assert "🔵 <b>S4BTC</b> SELL — demo order OPEN" in t and "Open positions: 1 (BTC 1)" in t
    card = t.split("<b>S4BTC — OPEN</b>")[1].split("\n\n")[0]
    assert "Demo: order OPEN | entry 60900" in card and "Shadow" not in card and "Freshness" not in card


def test_btc_tick_problems_show_as_a_health_issue_and_gold_is_unaffected():
    s = snap(health_issues=[("BTC demo not approved (config/BTC_DEMO_APPROVAL.txt)", "WARN")])
    t = text(s)
    assert "⚠️ Issue: BTC demo not approved (config/BTC_DEMO_APPROVAL.txt)" in t and "IMPORTANT" not in t
    assert "S4BTC" not in text(snap())                                                                   # without BTC data the gold message is exactly as before


def test_btc_status_reads_its_own_files(tmp_path, monkeypatch):
    import sqlite3
    from btc_demo import status as bs
    monkeypatch.setattr(bs, "LEDGER", tmp_path / "l.db")
    monkeypatch.setattr(bs, "HEARTBEAT", tmp_path / "hb.json")
    monkeypatch.setattr(bs, "STORE", tmp_path / "missing.parquet")
    now = datetime(2026, 11, 26, 11, 0, tzinfo=timezone.utc)
    assert bs.tick_issue(now) == ("BTC demo tick has never run", "WARN") and bs.store_levels() is None and bs.last_signal() is None and bs.open_count() == 0
    (tmp_path / "hb.json").write_text(json.dumps({"utc": "2026-11-26T10:58:00+00:00", "state": "sleeping"}))
    assert bs.tick_issue(now) is None
    (tmp_path / "hb.json").write_text(json.dumps({"utc": "2026-11-26T10:30:00+00:00", "state": "sleeping"}))
    assert bs.tick_issue(now)[0].startswith("BTC demo tick stale")
    (tmp_path / "hb.json").write_text(json.dumps({"utc": "2026-11-26T10:58:00+00:00", "state": "idle_not_approved"}))
    assert "not approved" in bs.tick_issue(now)[0]
    c = sqlite3.connect(tmp_path / "l.db")
    c.executescript("CREATE TABLE signals_seen (signal_id TEXT, ts_utc TEXT, strategy TEXT, direction INTEGER, bar_time TEXT, entry_ref REAL, sl REAL); CREATE TABLE trades (status TEXT);")
    c.execute("INSERT INTO signals_seen VALUES ('x','2026-11-26T10:00:00+00:00','S4_BTC',-1,'2026-11-26 08:00:00',60900,63000)")
    c.execute("INSERT INTO trades VALUES ('OPEN')")
    c.execute("INSERT INTO trades VALUES ('CLOSED')")
    c.commit()
    c.close()
    assert bs.last_signal()["signal_id"] == "x" and bs.open_count() == 1


# ---- live trades block
def lt(**kw):
    d = dict(label="h4pb", side="SELL", market="GOLD", entry=3575.2, now=3566.2, usd=8.97, r=0.23, sl=3614.3, tp=3457.6, age_min=336, price_age_min=1)
    d.update(kw)
    return d


def test_live_trades_block_is_short_and_replaces_the_open_alert():
    s = snap([sv("forward_h4pb_native", "OPEN", sig(age_min=336), dict(kind="open", text="order OPEN | entry 3575 | SL 3614 | TP 3458"))])
    s["live_trades"] = [lt(), lt(label="S4BTC", side="BUY", market="BTCUSD", entry=60900.0, now=61200.0, usd=3.0, r=0.14, sl=57800.0, tp=None, age_min=95)]
    t = text(s)
    assert "📌 <b>LIVE TRADES</b>" in t and "🔴 <b>h4pb</b> SELL GOLD · open 5 h" in t and "<b>+$8.97 (+0.23R)</b> · 3,575 → 3,566 · SL 3,614 · TP 3,458" in t
    assert "🟢 <b>S4BTC</b> BUY BTCUSD" in t and "TP trailing" in t
    assert "demo order OPEN" not in t                                                        # open trades are shown once, in the live block
    assert t.index("LIVE TRADES") < t.index("<pre>")
    assert text(snap([sv("forward_h4pb_native", "OPEN", sig(age_min=336), dict(kind="open", text="order OPEN | entry 3575 | SL 3614 | TP 3458"))])).count("demo order OPEN") == 1      # without live data the alert stays


def test_live_trades_without_a_price_or_with_an_old_one():
    s = snap()
    s["live_trades"] = [lt(now=None, usd=None, r=None, price_age_min=None), lt(price_age_min=42, usd=-3.5, r=-0.1)]
    t = text(s)
    assert "<b>P/L n/a</b> · 3,575 → n/a" in t and "<b>−$3.50 (-0.10R)</b>" in t and "price 42 min old" in t


def test_live_trades_reads_both_ledgers_and_the_live_prices(tmp_path, monkeypatch):
    import sqlite3
    cols = "(strategy TEXT, symbol TEXT, market TEXT, direction INTEGER, lots REAL, open_time TEXT, open_price REAL, sl_initial REAL, sl_current REAL, tp_current REAL, protective_tp INTEGER, usd_per_price_unit REAL, status TEXT)"
    for name, row in (("demo.db", ("forward_h4pb_native", "GOLD.i#", "GOLD", -1, 0.01, "2026-11-26T06:06:55+00:00", 3575.2, 3614.33, 3614.33, 3457.56, 0, 100.0, "OPEN")),
                      ("btc.db", ("S4_BTC", "BTCUSD#", "BTCUSD", 1, 0.01, "2026-11-26T10:00:00+00:00", 60900.0, 57800.0, 57800.0, 90000.0, 1, 1.0, "OPEN"))):
        c = sqlite3.connect(tmp_path / name)
        c.execute(f"CREATE TABLE trades {cols}")
        c.execute("INSERT INTO trades VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", row)
        c.commit()
        c.close()
    (tmp_path / "reports" / "trade_charts").mkdir(parents=True)
    (tmp_path / "reports" / "trade_charts" / "live.json").write_text(json.dumps(dict(prices=dict(GOLD=dict(bid=3566.0, ask=3566.5, time="2026-11-26T11:00:00+00:00"), BTCUSD=dict(bid=61200.0, ask=61215.0, time="2026-11-26T11:00:00+00:00")))))
    monkeypatch.setattr(digest, "ROOT", tmp_path)
    monkeypatch.setattr(digest, "_rows", lambda db, sql, args=(): [dict(zip([c.split()[0].strip(", ") for c in sql[7:sql.index(" FROM")].split(",")], r)) for r in
                                                                    __import__("sqlite3").connect(db).execute(sql).fetchall()])
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "demo_ledger.db").write_bytes((tmp_path / "demo.db").read_bytes())
    import btc_demo
    monkeypatch.setattr(btc_demo, "LEDGER", tmp_path / "btc.db")
    out = digest.live_trades(datetime(2026, 11, 26, 11, 5, tzinfo=timezone.utc))
    g = [x for x in out if x["market"] == "GOLD"][0]
    b = [x for x in out if x["market"] == "BTCUSD"][0]
    assert g["side"] == "SELL" and abs(g["usd"] - (3575.2 - 3566.5) * 1.0) < 1e-6 and g["tp"] == 3457.56 and g["label"] == "h4pb"                    # a SELL is marked against the ask
    assert b["side"] == "BUY" and abs(b["usd"] - 300.0 * 0.01) < 1e-6 and b["tp"] is None and b["label"] == "S4BTC" and b["price_age_min"] == 5          # a BUY against the bid; protective TP is not a target


def test_the_digest_renders_for_random_and_hostile_snapshots():
    """A crash in the renderer would suppress the whole 3-hourly digest. 400 random snapshots (missing prices, odd statuses, hostile text): it always renders, balanced HTML, each part under the limit."""
    import random
    import string
    from html.parser import HTMLParser
    rng = random.Random(11)

    class V(HTMLParser):
        def __init__(self):
            super().__init__()
            self.st, self.err = [], []

        def handle_starttag(self, t, a):
            self.st.append(t)

        def handle_endtag(self, t):
            if not self.st or self.st[-1] != t:
                self.err.append(t)
            else:
                self.st.pop()
    junk = lambda: "".join(rng.choice(string.printable) for _ in range(rng.randint(0, 40)))
    for _ in range(400):
        sts = []
        for key in list(digest.STRATS) + ["S4_BTC"]:
            age = rng.choice([1, 50, 300, 2000, 5000])
            last = rng.choice([None, sig(age_min=age, entry=rng.choice([None, 3500.5]), stop=rng.choice([None, 0, 3400.0]), detected_ist=rng.choice([None, NOW]), klass=rng.choice(["", "VALID", junk()]))])
            demo = rng.choice([dict(kind="none", text=""), dict(kind="open", text=junk()), dict(kind="closed", text=junk()), dict(kind="skipped", text="skipped - " + junk())])
            sts.append(dict(key=key, label=digest.LABEL.get(key, "S4BTC"), status=digest.status_of(last, demo, rng.random() < .2), last=last, demo=demo, lines=[(junk()[:10] or "k", junk()) for _ in range(rng.randint(0, 5))],
                            next=rng.choice(["11:30", "n/a", junk()[:5]]), demo_limit=rng.choice([None, 20]), no_shadow=key == "S4_BTC"))
        s = snap(account_last3=junk()[:3], equity=rng.choice([None, 9982.0]), open_positions=rng.choice([None, 0, 3]), health_ok=rng.choice([None, 14]), health_total=rng.choice([None, 15]),
                 health_issues=[(junk(), rng.choice(["WARN", "ERROR"])) for _ in range(rng.randint(0, 3))], btc_price=rng.choice([None, 6e4]), btc_open=rng.choice([0, 1]),
                 live_trades=[lt(label=junk()[:6], now=rng.choice([None, 3510.0]), usd=rng.choice([None, -3.2]), r=rng.choice([None, 0.2]), tp=rng.choice([None, 3600]), price_age_min=rng.choice([None, 3, 99])) for _ in range(rng.randint(0, 3))])
        s["strategies"] = sts
        parts = digest.render(s)
        v = V()
        v.feed("\n".join(parts))
        v.close()
        assert not v.err and not v.st and all(len(p) <= 4096 for p in parts)


def test_a_bad_value_in_one_card_does_not_remove_the_rest_of_the_digest(monkeypatch):
    monkeypatch.setattr(digest, "family_cards", lambda snap: (_ for _ in ()).throw(TypeError("boom")))
    t = "\n\n".join(digest.render(snap()))
    assert "GOLD LIQUIDITY ALERTS" in t and "details unavailable (TypeError)" in t and t.count("details unavailable") == 6 and "<pre>" in t
