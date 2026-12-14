import csv
import json

from gold_unified.mirror_h4b import sync, sync_h4pb
from gold_unified.newscal import NewsCalendar
from gold_unified.store import Ledger

CAL = NewsCalendar(r"C:\GOLD_UNIFIED\data\calendar")
FIELDS = ["utc", "event", "bar_time", "side", "price", "sl", "tp", "lots", "risk_money", "ticket", "R", "pnl", "note"]


def write(d, rows):
    (d / "state.json").write_text(json.dumps({"start_equity": 10000.0, "trades": 0, "total_R": 0.0, "start_server_time": "2026-11-20 23:57:59"}), encoding="utf-8")
    with open(d / "ledger.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, FIELDS); w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in FIELDS})


def test_missing_ledger_is_normal(tmp_path):
    led = Ledger(tmp_path / "l.db")
    out = sync(led, CAL, tmp_path)
    assert out["missing_ledger"] and led.count("signals") == 0


def test_order_reject_and_close_are_mirrored_once(tmp_path):
    write(tmp_path, [
        dict(utc="2026-12-02 10:00:00", event="ORDER", bar_time="2026-12-02 12:05:00", side="BUY", price="3650.1", sl="3640.1", tp="3680.1", lots="0.2", risk_money="100", ticket="777"),
        dict(utc="2026-12-02 11:00:00", event="REJECT", bar_time="2026-12-02 13:00:00", side="SELL", price="3649", sl="3660", note="cost filter: 18% of stop"),
        dict(utc="2026-12-02 15:00:00", event="CLOSED", ticket="777", price="3680.1", R="3.0", pnl="300", note="tp"),
    ])
    led = Ledger(tmp_path / "l.db")
    out = sync(led, CAL, tmp_path)
    assert out["orders"] == 1 and out["rejects"] == 1 and out["closed"] == 1
    rows = {r["signal_class"]: r for r in led.all_signals()}
    assert rows["REJECTED_BY_BOT"]["status"] == "blocked" and "cost filter" in rows["REJECTED_BY_BOT"]["block_reason"]
    order = [r for r in led.all_signals() if r["strategy"] == "forward_h4b" and r["status"] == "closed"][0]
    assert order["portfolio_status"] == "ACCEPTED" and abs(order["risk_pct"] - 1.0) < 1e-9
    assert led.shadow_results()[0]["r_net"] == 3.0
    again = sync(led, CAL, tmp_path)
    assert again == {**again, "orders": 0, "rejects": 0, "closed": 0} and led.count("signals") == 2


def test_open_mirrored_order_counts_toward_caps(tmp_path):
    write(tmp_path, [dict(utc="2026-12-02 10:00:00", event="ORDER", bar_time="2026-12-02 12:05:00", side="SELL", price="3650", sl="3660", lots="0.2", risk_money="100", ticket="9")])
    led = Ledger(tmp_path / "l.db")
    sync(led, CAL, tmp_path)
    held = led.held_positions()
    assert len(held) == 1 and held[0]["strategy"] == "forward_h4b" and held[0]["group"] == "METALS" and abs(held[0]["risk_pct"] - 1.0) < 1e-9


def test_h4pb_is_mirrored_as_its_own_strategy_without_touching_h4b(tmp_path):
    write(tmp_path, [dict(utc="2026-12-02 10:00:00", event="ORDER", bar_time="2026-12-02 06:00:00", side="SELL", price="3650", sl="3690", tp="3530", lots="0.03", risk_money="96", ticket="5"),
                     dict(utc="2026-12-02 16:00:00", event="CLOSED", ticket="5", price="3530", R="3.0", pnl="288", note="TP")])
    led = Ledger(tmp_path / "l.db")
    out = sync_h4pb(led, CAL, tmp_path)
    assert out["orders"] == 1 and out["closed"] == 1
    rows = led.all_signals()
    assert len(rows) == 1 and rows[0]["strategy"] == "forward_h4pb" and rows[0]["version"] == "H4PB" and rows[0]["tier"] == "C" and rows[0]["status"] == "closed"
    assert str(rows[0]["entry_instant"]).startswith("2026-12-02 10:00")                 # H4 bar opened 06:00 -> closes 10:00
    assert sync_h4pb(led, CAL, tmp_path)["orders"] == 0 and led.count("signals") == 1
