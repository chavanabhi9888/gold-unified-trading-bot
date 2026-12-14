"""The dashboard's "Next trade" panel (dashboard_web/watch.py): it must restate the frozen rules, and stay read-only."""
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(r"C:\GOLD_UNIFIED")
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "dashboard_web"))
import watch as W  # noqa: E402
from gold_unified.digest import Market  # noqa: E402

NOW = datetime(2026, 12, 2, 10, 0, tzinfo=timezone.utc)


def market(prev_close, forming_high, d1_dir=-1, ema20=3580.0, ema50=3660.0):
    h4 = pd.DataFrame(dict(time=[pd.Timestamp("2026-12-02 04:00")], open=[prev_close], high=[prev_close + 5], low=[prev_close - 5], close=[prev_close], ema20=[ema20], ema50=[ema50], atr=[40.0]))
    m15 = pd.DataFrame(dict(time=[pd.Timestamp("2026-12-02 08:00")], open=[prev_close], high=[forming_high], low=[prev_close - 3], close=[prev_close]))
    return Market(None, None, h4, m15, None, prev_close, d1_dir, -1, -1)


def test_h4pb_no_longer_needs_the_previous_close_below_the_ema20():
    x = W.h4pb(market(3594.0, 3641.0), NOW)                                              # demo simple version: that check is removed
    assert x["tone"] == "maybe" and [c["ok"] for c in x["checks"]] == [True, True, True, None]


def test_h4pb_waits_for_the_touch_and_for_the_trend():
    x = W.h4pb(market(3560.0, 3583.0), NOW)
    assert x["tone"] == "maybe" and "can trigger at the next H4 close" in x["headline"] and [c["ok"] for c in x["checks"]] == [True, True, True, None]
    assert W.h4pb(market(3560.0, 3570.0), NOW)["checks"][2]["ok"] is False                 # not back at the EMA20 yet
    assert W.h4pb(market(3560.0, 3583.0, ema20=3700.0), NOW)["tone"] == "no"               # 20 EMA on the wrong side of the 50 EMA
    assert W.h4pb(market(3560.0, 3583.0, d1_dir=0), NOW)["tone"] == "no"


def test_h4b_windows_skip_the_weekend():
    assert "London" in W.h4b(None, datetime(2026, 12, 2, 6, 0, tzinfo=timezone.utc))["headline"]
    assert "window is open" in W.h4b(None, datetime(2026, 12, 2, 15, 0, tzinfo=timezone.utc))["headline"]
    sat = W.h4b(None, datetime(2026, 12, 5, 6, 0, tzinfo=timezone.utc))
    assert "Mon 07 Dec, 13:30" in sat["headline"]


def test_a_failing_rule_never_breaks_the_panel(monkeypatch):
    monkeypatch.setattr(W, "last_signal", lambda *a: None)
    monkeypatch.setattr(W, "last_trade", lambda *a: None)
    got = W.build(NOW, market=market(3560.0, 3583.0))
    assert [i["id"] for i in got["items"]] == ["GB4", "H4PB", "H4B", "S4", "MA1", "MA5", "P6", "P9b", "BTC", "BTCH4B"]
    items = {i["id"]: i for i in got["items"]}
    assert items["H4PB"]["tone"] == "maybe" and "Could not be calculated" in items["S4"]["headline"] and "Could not be calculated" in items["GB4"]["headline"]      # the fake market has no H1 candles


def test_the_panel_code_is_read_only():
    code = (ROOT / "dashboard_web" / "watch.py").read_text(encoding="utf-8")
    for banned in ("order_send", "MetaTrader5", "INSERT INTO", "UPDATE ", "DELETE FROM", "write_", "open(", ".env"):
        assert banned not in code.replace("market_open(", ""), banned


# ---------------------------------------------------------------- BUY / SELL boxes and charts (watch_charts.py)
def real():
    from gold_unified import digest
    from gold_unified.digest import load_market
    if not (digest.ROOT / "data" / "gold" / "D1.parquet").exists():
        pytest.skip("needs the local market data (data/gold), which git does not keep")
    import watch_charts as C
    return C, load_market()


def test_h4pb_sides_block_the_side_the_daily_trend_forbids_and_charts_use_its_own_averages():
    C, m = real()
    charts = {}
    sides, keys = C.h4pb(m, charts)
    assert [s["side"] for s in sides] == ["BUY", "SELL"] and keys == ["h4pb_D1", "h4pb_H4"]
    if m.d1_dir:
        assert sides[0 if m.d1_dir < 0 else 1]["state"] == "blocked" and sides[1 if m.d1_dir < 0 else 0]["state"] != "blocked"
    h4 = charts["h4pb_H4"]
    assert [s["name"] for s in h4["series"]] == ["20 EMA", "50 EMA"] and all(len(s["values"]) == len(h4["bars"]) for s in h4["series"])
    closed = len(h4["bars"]) - h4["forming"]
    assert abs(h4["series"][0]["values"][closed - 1] - m.h4.ema20.iloc[-1]) < 0.01 and abs(h4["bars"][closed - 1][4] - m.h4.close.iloc[-1]) < 0.01
    if h4["forming"]:
        assert h4["series"][0]["values"][-1] is None                                            # no average is drawn on an unfinished candle


def test_breakout_channel_uses_the_80_candles_before_each_candle():
    C, m = real()
    charts = {}
    sides, keys = C.s4(m, charts, datetime.now(timezone.utc), False)
    c = charts["s4_H4"]
    closed = len(c["bars"]) - c["forming"]
    upper = c["series"][1]["values"]
    assert abs(upper[closed - 1] - m.h4.high.iloc[-81:-1].max()) < 0.01                        # the line a candle had to beat excludes itself
    assert abs(c["levels"][0]["value"] - m.h4.high.iloc[-80:].max()) < 0.01                    # the line the NEXT close has to beat
    assert sum(s["state"] == "blocked" for s in sides) >= 1


def test_h4b_range_box_and_triggers_come_from_the_session_range(monkeypatch):
    C, m = real()
    import watch
    monkeypatch.setattr(watch, "h4b_trailing", lambda: False)                       # this test is about the standard (volume) version
    t = pd.date_range("2026-12-02 06:00", periods=48, freq="5min", tz="UTC")                  # 06:00-09:55 UTC
    rows = pd.DataFrame(dict(utc=t, open=100.0, high=101.0, low=99.0, close=100.0, tick_volume=100.0))
    rows.loc[(t.hour == 7), ["high", "low"]] = [105.0, 95.0]
    charts = {}
    sides, keys = C.h4b(m, charts, datetime(2026, 12, 2, 10, 0, tzinfo=timezone.utc), m5=rows)
    assert charts["h4b_M5"]["box"]["hi"] == 105.0 and charts["h4b_M5"]["box"]["lo"] == 95.0
    text = [" | ".join(c["text"] for c in s["checks"]) for s in sides]
    assert "closes above 105.00" in text[0] and "closes below 95.00" in text[1]
    assert "above about 154" in text[0]        # the average includes the signal candle: v > 1.5 x (19 x 100 + v) / 20 gives v > 154.05
    assert all(len(s["checks"]) == 3 for s in sides)                        # time window, candle close, volume


def test_one_broken_chart_never_removes_the_other_strategies(monkeypatch):
    C, m = real()
    monkeypatch.setattr(C, "p6_data", lambda: (_ for _ in ()).throw(RuntimeError()))
    monkeypatch.setattr(C, "M5_FILE", Path("does-not-exist.json"))
    items = [dict(id=i) for i in ("H4PB", "H4B", "S4", "P6")]
    charts = C.attach(items, m, datetime.now(timezone.utc))
    assert items[0]["charts"] and items[1]["charts"] == [] and items[1]["chart_error"] and items[2]["charts"] and items[3]["charts"] and "h4pb_H4" in charts
