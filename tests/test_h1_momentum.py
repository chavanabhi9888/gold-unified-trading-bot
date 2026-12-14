"""Record-only H1 breakout test (research/h1_momentum)."""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "research" / "h1_momentum"))
import momentum_record as m  # noqa: E402

START = datetime(2026, 12, 1, 0, 0)                      # server time, a Tuesday after the rules start
NOW = datetime(2027, 1, 1, tzinfo=timezone.utc)


def frames(after: list[tuple], quiet_volume=False):
    """300 flat H1 candles, one loud green breakout, then `after` H1 candles as (high, low, close). M5: one candle per H1 with the same prices."""
    rows = [(100.0, 100.5, 99.5, 100.0, 1000)] * 300 + [(100.0, 103.2, 99.9, 103.0, 900 if quiet_volume else 2000)] + [(c, h, lo, c, 1000) for h, lo, c in after]
    h1 = pd.DataFrame(rows, columns=["open", "high", "low", "close", "tick_volume"])
    h1.insert(0, "time", [pd.Timestamp(START) + pd.Timedelta(hours=i) for i in range(len(h1))])
    h1["spread"] = 30
    return h1, h1.copy()


def record(tmp_path, h1, m5):
    db = m._db(tmp_path)
    m.find_new(db, h1, NOW)
    m.settle(db, h1, h1, m5)
    return db, db.execute("SELECT * FROM signals").fetchall()


def test_signal_saved_once_and_target(tmp_path):
    h1, m5 = frames([(103.5, 102.9, 103.2), (120.0, 103.0, 119.0)])
    db, rows = record(tmp_path, h1, m5)
    assert len(rows) == 1 and rows[0]["state"] == "target" and rows[0]["r"] == 3.0
    assert abs(rows[0]["fill"] - (103.2 + 0.30)) < 1e-9 and rows[0]["delay_s"] > m.LATE_S and rows[0]["live_spread"] is None
    assert m.find_new(db, h1, NOW) == 0 and m.settle(db, h1, h1, m5) == 0
    assert "Finished trades: 1 of 100" in m.report(db, NOW) and "No result yet" not in m.report(db, NOW)


def test_stop_first_when_both_in_one_candle(tmp_path):
    h1, m5 = frames([(130.0, 80.0, 100.0)])
    rows = record(tmp_path, h1, m5)[1]
    assert rows[0]["state"] == "stop" and abs(rows[0]["r"] + 1) < 1e-9 and rows[0]["r_slip"] < rows[0]["r"]


def test_open_then_time_exit(tmp_path):
    h1, m5 = frames([(103.4, 102.8, 103.1)] * 10)
    assert record(tmp_path, h1, m5)[1][0]["state"] == "open"
    h1, m5 = frames([(103.4, 102.8, 103.1)] * 60)
    assert record(tmp_path / "full", h1, m5)[1][0]["state"] == "time"


def test_waits_for_next_candle_and_old_data(tmp_path):
    h1, m5 = frames([])
    assert record(tmp_path, h1, m5)[1][0]["state"] == "new"
    h1, m5 = frames([(103.5, 102.9, 103.2)] * 3)
    db = m._db(tmp_path / "old")
    m.find_new(db, h1, NOW)
    m.settle(db, h1, h1, m5.iloc[303:].reset_index(drop=True))
    assert db.execute("SELECT state FROM signals").fetchone()[0] == "no_data"


def test_no_volume_no_signal_and_before_start_ignored(tmp_path, monkeypatch):
    assert record(tmp_path, *frames([(103.5, 102.9, 103.2)], quiet_volume=True))[1] == []
    monkeypatch.setattr(m, "RULES_FROM", datetime(2027, 6, 1, tzinfo=timezone.utc))
    assert record(tmp_path / "b", *frames([(103.5, 102.9, 103.2)]))[1] == []


def test_forming_candle_is_not_used():
    h1, _ = frames([])
    last = h1.time.iloc[-1]
    assert len(m.closed_h1(h1, last + pd.Timedelta(minutes=59))) == len(h1) - 1
    assert len(m.closed_h1(h1, last + pd.Timedelta(minutes=65))) == len(h1) - 1          # just ended, no later candle yet
    assert len(m.closed_h1(h1, last + pd.Timedelta(minutes=71))) == len(h1)


def test_checks_every_five_minutes_and_each_new_hour():
    at = datetime(2026, 12, 1, 10, 58, tzinfo=timezone.utc)
    assert m.due(None, at) and not m.due(at.isoformat(), at + timedelta(minutes=1)) and m.due(at.isoformat(), at + timedelta(minutes=2))


def test_cannot_trade():
    text = (ROOT / "research" / "h1_momentum" / "momentum_record.py").read_text(encoding="utf-8")
    for word in ("order_send", "order_check", "position", "demo_ledger", ".env", "XM Global"):
        assert word not in text, word


def book(tmp_path, h1, m5, rr, lock):
    db = m._db(tmp_path, "book")
    m.find_new(db, h1, NOW, rr=[rr] * len(h1))
    m.settle(db, h1, h1, m5, lock_1r=lock)
    return db.execute("SELECT * FROM signals").fetchone()


def test_gb4_target_is_four_r_and_stop_never_moves(tmp_path):
    h1, m5 = frames([(110.0, 103.0, 109.0), (109.0, 90.0, 91.0)])          # past +1R, then down to the first stop
    row = book(tmp_path, h1, m5, 4.0, False)
    assert row["state"] == "stop" and abs(row["r"] + 1) < 1e-9
    assert abs((row["target"] - row["fill"]) - 4 * (row["fill"] - row["stop"])) < 0.01


def test_owner_rule_moves_stop_to_one_r_from_next_candle(tmp_path):
    h1, m5 = frames([(103.5, 103.0, 103.4)])
    dist = m.STOP_ATR * record(tmp_path / "x", h1, m5)[1][0]["atr"]
    one = 103.4 + 0.30 + dist                                              # entry = open of the first candle after the signal + spread
    h1, m5 = frames([(one + 0.5, 103.3, one + 0.4), (one + 0.45, one - 1, one - 0.5)])
    h1.loc[301, "open"] = m5.loc[301, "open"] = 103.4
    row = book(tmp_path / "y", h1, m5, 4.0, True)                          # the next candle opens below the new stop: exit at that open
    assert row["state"] == "moved stop" and abs(row["r"] - (1 - 0.5 / dist)) < 1e-6
    h1.loc[302, "open"] = m5.loc[302, "open"] = one + 0.4                  # opens above it, then falls through: exit at +1R
    row = book(tmp_path / "z", h1, m5, 4.0, True)
    assert row["state"] == "moved stop" and abs(row["r"] - 1) < 1e-6


def test_gb4_books_match_the_backtest_on_history(tmp_path):
    import pytest
    import backtest as b
    import backtest_owner_rule as o
    import backtest_volume10 as v
    if not (b.RAW / "H1.csv.gz").exists():
        pytest.skip("research candles not on this PC")
    read = lambda tf: pd.read_csv(b.RAW / f"{tf}.csv.gz", parse_dates=["time"]).sort_values("time").reset_index(drop=True)
    h1, m5, h4, d1 = read("H1"), read("M5"), read("H4"), read("D1")
    h1 = h1[h1.time >= "2025-01-01"].reset_index(drop=True)
    m5 = m5[m5.time >= h1.time.iloc[0]].reset_index(drop=True)
    market, sig, strong = b.market(h1, m5, b.COSTS[0]), v.signals(h1, "V1")[0], o.strong_market(h1, h4, d1)
    for owner, mode, rr in ((False, "never moved", o.targets("4R", strong)), (True, "U1 at touch", o.targets("by market", strong)),
                            ("h1 close", "U3 after H1 close", o.targets("by market", strong))):
        db = m._db(tmp_path, f"p {mode}")
        m.find_new(db, h1, NOW, since=datetime(2025, 1, 1, tzinfo=timezone.utc), rr=rr)
        m.settle(db, h1, h1, m5, lock_1r=owner)
        got = {r["bar_time"]: r["r"] for r in db.execute("SELECT * FROM signals WHERE r IS NOT NULL")}
        want = {str(x.signal_time.to_pydatetime()): x.r for x in o.run(h1, market, sig, mode, rr).itertuples()}
        both = got.keys() & want.keys()
        print(mode, len(got), len(want), len(both))
        assert len(want) > 50 and set(want) <= set(got) and len(got) - len(want) <= 2
        assert max(abs(got[k] - want[k]) for k in both) < 0.02


def test_rule_c_needs_an_h1_close_above_one_r(tmp_path):
    h1, m5 = frames([(103.5, 103.0, 103.4)])
    dist = m.STOP_ATR * record(tmp_path / "x", h1, m5)[1][0]["atr"]
    one = 103.4 + 0.30 + dist
    # first hour: only the wick passes +1R; then a fall to the first stop
    h1, m5 = frames([(one + 1, 103.3, one - 0.2), (one, 90.0, 91.0)])
    h1.loc[301, "open"] = m5.loc[301, "open"] = 103.4
    h1.loc[302, "open"] = m5.loc[302, "open"] = one - 0.2
    row = book(tmp_path / "y", h1, m5, 4.0, "h1 close")
    assert row["state"] == "stop" and abs(row["r"] + 1) < 1e-9
    # first hour closes above +1R; the next opens above it and falls through: exit at +1R
    h1, m5 = frames([(one + 1, 103.3, one + 0.4), (one + 0.45, one - 1, one - 0.5)])
    h1.loc[301, "open"] = m5.loc[301, "open"] = 103.4
    h1.loc[302, "open"] = m5.loc[302, "open"] = one + 0.4
    row = book(tmp_path / "z", h1, m5, 4.0, "h1 close")
    assert row["state"] == "moved stop" and abs(row["r"] - 1) < 1e-6
