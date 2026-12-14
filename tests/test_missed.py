"""Missed-signal checker (dashboard_web/missed.py): what counts as missed, the estimate, and that it never writes a bot ledger. Temporary files only."""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(r"C:\GOLD_UNIFIED")
sys.path.insert(0, str(ROOT / "dashboard_web"))
import missed as M  # noqa: E402
import server as S  # noqa: E402
from gold_unified.demo.ledger import DemoLedger  # noqa: E402
from gold_unified.store import signal_id  # noqa: E402

BAR = "2026-12-02 13:55:00"                                                     # server time; the M5 candle closes at 14:00 = 12:00 UTC
CLOSED = datetime(2026, 12, 2, 12, 0, tzinfo=timezone.utc)
AGES = {"MA_M5": 3.0, "S4": 20.0}
LATER = datetime.now(timezone.utc).replace(year=2027)


def add(led, sid, decision=None, reasons=(), strategy="MA_M5", direction=1):
    led.add_signal(signal_id=sid, strategy=strategy, version="v", market="GOLD", symbol="GOLD.i#", direction=direction, bar_time=BAR, timeframe="M5", entry_ref=1.0, sl=0.5, tp=None,
                   news_class="VALID", source="t", payload={})
    if decision:
        led.add_decision(sid, strategy, decision, list(reasons), [])


def event(led, level, step, message, at=CLOSED + timedelta(seconds=30)):
    led.log(level, step, message)
    import sqlite3
    c = sqlite3.connect(led.path)
    c.execute("UPDATE events SET ts_utc=? WHERE rowid=(SELECT MAX(rowid) FROM events)", (at.isoformat(),))
    c.commit()
    c.close()


@pytest.fixture
def led(tmp_path):
    return DemoLedger(tmp_path / "ma_demo_ledger.db")


def judge(led, direction=1):
    return M.judge(Path(led.path), "MA_M5", BAR, direction, CLOSED, 3.0)


def test_an_order_or_a_refusal_for_another_reason_is_not_missed(led):
    add(led, "a", "ACCEPT", ["all pre-trade checks passed"])
    assert judge(led) is None
    add(led, "b", "REJECT", ["spread acceptable: too wide"], direction=-1)
    assert judge(led, -1) is None


def test_a_signal_refused_as_too_old_is_missed(led):
    add(led, "a", "REJECT", ["signal is fresh: 23.4 min old, limit 3 min"])
    assert "too late" in judge(led)


def test_causes_when_the_bot_never_saw_the_signal(led):
    assert "did not check it in time" in judge(led)
    event(led, "ERROR", "collect", "RuntimeError: Standard terminal not reachable: (-6, 'Terminal: Authorization failed')")
    assert judge(led) == "MT5 connection problem"
    event(led, "INFO", "signal_not_approved", "MA_M5 BUY: nothing sent (not approved)")
    assert judge(led) == "the bot was waiting for your approval"


def test_a_deliberate_skip_by_the_bots_own_limit_is_not_missed(led):
    sid = signal_id("MA_M5", "MA-M5-v1.1", "GOLD", BAR, 1)
    event(led, "WARN", "safety_limit", f"daily loss stop; signal {sid} skipped")
    assert judge(led) is None


@pytest.mark.parametrize("step", ["flat_skip", "trend_skip", "quiet_skip", "position_limit_skip"])
def test_a_skip_by_the_bots_entry_rules_is_not_missed(led, step):
    from ma_demo import VERSIONS
    sid = signal_id("MA_M5", VERSIONS["MA_M5"], "GOLD", BAR, 1)
    event(led, "INFO", step, f"MA_M5 BUY candle {BAR}: rule says no; signal {sid} not traded")
    assert judge(led) is None


def test_record_waits_for_the_bot_saves_once_and_never_writes_the_ledger(led, tmp_path):
    db = M.open_db(tmp_path / "missed.db")
    before = Path(led.path).read_bytes()
    kw = dict(entry_ref=3600.0, sl_dist=5.0, rr=1.0)
    assert not M.record(db, "MA_M5", BAR, 1, CLOSED, AGES, CLOSED + timedelta(minutes=5), ledger_dir=tmp_path, **kw)      # the bot may still act on it
    assert M.record(db, "MA_M5", BAR, 1, CLOSED, AGES, CLOSED + timedelta(minutes=30), ledger_dir=tmp_path, **kw)
    assert not M.record(db, "MA_M5", BAR, 1, CLOSED, AGES, CLOSED + timedelta(minutes=60), ledger_dir=tmp_path, **kw)
    assert not M.record(db, "MA_M5", "2026-11-27 13:55:00", 1, M.START_UTC - timedelta(days=2), AGES, LATER, ledger_dir=tmp_path, **kw)
    assert not M.record(db, "MA_M1", BAR, 1, CLOSED, AGES, LATER, ledger_dir=tmp_path, **kw)                              # not an enabled strategy here
    assert db.execute("SELECT COUNT(*) FROM missed").fetchone()[0] == 1 and Path(led.path).read_bytes() == before


def candles(rows, start="2026-12-02 14:00:00"):
    t = pd.date_range(start, periods=len(rows), freq="1min")
    return pd.DataFrame([dict(time=a, open=o, high=h, low=lo, close=c) for a, (o, h, lo, c) in zip(t, rows)])


AT = pd.Timestamp("2026-12-02 14:00:00")


def test_estimate_buy_target_and_sell_stop_with_the_spread():
    r = M.simulate(candles([(100, 101, 99.5, 101), (101, 106, 101, 105)]), 1, AT, stop_dist=5, rr=1.0)
    assert r["state"] == "closed" and r["rule"] == "target" and r["entry"] == pytest.approx(100.26) and r["pnl"] == pytest.approx(5)
    r = M.simulate(candles([(100, 104.8, 100, 104)]), -1, AT, stop_dist=5, rr=1.0)                        # ask high = 104.8 + 0.26 reaches the stop at 105
    assert r["rule"] == "stop" and r["pnl"] == pytest.approx(-5)


def test_estimate_stop_first_time_limit_open_and_unavailable():
    assert M.simulate(candles([(100, 120, 80, 100)]), 1, AT, stop_dist=5, rr=1.0)["rule"] == "stop"
    quiet = [(100, 101, 99, 100.5)] * 5
    r = M.simulate(candles(quiet), 1, AT, stop_dist=5, rr=1.0, limit_min=3)
    assert r["rule"] == "time limit" and r["exit"] == AT + pd.Timedelta(minutes=2) and r["pnl"] == pytest.approx(0.24)
    assert M.simulate(candles(quiet), 1, AT, stop_dist=5, rr=1.0)["state"] == "open"
    assert M.simulate(candles(quiet), 1, AT - pd.Timedelta(hours=1), stop_dist=5, rr=1.0)["state"] == "none"
    assert M.simulate(candles(quiet), 1, AT + pd.Timedelta(hours=1), stop_dist=5, rr=1.0)["state"] == "waiting"


def test_estimate_gb4_moves_the_stop_after_an_hourly_close_above_one_r():
    rows = [(100, 106, 100, 106), (106, 106.2, 102, 103)]
    r = M.simulate(candles(rows, "2026-12-02 14:59:00"), 1, pd.Timestamp("2026-12-02 14:59:00"), stop_dist=5, rr=3.0, arm_h1=True)
    assert r["rule"] == "stop moved to +1R" and r["pnl"] == pytest.approx(5)


def test_shadow_signals_blocked_by_their_own_rules_are_not_listed(tmp_path):
    import sqlite3
    sh = tmp_path / "shadow.db"
    c = sqlite3.connect(sh)
    c.execute("CREATE TABLE signals (strategy, bar_time, direction, entry, stop, status, signal_class, payload)")
    c.executemany("INSERT INTO signals VALUES (?,?,?,?,?,?,?,?)", [("S4", "2026-12-02 08:00:00", 1, 3600, 3550, "open", "VALID", "{}"),
                                                                  ("S4", "2026-12-02 04:00:00", -1, 3600, 3650, "blocked", "BLOCKED_NEWS", "{}")])
    c.commit()
    c.close()
    db = M.open_db(tmp_path / "missed.db")
    assert M.check_shadow(db, AGES, LATER, path=sh, ledger_dir=tmp_path) == 1
    row = db.execute("SELECT * FROM missed").fetchone()
    assert row["strategy"] == "S4" and row["est_state"] == "none" and "trailing" in row["est_rule"]


def test_only_enabled_strategies_are_checked_and_the_dashboard_reads_the_list(tmp_path, monkeypatch):
    ages = M.settings()
    assert "S4N" not in ages and {"MA_M1", "MA_M5", "GB4_C", "S4_BTC", "H4B_BTC", "P6", "P9b", "S4", "forward_h4b_native", "forward_h4pb_native"} == set(ages)
    monkeypatch.setattr(S, "MISSED_DB", tmp_path / "none.db")
    assert S.missed()["rows"] == []
    db = M.open_db(tmp_path / "missed.db")
    M.record(db, "MA_M5", BAR, -1, CLOSED, AGES, LATER, ledger_dir=tmp_path, entry_ref=3600.0, sl_dist=5.0, rr=1.0)
    M.set_meta(db, "last_run", CLOSED.isoformat())
    db.close()
    monkeypatch.setattr(S, "MISSED_DB", tmp_path / "missed.db")
    out = S.missed()
    assert len(out["rows"]) == 1 and out["rows"][0]["strategy"] == "MA 5m" and out["rows"][0]["side"] == "SELL" and out["last_run"] and out["errors"] == []


def test_estimate_with_the_ma_profit_lock():
    rows = [(100, 106, 100, 105.8), (105.8, 106, 102, 103)]
    r = M.simulate(candles(rows), 1, AT, sl=95.0, tp=130.0, lock=True)                           # entry 100.26, best 106: the stop moves to 103.50
    assert r["rule"] == "profit lock" and r["pnl"] == pytest.approx(103.5 - 100.26)
