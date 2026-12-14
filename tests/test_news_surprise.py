"""Record-only news surprise test (research/news_surprise): verdict rules, saved-once behaviour, price measurement, and no order functions."""
import importlib.util
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

SRC = Path(r"C:\GOLD_UNIFIED\research\news_surprise\recorder.py")
spec = importlib.util.spec_from_file_location("news_recorder", SRC)
R = importlib.util.module_from_spec(spec)
spec.loader.exec_module(R)

T = datetime(2026, 12, 4, 13, 30, tzinfo=timezone.utc)


def fig(actual="", forecast="1.0%", better=0, impact="High", title="X", at=T):
    return dict(title=title, impact=impact, actual=actual, forecast=forecast, previous="", better=better, timed=True, date=at.isoformat())


def cal(*events, source="page"):
    return dict(source=source, events=list(events))


def test_verdict_rules():
    better, worse, same = fig("2", "1", 1), fig("0", "1", 2), fig("1", "1", 0)
    assert R.verdict([better, same]) == "USD_BETTER" and R.verdict([worse, same]) == "USD_WORSE"
    assert R.verdict([better, worse]) == "MIXED" and R.verdict([same]) == "IN_LINE"
    assert R.verdict([better, fig("5", "4", 0)]) == "UNCLEAR" and R.verdict([better, fig("", "4", 0)]) == "INCOMPLETE"
    assert R.DIRECTION == {"USD_BETTER": -1, "USD_WORSE": 1}                # better for the dollar = sell gold


def test_verdict_waits_for_all_actuals_is_saved_once_and_old_releases_are_not_counted(tmp_path):
    db = R._db(tmp_path)
    R.collect(db, cal(fig("2", "1", 1), fig("", "4")), T + timedelta(minutes=2))
    assert db.execute("SELECT state FROM releases").fetchone()["state"] == "waiting"
    R.collect(db, cal(fig("2", "1", 1), fig("4", "4"), fig("9", "1", 2, impact="Medium")), T + timedelta(minutes=6))
    R.collect(db, cal(fig("0", "1", 2), fig("4", "4")), T + timedelta(minutes=30))                  # a later revision
    r = db.execute("SELECT * FROM releases").fetchone()
    assert (r["verdict"], r["direction"], r["delay_s"], r["sample"]) == ("USD_BETTER", -1, 360, "forward")
    old = R.RULES_FROM - timedelta(days=2)
    R.collect(db, cal(fig("2", "1", 1, at=old)), T)
    assert db.execute("SELECT sample FROM releases WHERE release_utc=?", (old.isoformat(timespec="seconds"),)).fetchone()["sample"] == "before_rules"


def test_backup_export_speeches_future_and_orange_releases_are_ignored(tmp_path):
    db = R._db(tmp_path)
    assert R.collect(db, cal(fig("2", "1", 1), source="export"), T + timedelta(hours=1)) == 0
    assert R.collect(db, cal(fig(forecast=""), fig("2", "1", 1, impact="Medium")), T + timedelta(hours=1)) == 0
    assert R.collect(db, cal(fig()), T - timedelta(minutes=1)) == 0


def test_missing_actual_becomes_incomplete_after_three_hours_even_if_the_week_rolled_over(tmp_path):
    db = R._db(tmp_path)
    R.collect(db, cal(fig()), T + timedelta(minutes=5))
    R.collect(db, cal(), T + timedelta(hours=4))
    r = db.execute("SELECT * FROM releases").fetchone()
    assert (r["verdict"], r["direction"]) == ("INCOMPLETE", 0)


def ticks(prices, spread=0.5):
    """One tick every 10 s from 5 minutes before to 61 minutes after; `prices(minute)` is the bid."""
    return [(T.timestamp() + s, prices(s / 60), prices(s / 60) + spread) for s in range(-300, 3661, 10)]


def test_measure_pays_the_spread_on_both_sides():
    path = lambda m: 3600.0 if m < 0 else 3600.0 - m / 6                   # falls $10 over 60 minutes
    sell = R.measure(ticks(path), T, -1)
    t = sell["trades"][R.PRIMARY]
    assert t["pnl"] == round((3600 - 5 / 6) - (3600 - 10 + 0.5), 2) and t["worst"] == -0.5 and not sell["hypothetical"]
    buy = R.measure(ticks(path), T, 1)["trades"][R.PRIMARY]
    assert buy["pnl"] == round((3590) - (3600 - 5 / 6 + 0.5), 2) and buy["best"] < 0
    assert len(sell["trades"]) == 6 and sell["ref_mid"] == 3600.25 and R.measure(ticks(path), T, 0)["hypothetical"]


def test_missing_quotes_are_left_empty():
    got = R.measure([q for q in ticks(lambda m: 3600.0) if q[0] < T.timestamp() + 1900], T, 1)
    assert set(got["trades"]) == {"1-30", "5-30", "15-30"}


class FakeMT5:
    COPY_TICKS_ALL = -1

    def __init__(self, rows):
        self.rows, self.calls = rows, []

    def initialize(self, **kw):
        return True

    def shutdown(self):
        pass

    def symbol_select(self, *a):
        return True

    def copy_ticks_range(self, symbol, a, b, flags):
        self.calls.append((symbol, a, b))
        return self.rows


def test_run_converts_server_time_saves_ticks_and_writes_the_log(tmp_path):
    shift = 7200                                                            # XM server time is UTC+2 in December
    rows = [dict(time_msc=int((t + shift) * 1000), bid=b, ask=a) for t, b, a in ticks(lambda m: 3600.0)]
    mt5 = FakeMT5(rows)
    c = tmp_path / "cal.json"
    c.write_text(json.dumps(cal(fig("2", "1", 1))), encoding="utf-8")
    kw = dict(calendar_path=c, data=tmp_path / "d", log=tmp_path / "LOG.md", mt5=mt5)
    assert R.run(now=T + timedelta(minutes=3), **kw)["priced"] is None and not mt5.calls          # too early: terminal untouched
    assert R.run(now=T + timedelta(minutes=63), **kw)["priced"] == "measured"
    assert mt5.calls[0][1] == datetime(2026, 12, 4, 15, 25, tzinfo=timezone.utc)
    assert (tmp_path / "d" / "ticks" / "20261204_1330.csv.gz").exists()
    text = (tmp_path / "LOG.md").read_text(encoding="utf-8")
    assert "Counted releases: 1 of 40" in text and "$-0.50" in text and "SELL" in text
    assert R.run(now=T + timedelta(minutes=80), **kw)["waiting_prices"] == 0


def test_incomplete_ticks_are_retried_then_given_up(tmp_path):
    mt5 = FakeMT5([])
    c = tmp_path / "cal.json"
    c.write_text(json.dumps(cal(fig("2", "1", 1))), encoding="utf-8")
    kw = dict(calendar_path=c, data=tmp_path / "d", log=tmp_path / "LOG.md", mt5=mt5)
    assert R.run(now=T + timedelta(minutes=63), **kw)["priced"] == "retry"
    assert R.run(now=T + timedelta(minutes=64), **kw)["waiting_prices"] == 0                      # rests 10 minutes
    assert R.run(now=T + timedelta(days=4), **kw)["priced"] == "no_prices"


def test_the_recorder_cannot_trade():
    code = SRC.read_text(encoding="utf-8")
    for word in ("order_send", "order_check", "positions_get", "gold_unified.demo", ".env", "subprocess"):
        assert word not in code, word
