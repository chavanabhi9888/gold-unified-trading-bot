"""Bot performance page (dashboard_web/performance.py): trailing counts, first-hour best and the result without trailing. No terminal, no ledger."""
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(r"C:\GOLD_UNIFIED\dashboard_web")))
import performance as P  # noqa: E402

# (minutes after entry, open, high, low, close, spread)
BUY = [(1, 100, 102, 99, 101, 0.2), (2, 101, 108, 101, 107, 0.2), (3, 107, 107, 93, 94, 0.2), (70, 94, 130, 94, 129, 0.2)]


def test_the_best_of_the_first_hour_stops_at_the_first_stop_and_ignores_later_candles():
    h = P.first_hour(1, 100.0, 94.0, BUY)
    assert h == dict(best=8.0, worst=-6.0, minutes=3, stopped=True)
    assert P.first_hour(1, 100.0, 80.0, BUY)["best"] == 8.0                      # the candle at minute 70 is outside the hour
    sell = P.first_hour(-1, 100.0, 112.0, BUY[:3])
    assert round(sell["best"], 2) == 6.8 and not sell["stopped"]                 # a SELL leaves at the Ask


def test_without_trailing_uses_the_first_stop_and_target():
    assert P.no_trail(1, 100.0, 94.0, 112.0, BUY) == dict(exit=94.0, minutes=3, rule="first stop")
    assert P.no_trail(1, 100.0, 90.0, 107.0, BUY) == dict(exit=107.0, minutes=2, rule="first target")
    assert P.no_trail(1, 100.0, 99.0, 102.0, BUY)["rule"] == "first stop"        # both in one candle: the stop
    assert P.no_trail(1, 100.0, 90.0, 200.0, BUY[:3]) is None
    assert P.no_trail(1, 100.0, 90.0, 200.0, BUY[:3], deadline=3) == dict(exit=107.0, minutes=3, rule="time limit")
    assert P.no_trail(1, 100.0, 90.0, 200.0, BUY, forced=(2, 101.5, "opposite crossover"))["exit"] == 101.5


def test_trailing_moves_are_counted_without_the_first_protection_step():
    mods = [(94.1, 94.0, "X actual-fill protection; adaptive target 10.000R"), (94.0, 101.0, "X first lock at +1.00"),
            (101.0, 103.0, "trailing breakout: best 110, stop 103.00, target 120.00"), (103.0, 104.0, "change made outside the bot (for example by hand in the terminal)")]
    assert P.trail_counts(94.0, 112.0, 104.0, 120.0, mods) == dict(sl_moves=3, tp_moves=1, by_hand=1)
    assert P.trail_counts(94.0, 112.0, 94.0, 112.0, []) == dict(sl_moves=0, tp_moves=0, by_hand=0)


def test_one_order_is_measured_in_money_and_r():
    trade = dict(side="BUY", entry=100.0, sl=94.0, tp=107.0, lots=0.01, market="GOLD", status="closed", strategy_raw="P6",
                 open="2026-12-04T10:00:00+00:00", extra=dict(usd_per_unit=100.0, hold_hours=None))
    c = P.calculate(trade, BUY, None, datetime(2026, 12, 4, 12, tzinfo=timezone.utc))
    assert (c["best_usd"], c["best_r"], c["nt_usd"], c["nt_rule"], c["hour_done"]) == (8.0, 1.33, 7.0, "first target", True) and P.finished(trade, c)


def test_the_two_trends_use_only_candles_closed_before_the_entry():
    import pandas as pd
    entry = datetime(2026, 12, 4, 12, 10, tzinfo=timezone.utc)

    def frame(minutes, closes, last_open):
        return pd.DataFrame(dict(utc=pd.date_range(end=last_open, periods=len(closes), freq=f"{minutes}min"), close=closes))

    rising = [100 + i for i in range(300)]
    m15 = frame(15, rising + [0.0], datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc))   # the last candle is still forming at the entry
    h1 = frame(60, rising + [0.0], datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc))
    assert P.trends(1, entry, m15, h1) == dict(trend_15m=True, trend_1h=True)
    assert P.trends(-1, entry, m15, h1) == dict(trend_15m=False, trend_1h=False)
    assert P.trends(1, entry, m15.head(50), None) == dict(trend_15m=None, trend_1h=None)
