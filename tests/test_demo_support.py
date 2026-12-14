"""Demo support: sleeping tick, schedule, closed-only statistics, period reports, shadow-versus-demo comparison, dashboard, signal conversion."""
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import pytest

from gold_unified.demo.config import config_hash, load_config
from gold_unified.demo.dashboard import render_dashboard
from gold_unified.demo.ledger import DemoLedger
from gold_unified.demo.reports import breakdown, equity_stats, performance, period_report, period_table, shadow_vs_demo
from gold_unified.demo.schedule import due_timeframes, last_close, market_open
from gold_unified.demo.signals import from_candidate
from gold_unified.newscal import NewsCalendar
from gold_unified.shadow_engine import Candidate
from gold_unified.store import Ledger, signal_id
from tests.test_demo_exec import TOML

ROOT = Path(r"C:\GOLD_UNIFIED")


# ------------------------------------------------------------------ sleeping
def make_cfg(tmp_path, approve=True):
    p = tmp_path / "cfg.toml"
    p.write_text(TOML.format(kill=(tmp_path / "KILL").as_posix()), encoding="utf-8")
    a = tmp_path / "appr.txt"
    if approve:
        a.write_text(f"I APPROVE DEMO ORDER TRADING\nCONFIG SHA256: {config_hash(p)}\nACCOUNT: 100000001\nNO LIVE TRADING\n", encoding="utf-8")
    return p, a


def tick_subprocess(tmp_path, when_iso, approve=True):
    p, a = make_cfg(tmp_path, approve)
    code = ("import sys, json\nfrom datetime import datetime\nfrom pathlib import Path\nsys.path.insert(0, r'C:\\GOLD_UNIFIED')\n"
            "import gold_unified.demo.pipeline as pl\n"
            f"pl.ROOT = Path(r'{tmp_path}')\n"                       # the heartbeat goes to the test folder, never to the real reports\status
            f"r = pl.run_tick(now_utc=datetime.fromisoformat('{when_iso}'), config_path=Path(r'{p}'), approval_path=Path(r'{a}'), ledger_path=Path(r'{tmp_path / 'l.db'}'), follower_ledgers={{}})\n"
            "print(json.dumps(dict(r=r, heavy=[m for m in ('pandas', 'MetaTrader5', 'matplotlib', 'numpy') if m in sys.modules])))")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr[-400:]
    res = json.loads(out.stdout.strip().splitlines()[-1])
    hb = json.loads((tmp_path / "reports" / "status" / "demo_heartbeat.json").read_text(encoding="utf-8"))
    assert hb["state"] == {"idle": "idle_not_approved"}.get(res["r"]["state"], res["r"]["state"])
    return res


def test_tick_sleeps_without_loading_heavy_libraries_when_the_market_is_closed(tmp_path):
    r = tick_subprocess(tmp_path, "2026-12-05T12:00:00+00:00")                  # a Saturday, no open trades
    assert r["r"]["state"] == "sleeping" and r["heavy"] == [] and r["r"]["seconds"] < 2.0


def test_tick_is_idle_when_not_approved(tmp_path):
    r = tick_subprocess(tmp_path, "2026-12-02T10:00:00+00:00", approve=False)
    assert r["r"]["state"] == "idle" and "no written approval" in r["r"]["reason"] and r["heavy"] == []


# ------------------------------------------------------------------ schedule
def test_due_timeframes_follow_server_bar_closes_and_do_not_repeat():
    t = datetime(2026, 12, 2, 10, 1, 30, tzinfo=timezone.utc)                    # Wednesday; server (UTC+2) 12:01:30: the 12:00 M15 and H4 closes passed more than their data delay ago
    assert set(due_timeframes({"M15", "H4", "D1"}, t, {})) == {"M15", "H4", "D1"}
    done = {"M15": last_close(t, "M15").isoformat(), "H4": last_close(t, "H4").isoformat()}
    assert "M15" not in due_timeframes({"M15", "H4"}, t, done) and "H4" not in due_timeframes({"M15", "H4"}, t, done)
    early = datetime(2026, 12, 2, 10, 0, 5, tzinfo=timezone.utc)                  # 5 s after the close: wait for the data delay
    assert due_timeframes({"M15"}, early, {}) == []
    assert due_timeframes({"M15", "H4", "D1"}, datetime(2026, 12, 5, 12, 0, 40, tzinfo=timezone.utc), {}) == []      # weekend
    assert not market_open(datetime(2026, 12, 4, 23, 0, tzinfo=timezone.utc)) and market_open(datetime(2026, 12, 6, 22, 30, tzinfo=timezone.utc))


# ------------------------------------------------------------------ closed-only statistics
def trade(**k):
    base = dict(status="CLOSED", net_pnl=0.0, net_r=0.0, slippage_open=0.0, commission=0.0, swap=0.0, fee=0.0)
    base.update(k)
    return base


def test_open_trades_are_never_counted_and_statistics_are_correct():
    ts = [trade(net_pnl=100.0, net_r=2.0), trade(net_pnl=-50.0, net_r=-1.0), trade(net_pnl=-50.0, net_r=-1.0), trade(status="OPEN", net_pnl=None, net_r=None)]
    p = performance(ts)
    assert p["trades"] == 3 and p["wins"] == 1 and p["losses"] == 2 and p["win_rate"] == pytest.approx(1 / 3)
    assert p["net_pnl"] == 0.0 and p["profit_factor"] == pytest.approx(1.0) and p["expectancy_r"] == pytest.approx(0.0)
    assert performance([trade(status="OPEN", net_pnl=None)])["trades"] == 0


def test_max_drawdown_from_equity_snapshots():
    es = equity_stats([dict(equity=e, balance=e) for e in (10000, 10500, 9800, 10200, 9700)], 10000)
    assert es["max_drawdown_usd"] == pytest.approx(800.0) and es["max_drawdown_pct"] == pytest.approx(-100 * 800 / 10500, abs=1e-6) or es["max_drawdown_pct"] == pytest.approx(100 * 800 / 10500, abs=1e-6) * -1


def test_period_tables_and_breakdowns():
    ts = [trade(close_time="2026-12-01T10:00:00+00:00", net_pnl=10.0, strategy="P6", symbol="GOLD.i#"), trade(close_time="2026-12-01T12:00:00+00:00", net_pnl=-4.0, strategy="P6", symbol="GOLD.i#"),
          trade(close_time="2026-12-09T12:00:00+00:00", net_pnl=7.0, strategy="S4N", symbol="GOLD.i#")]
    d = period_table(ts, "D")
    assert d["net_pnl"].tolist() == [6.0, 7.0] and d["wins"].tolist() == [1, 1]
    assert period_table(ts, "W")["period"].tolist() == ["2026-11-30", "2026-12-07"] and period_table(ts, "M")["period"].tolist() == ["2026-12"]
    b = breakdown(ts, "strategy").set_index("strategy")
    assert b.loc["P6", "trades"] == 2 and b.loc["S4N", "net_pnl"] == 7.0


# ------------------------------------------------------------------ shadow versus demo
def test_shadow_versus_demo_pairs_by_signal_id_and_leaves_the_shadow_ledger_untouched(tmp_path):
    sh = Ledger(tmp_path / "shadow.db")
    sid = signal_id("P6", "legacy", "GOLD", "2026-12-02 12:45:00", 1)
    sh.add_signal(signal_id=sid, created_utc="x", strategy="P6", version="legacy", tier="C", market="GOLD", bar_time="2026-12-02 12:45:00", direction=1, status="shadow", signal_class="VALID", portfolio_status="ACCEPTED")
    sh.save_shadow_result(signal_id=sid, market="GOLD", direction=1, r_net=1.5, risk_usd=50.0, pnl_usd=75.0, entry_time="t", exit_time="t")
    before = (tmp_path / "shadow.db").read_bytes()[:100]
    led = DemoLedger(tmp_path / "demo.db")
    led.add_signal(signal_id=sid, strategy="P6", market="GOLD")
    led.add_decision(sid, "P6", "ACCEPT", ["ok"], [])
    led.add_trade(ticket=1, signal_id=sid, strategy="P6", symbol="GOLD.i#", direction=1, lots=0.05, status="CLOSED", net_pnl=60.0, net_r=1.2, slippage_open=0.2, risk_usd=50.0)
    led.add_signal(signal_id="only_demo", strategy="P6", market="GOLD")
    led.add_decision("only_demo", "P6", "REJECT", ["stale"], [])
    sv = shadow_vs_demo(led, tmp_path / "shadow.db")
    assert sv["shadow_available"] and sv["paired_closed"] == 1 and sv["avg_shadow_r"] == pytest.approx(1.5) and sv["avg_demo_r"] == pytest.approx(1.2)
    assert sv["avg_difference_r"] == pytest.approx(-0.3) and sv["signals_in_both"] == 1
    assert (tmp_path / "shadow.db").read_bytes()[:100] == before                 # read-only


# ------------------------------------------------------------------ reports and dashboard
def seeded_ledger(tmp_path):
    led = DemoLedger(tmp_path / "d.db")
    led.set_state("start_balance", 10000.0)
    led.snapshot(10000.0, 10000.0, 9000.0, 0)
    led.snapshot(10040.0, 10040.0, 9000.0, 0)
    led.add_trade(ticket=1, signal_id="a", strategy="P6", version="legacy", symbol="GOLD.i#", direction=1, lots=0.05, status="CLOSED", open_time="2026-12-02T08:00:00+00:00",
                  close_time="2026-12-02T09:00:00+00:00", open_price=3600.0, close_price=3610.0, sl_initial=3590.0, tp_initial=3630.0, sl_current=3590.0, entry_reason="ENTRY-WHY-TEXT",
                  exit_reason="EXIT-WHY-TEXT", profit=50.0, commission=-2.0, swap=-0.4, fee=0.0, net_pnl=47.6, net_r=0.95, risk_usd=50.0, slippage_open=0.1, spread_open=0.3)
    led.add_trade(ticket=2, signal_id="b", strategy="S4N", version="v", symbol="GOLD.i#", direction=-1, lots=0.04, status="OPEN", open_time="2026-12-02T10:00:00+00:00", open_price=3605.0,
                  sl_initial=3617.0, tp_initial=3485.0, sl_current=3617.0, tp_current=3485.0, entry_reason="OPEN-TRADE-WHY", risk_usd=48.0, protective_tp=1)
    led._insert("notes", dict(ts_utc="2026-12-02T08:00:00+00:00", scope="general", ref=None, text="OBSERVATION-NOTE-TEXT"))
    return led


def test_period_report_lists_open_trades_separately_and_includes_notes(tmp_path):
    led = seeded_ledger(tmp_path)
    text = period_report(led, "daily", datetime(2026, 12, 2, 12, 0, tzinfo=timezone.utc))
    assert "Trades **1**" in text and "$47.60" in text and "OBSERVATION-NOTE-TEXT" in text
    assert "open right now: 1" in text and "NOT counted as results" in text
    assert "separate from backtests" in text


def test_dashboard_has_every_requested_section(tmp_path):
    led = seeded_ledger(tmp_path)
    page = render_dashboard(led, None, approved=False)
    for needle in ("Starting balance", "Balance", "Equity", "Max drawdown", "Win rate", "Net expectancy", "Profit factor", "Daily P&amp;L", "Weekly P&amp;L", "Monthly P&amp;L",
                   "Strategy-wise results", "Instrument-wise results", "Shadow versus demo", "Open positions", "Trade history", "Manual observations and improvement notes",
                   "ENTRY-WHY-TEXT", "EXIT-WHY-TEXT", "OPEN-TRADE-WHY", "DEMO ACCOUNT ONLY", "NO (no orders can be placed)"):
        assert needle in page, needle


# ------------------------------------------------------------------ signals
def test_demo_signal_has_the_same_id_as_the_shadow_signal_and_resolves_the_symbol(tmp_path):
    p, _ = make_cfg(tmp_path)
    cfg = load_config(p)
    cal = NewsCalendar(ROOT / "data" / "calendar")
    c = Candidate("P6", "legacy", "GOLD", "METALS", 1, "2026-12-02 12:45:00", pd.Timestamp("2026-12-02 13:00:00"), 3600.3, 3590.3, 1000.0, 0.01, 0.01, 50.0,
                  payload=dict(sig=dict(mode="HAMMER", tf="H4", level=3591.2, touches=4, vol_x=1.6, target_tf="D1", rr=2.0, tp=3630.3, sl=3590.3, entry=3600.3)))
    s = from_candidate(cfg, c, cal)
    assert s.signal_id == signal_id("P6", "legacy", "GOLD", "2026-12-02 12:45:00", 1) and s.symbol == "GOLD.i#" and s.tp == 3630.3
    assert s.news_class == "VALID" and "HAMMER" in s.reason and s.timeframe == "M15"
