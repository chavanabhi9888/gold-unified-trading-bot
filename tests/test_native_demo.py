"""Native forward_h4b / forward_h4pb in the demo engine (fake broker): the frozen order rules (stop distance from the fill, 3R target from the fill, cost filter, drift limit, entry cut-off, TIME / MAXHOLD /
ROLLOVER exits, 30-bar time stop), the M5 schedule, signal conversion, collection, and the real configuration."""
from datetime import datetime, timedelta, timezone

import pandas as pd
import pytest

from gold_unified.demo.config import config_hash, load_config
from gold_unified.demo.executor import enforce_time_stops, manage_native_exits, process_signal, sync_trades
from gold_unified.demo.ledger import DemoLedger
from gold_unified.demo.model import DemoSignal
from gold_unified.demo.schedule import due_timeframes, in_m5_window, last_close
from gold_unified.demo.signals import from_native
from gold_unified.newscal import NewsCalendar
from tests.fake_broker import FakeMT5
from tests.test_demo_exec import NOW, TOML

NATIVE = '''
[strategies.forward_h4b_native]
enabled = true
timeframe = "M5"
magic = 27110108
has_native_tp = true
trailing = "none"
max_signal_age_min = 10
allow_concurrent = true
source = "native_h4b"
tp_rr = 3.0
cost_ratio_max = 0.15
cost_extra = 0.20
max_entry_drift = 0.5
no_entry_after_server_minute = 1410
flatten_server_minute = 1435
time_stop_bars = 12
time_stop_min_mfe_r = 1.0
max_hold_bars = 96
bar_minutes = 5
max_hold_hours = 8
[strategies.forward_h4b_native.symbol_map]
GOLD = "GOLD.i#"
[strategies.forward_h4pb_native]
enabled = true
timeframe = "H4"
magic = 27110109
has_native_tp = true
trailing = "none"
max_signal_age_min = 20
allow_concurrent = true
source = "native_h4pb"
tp_rr = 3.0
sl_from_fill = true
max_hold_hours = 120
[strategies.forward_h4pb_native.symbol_map]
GOLD = "GOLD.i#"
'''
TOML_N = TOML.replace("[strategies.P9b]\nenabled = false", NATIVE + "[strategies.P9b]\nenabled = false", 1)


@pytest.fixture
def nenv(tmp_path):
    cfgp = tmp_path / "demo_execution.toml"
    cfgp.write_text(TOML_N.format(kill=(tmp_path / "KILL_DEMO").as_posix()), encoding="utf-8")
    appr = tmp_path / "DEMO_APPROVAL.txt"
    appr.write_text(f"I APPROVE DEMO ORDER TRADING\nCONFIG SHA256: {config_hash(cfgp)}\nACCOUNT: 100000001\nNO LIVE TRADING\n", encoding="utf-8")
    return dict(cfg=load_config(cfgp), led=DemoLedger(tmp_path / "demo.db"), mt5=FakeMT5(), appr=appr, tmp=tmp_path)


def h4b_sig(sid="n1", direction=1, entry=3600.30, dist=5.0, age=1, now=NOW, news="VALID", strategy="forward_h4b_native"):
    return DemoSignal(signal_id=sid, strategy=strategy, version="H4b-native", market="GOLD", symbol="GOLD.i#", direction=direction, bar_time="2026-12-02 11:55:00", timeframe="M5",
                      signal_time_utc=(now - timedelta(minutes=age)).isoformat(), entry_ref=entry, sl=entry - direction * dist, tp=None, news_class=news, group="METALS", reason="London range breakout", source="test")


def h4pb_sig(sid="p1", direction=1, entry=3600.30, dist=40.0, age=1, now=NOW):
    return DemoSignal(signal_id=sid, strategy="forward_h4pb_native", version="H4PB-native", market="GOLD", symbol="GOLD.i#", direction=direction, bar_time="2026-12-02 08:00:00", timeframe="H4",
                      signal_time_utc=(now - timedelta(minutes=age)).isoformat(), entry_ref=entry, sl=entry - direction * dist, tp=None, news_class="VALID", group="METALS", reason="EMA pullback",
                      source="test", sl_dist=dist)


def run(env, s, now=NOW):
    return process_signal(env["mt5"], env["cfg"], env["led"], s, now_utc=now, approval_path=env["appr"])


# ------------------------------------------------------------------ order rules
def test_h4pb_stop_distance_comes_from_the_fill_and_the_target_is_three_times_it(nenv):
    nenv["mt5"].quotes["GOLD.i#"] = (3601.00, 3601.30)                                  # the market moved 1.00 from the signal close
    out = run(nenv, h4pb_sig())
    assert out["order_ok"] and nenv["mt5"].sent[0]["volume"] == pytest.approx(0.01) and nenv["mt5"].sent[0]["magic"] == 27110109
    req = nenv["mt5"].sent[0]
    assert req["sl"] == pytest.approx(3601.30 - 40.0) and req["tp"] == pytest.approx(3601.30 + 120.0)
    t = nenv["led"].open_trades()[0]
    assert t["protective_tp"] == 0 and t["sl_initial"] == pytest.approx(3561.30) and t["tp_initial"] == pytest.approx(3721.30) and t["hold_hours_limit"] == 120


def test_h4pb_sell_mirror(nenv):
    nenv["mt5"].quotes["GOLD.i#"] = (3600.00, 3600.30)
    out = run(nenv, h4pb_sig(direction=-1, entry=3600.00))
    req = nenv["mt5"].sent[0]
    assert out["order_ok"] and req["sl"] == pytest.approx(3600.00 + 40.0) and req["tp"] == pytest.approx(3600.00 - 120.0)


def test_h4b_target_is_three_stop_distances_from_the_fill(nenv):
    out = run(nenv, h4b_sig())
    assert out["order_ok"]
    req = nenv["mt5"].sent[0]
    assert req["sl"] == pytest.approx(3595.30) and req["tp"] == pytest.approx(3600.30 + 15.0) and req["magic"] == 27110108


def test_h4b_frozen_cost_filter(nenv):
    assert run(nenv, h4b_sig(sid="ok"))["order_ok"]                                      # (0.30 + 0.20) / 5 = 10%
    nenv["mt5"].quotes["GOLD.i#"] = (3600.00, 3600.60)                                  # spread 0.60 -> (0.60 + 0.20) / 5 = 16% > 15%
    out = run(nenv, h4b_sig(sid="wide", entry=3600.60))
    assert out["decision"] == "REJECT" and any("frozen cost filter" in r for r in out["reasons"])


def test_h4b_uses_its_own_drift_limit(nenv):
    nenv["mt5"].quotes["GOLD.i#"] = (3602.00, 3602.30)                                  # moved 2.0 = 0.4 x the 5.0 stop from the signal close 3600.30
    assert run(nenv, h4b_sig(sid="native"))["order_ok"]                                  # limit 0.5
    p6 = DemoSignal(signal_id="p6", strategy="P6", version="legacy", market="GOLD", symbol="GOLD.i#", direction=1, bar_time="2026-12-02 11:45:00", timeframe="M15",
                    signal_time_utc=(NOW - timedelta(minutes=1)).isoformat(), entry_ref=3600.30, sl=3595.30, tp=3630.30, news_class="VALID", group="METALS", reason="x", source="test")
    out = run(nenv, p6)                                                                  # the global limit is 0.25
    assert out["decision"] == "REJECT" and any("drifted" in r for r in out["reasons"])


def test_h4b_has_no_new_entries_in_the_last_30_minutes_before_the_rollover(nenv):
    late = datetime(2026, 12, 2, 21, 40, tzinfo=timezone.utc)                           # 23:40 server time (EET, UTC+2)
    out = run(nenv, h4b_sig(sid="late", now=late), now=late)
    assert out["decision"] == "REJECT" and any("entry allowed at this server time" in r for r in out["reasons"])
    ok = datetime(2026, 12, 2, 21, 20, tzinfo=timezone.utc)                             # 23:20 server time
    assert run(nenv, h4b_sig(sid="early", now=ok), now=ok)["order_ok"]


def test_native_strategies_run_concurrently_and_independently(nenv):
    assert run(nenv, h4b_sig(sid="a"))["order_ok"] and run(nenv, h4b_sig(sid="b"))["order_ok"] and run(nenv, h4pb_sig(sid="c"))["order_ok"]
    assert len(nenv["led"].open_trades()) == 3 and {t["strategy"] for t in nenv["led"].open_trades()} == {"forward_h4b_native", "forward_h4pb_native"}


# ------------------------------------------------------------------ exits the broker cannot hold
def set_bars(env, pos, highs, lows=None, start_offset=0):
    """Closed M5 candles from the entry candle on (newest first, as the fake broker serves them)."""
    entry_bar = int(pos.time) // 300 * 300
    lows = lows or [h - 1.0 for h in highs]
    env["mt5"].bars[("GOLD.i#", env["mt5"].TIMEFRAME_M5)] = [dict(time=entry_bar + 300 * (len(highs) - 1 - i), high=h, low=l, close=(h + l) / 2) for i, (h, l) in enumerate(zip(highs, lows))]


def opened(nenv):
    assert run(nenv, h4b_sig())["order_ok"]
    return nenv["mt5"].positions[0]


def test_time_exit_after_12_candles_without_reaching_plus_1r(nenv):
    pos = opened(nenv)                                                                   # fill 3600.30, stop 3595.30, +1R = 3605.30
    set_bars(nenv, pos, [3601.0] * 11)
    assert manage_native_exits(nenv["mt5"], nenv["cfg"], nenv["led"], NOW) == 0          # 11 candles: not yet
    set_bars(nenv, pos, [3601.0] * 12)
    assert manage_native_exits(nenv["mt5"], nenv["cfg"], nenv["led"], NOW) == 1
    sync_trades(nenv["mt5"], nenv["cfg"], nenv["led"])
    c = nenv["led"].closed_trades()[0]
    assert c["exit_type"] == "time_stop" and "TIME" in c["exit_reason"] and "12 closed candles" in c["exit_reason"]


def test_no_time_exit_once_plus_1r_was_reached(nenv):
    pos = opened(nenv)
    set_bars(nenv, pos, [3601.0] * 5 + [3605.6] + [3601.0] * 8)                          # one candle touched +1R: the TIME rule no longer applies
    assert manage_native_exits(nenv["mt5"], nenv["cfg"], nenv["led"], NOW) == 0


def test_maxhold_after_96_candles_and_rollover_flat(nenv):
    pos = opened(nenv)
    set_bars(nenv, pos, [3606.0] + [3601.0] * 95)
    assert manage_native_exits(nenv["mt5"], nenv["cfg"], nenv["led"], NOW) == 1
    sync_trades(nenv["mt5"], nenv["cfg"], nenv["led"])
    assert "MAXHOLD" in nenv["led"].closed_trades()[0]["exit_reason"]


def test_rollover_flat_at_2355_server_time(nenv):
    pos = opened(nenv)
    set_bars(nenv, pos, [3606.0, 3601.0])
    before = datetime(2026, 12, 2, 21, 50, tzinfo=timezone.utc)                         # 23:50 server
    assert manage_native_exits(nenv["mt5"], nenv["cfg"], nenv["led"], before) == 0
    at = datetime(2026, 12, 2, 21, 55, tzinfo=timezone.utc)                             # 23:55 server
    assert manage_native_exits(nenv["mt5"], nenv["cfg"], nenv["led"], at) == 1
    sync_trades(nenv["mt5"], nenv["cfg"], nenv["led"])
    assert "ROLLOVER" in nenv["led"].closed_trades()[0]["exit_reason"]


def test_h4pb_time_stop_after_30_h4_bars(nenv):
    assert run(nenv, h4pb_sig())["order_ok"]
    t = nenv["led"].open_trades()[0]
    opened_at = datetime.fromisoformat(t["open_time"])
    assert enforce_time_stops(nenv["mt5"], nenv["cfg"], nenv["led"], opened_at + timedelta(hours=100)) == 0
    assert enforce_time_stops(nenv["mt5"], nenv["cfg"], nenv["led"], opened_at + timedelta(hours=121)) == 1
    sync_trades(nenv["mt5"], nenv["cfg"], nenv["led"])
    assert nenv["led"].closed_trades()[0]["exit_type"] == "time_stop"


def test_native_exit_rules_do_not_touch_other_strategies(nenv):
    p6 = DemoSignal(signal_id="p6", strategy="P6", version="legacy", market="GOLD", symbol="GOLD.i#", direction=1, bar_time="2026-12-02 11:45:00", timeframe="M15",
                    signal_time_utc=(NOW - timedelta(minutes=1)).isoformat(), entry_ref=3600.30, sl=3595.30, tp=3630.30, news_class="VALID", group="METALS", reason="x", source="test")
    assert run(nenv, p6)["order_ok"]
    nenv["mt5"].bars[("GOLD.i#", nenv["mt5"].TIMEFRAME_M5)] = [dict(time=1_800_000_000, high=1.0, low=0.5, close=0.7)] * 200
    at = datetime(2026, 12, 2, 21, 56, tzinfo=timezone.utc)
    assert manage_native_exits(nenv["mt5"], nenv["cfg"], nenv["led"], at) == 0


# ------------------------------------------------------------------ schedule
def test_m5_is_only_checked_inside_the_london_and_new_york_breakout_windows():
    mon = lambda h, m: datetime(2026, 12, 2, h, m, tzinfo=timezone.utc)                  # a Wednesday
    assert due_timeframes({"M5"}, mon(9, 1), {}) == ["M5"] and due_timeframes({"M5"}, mon(15, 31), {}) == ["M5"]
    assert due_timeframes({"M5"}, mon(7, 31), {}) == [] and due_timeframes({"M5"}, mon(12, 1), {}) == [] and due_timeframes({"M5"}, mon(20, 1), {}) == []
    assert in_m5_window(mon(8, 0)) and in_m5_window(mon(11, 5)) and not in_m5_window(mon(11, 10)) and in_m5_window(mon(14, 30)) and not in_m5_window(mon(14, 29))
    assert due_timeframes({"M5"}, datetime(2026, 12, 5, 9, 1, tzinfo=timezone.utc), {}) == []                       # Saturday
    lc = last_close(mon(9, 7), "M5")
    assert lc.minute == 5 and due_timeframes({"M5"}, mon(9, 7), {"M5": lc.isoformat()}) == []                       # the same candle is processed once


# ------------------------------------------------------------------ signal conversion and collection
def test_from_native_conversion():
    cfg = load_config(r"C:\GOLD_UNIFIED\config\demo_execution.toml")
    cal = NewsCalendar(r"C:\GOLD_UNIFIED\data\calendar")
    c5 = dict(bar_time="2026-11-24 10:30:00", bar_close="2026-11-24 10:35:00", side=-1, sl=3623.37, close=3614.10, atr=2.1, bar_spread=0.4, reason="london range breakout down (range 3615.02-3625.46)",
              session="london", range_low=3615.02, range_high=3625.46, idx=1)
    s = from_native(cfg, "forward_h4b_native", c5, cal)
    assert s.strategy == "forward_h4b_native" and s.timeframe == "M5" and s.direction == -1 and s.sl == 3623.37 and s.sl_dist is None and s.ref_feed == "standard" and s.ref_close == 3614.10
    assert pd.Timestamp(s.signal_time_utc).tz is not None and s.signal_time_utc.startswith("2026-11-24T08:35") and "london session range breakout down" in s.reason and s.symbol == "GOLD.i#"
    c4 = dict(bar_time="2026-11-24 12:00:00", bar_close="2026-11-24 16:00:00", side=-1, sl_dist=56.5, close=3614.78, atr=30.0, idx=2)
    p = from_native(cfg, "forward_h4pb_native", c4, cal)
    assert p.timeframe == "H4" and p.sl_dist == 56.5 and p.sl == pytest.approx(3614.78 + 56.5) and p.signal_id != s.signal_id and "30 H4 bars" in p.reason


def test_collect_native_converts_adapter_output_and_skips_disabled(monkeypatch):
    from gold_unified import adapters_runner as ar
    from gold_unified.demo import pipeline
    cfg = load_config(r"C:\GOLD_UNIFIED\config\demo_execution.toml")
    cal = NewsCalendar(r"C:\GOLD_UNIFIED\data\calendar")
    calls = []

    def fake(key, lookback=1, timeout=600):
        calls.append((key, lookback))
        return dict(candidates=[dict(bar_time="2026-11-24 12:00:00", bar_close="2026-11-24 16:00:00", side=-1, sl_dist=56.5, close=3614.78, atr=30.0, idx=2)])

    monkeypatch.setattr(ar, "native_signals", fake)
    out = pipeline._collect_native("H4", cfg, cal)
    assert [s.strategy for s in out] == ["forward_h4pb_native"] and calls == [("h4pb_simple", 2)]
    assert pipeline._collect_native("M15", cfg, cal) == []                                # no native strategy on M15


# ------------------------------------------------------------------ the real configuration
def test_real_configuration_has_the_natives_on_and_the_order_copying_followers_off():
    cfg = load_config(r"C:\GOLD_UNIFIED\config\demo_execution.toml")
    on = {n for n, s in cfg.strategies.items() if s.enabled}
    assert on == {"P6", "P9b", "S4", "forward_h4b_native", "forward_h4pb_native"}
    assert not cfg.strategies["forward_h4b"].enabled and not cfg.strategies["forward_h4pb"].enabled
    b, p = cfg.strategies["forward_h4b_native"], cfg.strategies["forward_h4pb_native"]
    assert (b.tp_rr, b.cost_ratio_max, b.cost_extra, b.max_entry_drift, b.no_entry_after_server_minute, b.flatten_server_minute, b.time_stop_bars, b.max_hold_bars, b.bar_minutes, b.magic) == (3.0, 0.0, 0.0, 0.5, 1410, 1435, 0, 96, 5, 27110108)      # trailing breakout version (owner, 3 Dec 2026): no cost filter, no 12-candle time stop
    assert (b.variant, b.trailing, b.trail_value, b.sl_from_fill) == ("trailing_breakout", "breakout_trail", 1.0, True)
    assert (p.tp_rr, p.sl_from_fill, p.max_hold_hours, p.magic, p.timeframe, b.timeframe) == (3.0, True, 120.0, 27110109, "H4", "M5")
    assert len({s.magic for s in cfg.strategies.values()}) == len(cfg.strategies) and cfg.fixed_lot == 0.01
