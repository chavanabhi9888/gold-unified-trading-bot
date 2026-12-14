"""MA_S1 = MA 1m scalp (owner, 7 Dec 2026): EMA 9/21 entry, stop 2.5, target 4, fast lock: best +1/+2/+3 -> stop 0/+1/+2, then 1 behind."""
import calendar
from datetime import datetime, timedelta, timezone

import pytest

import ma_demo
from ma_demo import rules, sr
from ma_demo import tick as g
from gold_unified.demo.config import config_hash, load_config
from gold_unified.demo.executor import process_signal
from gold_unified.demo.ledger import DemoLedger
from gold_unified.demo.model import DemoSignal
from tests.fake_broker import FakeMT5

NOW = datetime(2026, 12, 2, 12, 0, 10, tzinfo=timezone.utc)
GOLD = "GOLD.i#"
ENTRY_BAR = calendar.timegm(datetime(2026, 12, 2, 14, 0).timetuple())


def sig(sid, side, dist=2.5):
    return DemoSignal(signal_id=sid, strategy="MA_S1", version=ma_demo.VERSIONS["MA_S1"], market="GOLD", symbol=GOLD, direction=side, bar_time="2026-12-02 13:59:00", timeframe="M1",
                      signal_time_utc=(NOW - timedelta(seconds=10)).isoformat(), entry_ref=3600.0, sl=3600.0 - side * dist, tp=3600.0 + side * 4.0, group="GOLD", reason="test", source="test",
                      payload={"atr": dist / 2.5, "stop_dist": dist, "support": None, "resistance": None}, sl_dist=dist)


@pytest.fixture
def env(tmp_path):
    cfgp = tmp_path / "ma.toml"
    cfgp.write_text(ma_demo.CONFIG.read_text(encoding="utf-8").replace("enabled = false                          # owner 14 Dec 2026: MA 1m scalp off", "enabled = true  #").replace("C:/GOLD_UNIFIED/config/KILL_MA_DEMO", (tmp_path / "KILL").as_posix()), encoding="utf-8")
    appr = tmp_path / "A.txt"
    appr.write_text(f"I APPROVE DEMO ORDER TRADING\nCONFIG SHA256: {config_hash(cfgp)}\nACCOUNT: 100000001\nNO LIVE TRADING\n", encoding="utf-8")
    m = FakeMT5()
    m.t = ENTRY_BAR + 10
    return dict(cfg=load_config(cfgp), led=DemoLedger(tmp_path / "ma.db"), mt5=m, appr=appr)


def open_trade(env, side):
    r = process_signal(env["mt5"], env["cfg"], env["led"], sig(f"s{side}", side), now_utc=NOW, approval_path=env["appr"])
    assert r["order_ok"], r
    m = env["mt5"]
    pos = m.positions_get()[0]
    quote = lambda gain: (pos.price_open + gain, pos.price_open + gain + 0.26) if side > 0 else (pos.price_open - gain - 0.26, pos.price_open - gain)
    return m, pos, quote, lambda: g.manage_lock(m, env["cfg"], env["led"], env["appr"])


def test_registered_like_ma_m1_but_separate():
    assert ma_demo.NAMES["MA_S1"] and ma_demo.MINUTES["MA_S1"] == 1 and "MA_S1" in ma_demo.M1_FAMILY
    assert rules.SPANS["MA_S1"] == (9, 21) and rules.DECIDE["MA_S1"] is rules.decide_m1


@pytest.mark.parametrize("side", [1, -1])
def test_order_has_stop_2_5_and_target_4(env, side):
    m, pos, quote, run = open_trade(env, side)
    assert side * (pos.price_open - pos.sl) == pytest.approx(2.5, abs=0.011)
    assert side * (pos.tp - pos.price_open) == pytest.approx(4.0, abs=0.011)


@pytest.mark.parametrize("side", [1, -1])
def test_fast_profit_lock_steps_at_1_2_3_and_never_goes_back(env, side):
    m, pos, quote, run = open_trade(env, side)
    sl = lambda: side * (m.positions_get()[0].sl - pos.price_open)
    for gain, want in ((1.4, -2.5), (1.5, -0.5), (1.9, -0.5), (2.0, 1.5), (2.5, 2.0), (3.0, 2.5), (3.5, 3.0)):
        m.quotes[GOLD] = quote(gain)
        run()
        assert sl() == pytest.approx(want, abs=0.011), (gain, sl(), want)
    m.quotes[GOLD] = quote(1.5)
    assert run() == dict(moved=0, closed=0) and sl() == pytest.approx(3.0, abs=0.011)     # price falls back: the stop stays
    assert m.positions_get()[0].tp == pos.tp


def test_lock_function_steps():
    assert sr.s1_lock_gain(1.49) is None and sr.s1_lock_gain(1.5) == -0.5 and sr.s1_lock_gain(1.99) == -0.5 and sr.s1_lock_gain(2.0) == 1.5 and sr.s1_lock_gain(3.0) == 2.5 and sr.s1_lock_gain(3.5) == 3.0 and sr.s1_lock_gain(3.8) == pytest.approx(3.3)


def test_one_side_rule_is_per_strategy():
    assert "MA_S1" in g.M1_FAMILY and "MA_M5" not in g.M1_FAMILY


def test_config_limits():
    cfg = load_config(ma_demo.CONFIG)
    assert cfg.raw["rule"]["max_trades_per_day"]["MA_S1"] == 40


# ------------------------------------------------------------------ quiet rule: another MA_S1 order is blocked only when volume is very weak AND the market is sideways
import numpy as np
import pandas as pd


def candles(vol_last, zigzag, n=40):
    close = [3600.0 + (0.5 if (i % 2) else -0.5) * zigzag + (0 if zigzag else 0.4 * i) for i in range(n)]
    return pd.DataFrame(dict(close=close, tick_volume=[100] * (n - 1) + [vol_last]))


def test_quiet_blocks_only_when_weak_volume_and_sideways():
    assert sr.s1_quiet(candles(30, True))["block"]                       # weak (0.3 x) and a zigzag: block
    assert not sr.s1_quiet(candles(100, True))["block"]                  # sideways but normal volume: enter
    assert not sr.s1_quiet(candles(30, False))["block"]                  # weak volume but a clean trend: enter
    assert not sr.s1_quiet(candles(100, False))["block"]
    assert not sr.s1_quiet(candles(30, True, n=10))["block"]            # too little data: never blocks
    q = sr.s1_quiet(candles(30, True))
    assert q["weak"] and q["sideways"] and q["vol_ratio"] == pytest.approx(0.3)


def test_the_quiet_block_covers_ma_m1_and_ma_s1(monkeypatch):
    from tests.test_ma_demo import fake_data
    import inspect
    assert "name in M1_FAMILY" in inspect.getsource(g._evaluate_one) and "s.strategy in M1_FAMILY and ((s.payload" in inspect.getsource(g) and "quiet_skip" in inspect.getsource(g)


def test_m1_ladder_function_and_positive_exit():
    assert sr.m1_ladder_gain(2.99) is None
    assert [sr.m1_ladder_gain(x) for x in (3.0, 5.0, 7.0, 10.0)] == [0.3, 1.5, 3.5, 6.0]
    assert sr.m1_ladder_gain(12.0) == pytest.approx(7.2) and sr.m1_ladder_gain(20.0) == pytest.approx(12.0)
    assert all(sr.m1_ladder_gain(x) > 0 for x in (3.0, 4.0, 6.0, 8.0, 15.0))         # every ladder stop is above the fill: a stop-out is a profit


def test_m5_candle_trail_function():
    f = sr.lock_stop_candle
    assert f(1, 3600.0, None, 3590.0) is None and f(1, 3600.0, 3609.9, 3590.0) is None          # under +10: nothing
    assert f(1, 3600.0, 3610.0, 3590.0) == pytest.approx(3601.0)                                  # +10: at least +1
    assert f(1, 3600.0, 3625.0, 3601.0) == pytest.approx(3615.0)                                  # 10 behind the best candle high
    assert f(1, 3600.0, 3620.0, 3615.0) is None                                                   # never loosens
    assert f(-1, 3600.0, 3575.0, 3610.0) == pytest.approx(3585.0)
    assert f(-1, 3600.0, 3590.0, 3610.0) == pytest.approx(3599.0)


def test_m5_refuses_sell_near_support_and_buy_near_resistance():
    f = sr.near_level
    assert f(-1, 3768.19, 3766.14, 3780.0) and "support" in f(-1, 3768.19, 3766.14, 3780.0)       # 2.05 above a support: no SELL
    assert f(-1, 3634.63, 3634.52, None)                                                          # 0.11 above: no SELL
    assert f(-1, 3768.0, 3763.0, 3770.0) is None                                                  # 5 away: allowed
    assert f(-1, 3768.0, 3764.0, None) is None                                                    # exactly 4: allowed
    assert f(-1, 3768.0, None, 3770.0) is None                                                    # no support known: allowed
    assert f(1, 3700.0, 3690.0, 3702.5) and "resistance" in f(1, 3700.0, 3690.0, 3702.5)          # BUY into a resistance
    assert f(1, 3700.0, 3690.0, 3710.0) is None
    import inspect
    assert "sr.near_level" in inspect.getsource(g._evaluate_one)


def test_m1_refuses_sell_near_support_but_scalp_is_not_filtered():
    import inspect
    src = inspect.getsource(g._evaluate_one)
    assert 'if name == "MA_M1":' in src and "sr.block_levels(now_utc, close_price, support, resistance)" in src and "sr.near_level(side, close_price, b_sup, b_res)" in src and "not traded" in src


def test_h1_trend_from_closed_m5_candles():
    import numpy as np
    import pandas as pd
    t = pd.date_range("2026-11-20", periods=12 * 120, freq="5min")
    up = pd.DataFrame({"time": t, "close": np.linspace(3000, 3600, len(t))})
    down = pd.DataFrame({"time": t, "close": np.linspace(3600, 3000, len(t))})
    end = t[-1] + pd.Timedelta(minutes=5)
    assert sr.h1_trend(up, end) == 1 and sr.h1_trend(down, end) == -1
    assert sr.h1_trend(up.iloc[:12 * 40], t[12 * 40 - 1] + pd.Timedelta(minutes=5)) == 0          # under 50 hours: unknown
    import inspect
    assert "sr.h1_trend(data[\"M5\"]" in inspect.getsource(g._evaluate_one)


def _bars(side, entry, last_time, end_gain, against=False, n=100):
    import numpy as np
    way = -1 if against else 1
    out = np.zeros(n, dtype=[("time", "i8"), ("open", "f8"), ("high", "f8"), ("low", "f8"), ("close", "f8"), ("tick_volume", "i8")])
    for i in range(n):
        c = entry + side * (end_gain - way * 0.4 * (n - 1 - i))
        out[i] = (last_time - 60 * (n - 1 - i), c, c + 0.3, c - 0.3, c, 100)
    return out


# ------------------------------------------------------------------ MA 1m / MA_S1 entry check (8 Dec 2026): 1m trend against the entry, hammer / W / M at the M5-M15 level
def _m1(closes=None, n=60, patch=None):
    import numpy as np
    import pandas as pd
    rng = np.random.default_rng(1)
    c = list(100 + rng.uniform(-0.1, 0.1, n)) if closes is None else list(closes)
    rows, prev = [], c[0]
    for v in c:
        rows.append([prev, max(prev, v) + 0.2, min(prev, v) - 0.2, v]); prev = v
    d = pd.DataFrame(rows, columns=["open", "high", "low", "close"])
    for i, vals in (patch or {}).items():
        d.loc[i, ["open", "high", "low", "close"]] = vals
    return d


def test_m1_calm_market_is_not_refused():
    d = _m1()
    assert sr.m1_entry_check(d, -1, 98.0, 102.0) is None and sr.m1_entry_check(d, 1, 98.0, 102.0) is None


def test_m1_big_candle_against_the_trade_refuses_it():
    d = _m1(patch={59: [100.0, 103.2, 99.9, 103.0]})                      # a big green candle
    assert "big buy candle" in sr.m1_against_trend(d, -1) and sr.m1_against_trend(d, 1) is None   # no SELL; a BUY is fine
    d = _m1(patch={57: [100.0, 100.1, 96.8, 97.0]})                       # a big red candle 3 candles back
    assert "big sell candle" in sr.m1_against_trend(d, 1) and sr.m1_against_trend(d, -1) is None


def test_m1_slow_drift_against_the_trade_refuses_it():
    d = _m1(closes=[100.0] * 50 + [100 + 0.4 * k for k in range(1, 11)])  # +4.0 in 10 candles, no single big candle
    assert "last 10 candles" in sr.m1_against_trend(d, -1) and sr.m1_against_trend(d, 1) is None


def test_m1_hammer_at_support_refuses_a_sell_and_shooting_star_at_resistance_a_buy():
    d = _m1(patch={58: [100.2, 100.4, 98.5, 100.3]})                      # hammer: long lower wick, small body
    assert "hammer" in sr.m1_pattern(d, -1, 98.0, None) and sr.m1_pattern(d, 1, 98.0, None) is None
    assert sr.m1_pattern(d, -1, 90.0, None) is None                       # the support is far away: not "at the level"
    d = _m1(patch={58: [99.8, 101.6, 99.7, 99.7]})                        # shooting star
    assert "shooting star" in sr.m1_pattern(d, 1, None, 101.5) and sr.m1_pattern(d, -1, None, 101.5) is None


def test_m1_w_and_m_patterns():
    w = _m1(patch={40: [99.0, 100.0, 98.0, 99.5], 48: [99.0, 100.0, 98.1, 99.5]})      # two lows within 0.1, 8 candles apart
    assert "W (double bottom)" in sr.m1_pattern(w, -1, 98.0, None) and sr.m1_pattern(w, 1, 98.0, 110.0) is None
    m = _m1(patch={40: [101.0, 102.0, 100.0, 100.5], 48: [101.0, 101.9, 100.0, 100.5]})
    assert "M (double top)" in sr.m1_pattern(m, 1, None, 102.0) and sr.m1_pattern(m, -1, 90.0, 102.0) is None
    far = _m1(patch={40: [99.0, 100.0, 98.0, 99.5], 48: [99.0, 100.0, 96.0, 99.5]})    # lows 2.0 apart: not a double bottom
    assert sr.m1_pattern(far, -1, 98.0, None) is None


def test_m1_family_uses_the_check_before_any_order():
    import inspect
    src = inspect.getsource(g._evaluate_one)
    assert "sr.m1_entry_check(d.iloc[:idx + 1], side, support, resistance)" in src and "trend_skip" in src


# ---- MA_M5 Reel rules (8 Dec 2026) ----
def _m5_days(days=3, per_day=288, base=4000.0):
    t = pd.date_range("2026-12-01 00:00", periods=days * per_day, freq="5min")
    c = base + np.sin(np.arange(len(t)) / 20.0) * 10
    return pd.DataFrame(dict(time=t, open=c, high=c + 1.0, low=c - 1.0, close=c, volume=100))


def test_pivots_use_the_previous_full_day():
    m5 = _m5_days()
    pv = sr.pivots(m5, pd.Timestamp("2026-12-03 10:00"))
    day = m5[m5.time.dt.normalize() == pd.Timestamp("2026-12-02")]
    h, l, c = day.high.max(), day.low.min(), day.close.iloc[-1]
    assert abs(pv["P"] - (h + l + c) / 3) < 1e-9 and pv["R1"] > pv["P"] > pv["S1"] and pv["R3"] > pv["R2"] > pv["R1"] and pv["S3"] < pv["S2"] < pv["S1"]
    assert sr.pivots(m5.iloc[:100], pd.Timestamp("2026-12-01 10:00")) is None


def test_pivot_side_and_session_and_close_due():
    pv = dict(P=4000.0)
    assert sr.pivot_side(1, 4001, pv) is None and sr.pivot_side(1, 3999, pv) and sr.pivot_side(-1, 3999, pv) is None and sr.pivot_side(-1, 4001, pv) and sr.pivot_side(1, 4001, None)
    from datetime import datetime as D, timezone as Z
    u = lambda s: D.fromisoformat(s).replace(tzinfo=Z.utc)
    assert sr.reel_session(u("2026-12-08 06:55")) is None and sr.reel_session(u("2026-12-08 07:00")) and sr.reel_session(u("2026-12-08 15:55")) and sr.reel_session(u("2026-12-08 16:00")) is None
    assert sr.reel_session(u("2026-12-11 20:25")) is None and sr.reel_session(u("2026-12-11 20:30")) and sr.reel_session(u("2026-12-10 20:30")) is None
    assert sr.reel_close_due(u("2026-12-08 07:01"), u("2026-12-08 03:00")) and sr.reel_close_due(u("2026-12-08 07:01"), u("2026-12-08 09:00")) is None
    assert sr.reel_close_due(u("2026-12-08 05:00"), u("2026-12-08 03:00")) is None and sr.reel_close_due(u("2026-12-11 20:31"), u("2026-12-11 18:00"))


def test_swing_stop_and_one_r_target():
    m5 = _m5_days()
    lo = sr.swing_level(m5, pd.Timestamp("2026-12-03 10:00"), 1)
    assert lo == float(m5[(m5.time + pd.Timedelta(minutes=5) <= pd.Timestamp("2026-12-03 10:00"))].tail(10).low.min())
    p = sr.plan(1, 4010.0, 0.3, None, None, 2.0, swing=4007.0)
    assert abs(p["risk"] - (4010.3 - (4007.0 - 0.2))) < 1e-6 and p["tp"] > 4010.3 + p["risk"] * 1.4                      # swing stop, 1.5 R fallback
    q = sr.plan(-1, 4010.0, 0.3, None, 4000.0, 2.0, swing=4010.5)                                                       # 0.5 ATR minimum
    assert q["risk"] >= 1.0 - 1e-9
    far = sr.plan(1, 4010.0, 0.3, None, None, 2.0, swing=3990.0)
    assert abs(far["risk"] - 6.0) < 1e-9                                                                                  # 3 x ATR cap
    near = sr.plan(1, 4010.0, 0.3, None, 4012.0, 2.0, swing=4007.0)                                                     # level gives under 1R
    assert abs(near["reward"] - 1.5 * near["risk"]) < 1e-9


def test_reel_session_end_closes_only_trades_opened_inside_the_window(monkeypatch):
    from datetime import datetime as D, timezone as Z
    u = lambda s: D.fromisoformat(s).replace(tzinfo=Z.utc)
    assert sr.reel_close_due(u("2026-12-08 07:00"), u("2026-12-07 22:00")) == "London open 07:00 UTC close"
    assert sr.reel_close_due(u("2026-12-08 12:00"), u("2026-12-08 08:00")) is None          # opened before the rules went live: left alone


# ------------------------------------------------------------------ MA_S1 wait before the first stop move (8 Dec 2026)
@pytest.fixture(autouse=True)
def _s1_wait_off(request, monkeypatch):
    """The older stop-lock tests start moving the stop at once; tests with 'wait' in the name keep the 8-minute wait."""
    if "wait" not in request.node.name:
        monkeypatch.setattr(sr, "S1_HOLD_S", 0.0)


def test_s1_waiting_rule():
    assert sr.s1_waiting(60, 1.0) and sr.s1_waiting(479, 2.9) and not sr.s1_waiting(480, 1.0) and not sr.s1_waiting(60, 3.0) and not sr.s1_waiting(None, 0.0)


@pytest.mark.parametrize("side", [1, -1])
def test_s1_wait_keeps_the_first_stop_for_eight_minutes_unless_plus_three(env, side):
    m, pos, quote, run = open_trade(env, side)
    sl = lambda: side * (m.positions_get()[0].sl - pos.price_open)
    m.bars[(GOLD, m.TIMEFRAME_M1)] = _bars(side, pos.price_open, ENTRY_BAR + 120, 2.0, against=True)
    m.quotes[GOLD] = quote(2.0)
    run()
    assert sl() == pytest.approx(-2.5, abs=0.011)                         # +2.00 after 0 s: the ladder would give +1.50, now it waits
    m.t += 300
    run()
    assert sl() == pytest.approx(-2.5, abs=0.011)                         # still inside 8 minutes
    m.t += 200
    run()
    assert sl() == pytest.approx(1.5, abs=0.011)                          # after 8 minutes the normal lock starts from the best price


@pytest.mark.parametrize("side", [1, -1])
def test_s1_wait_is_skipped_when_the_best_price_reaches_plus_three(env, side):
    m, pos, quote, run = open_trade(env, side)
    m.bars[(GOLD, m.TIMEFRAME_M1)] = _bars(side, pos.price_open, ENTRY_BAR + 120, 3.0, against=True)
    m.quotes[GOLD] = quote(3.0)
    run()
    assert side * (m.positions_get()[0].sl - pos.price_open) == pytest.approx(2.5, abs=0.011)


@pytest.fixture(autouse=True)
def _no_owner_levels(tmp_path, monkeypatch):
    """Tests never read the real data/manual_levels.json of the owner."""
    monkeypatch.setattr(sr, "MANUAL_LEVELS", tmp_path / "no_manual_levels.json")


@pytest.fixture(autouse=True)
def _quick_exit_off(request, monkeypatch):
    """The older stop tests wait with the price flat; tests with 'quick' in the name keep the 45-second exit."""
    if "quick" not in request.node.name:
        monkeypatch.setattr(sr, "QUICK_S", dict.fromkeys(sr.QUICK_S, 1e12))


@pytest.fixture(autouse=True)
def _flat_check_off(request, monkeypatch):
    """Older tests use made-up candles; only tests with 'adx' in the name keep the 15-minute ADX entry rule."""
    if "adx" not in request.node.name:
        monkeypatch.setattr(sr, "M1_MIN_ADX15", 0.0)


def test_quick_exit_rule():
    q = sr.quick_exit
    assert not q("MA_S1", 41, 0.4) and q("MA_S1", 42, 0.4) and not q("MA_M1", 90, 0.0) and not q("MA_M1", 3600, 0.0)   # MA_M1 quick exit off since 11 Dec 2026
    assert not q("MA_M1", 600, 1.0) and not q("MA_S1", None, 0.0)


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("strategy", ["MA_S1", "MA_M1"])
@pytest.mark.parametrize("best,closed", [(0.5, True), (1.2, False)])
def test_quick_exit_closes_only_the_trade_that_did_not_move(env, side, strategy, best, closed):
    import dataclasses
    x = sig(f"{strategy}{side}", side)
    if strategy == "MA_M1":
        x = dataclasses.replace(x, strategy="MA_M1", version="MA-M1-v1.4", sl=x.entry_ref - side * 6, tp=x.entry_ref + side * 60, sl_dist=6.0, payload=dict(x.payload or {}, stop_dist=6.0, risk_reward=10.0))
    r = process_signal(env["mt5"], env["cfg"], env["led"], x, now_utc=NOW, approval_path=env["appr"])
    assert r["order_ok"], r
    m = env["mt5"]
    pos = m.positions_get()[0]
    quote = lambda gain: (pos.price_open + gain, pos.price_open + gain + 0.26) if side > 0 else (pos.price_open - gain - 0.26, pos.price_open - gain)
    run = lambda: g.manage_lock(m, env["cfg"], env["led"], env["appr"])
    m.quotes[GOLD] = quote(best)
    run()
    assert m.positions_get()                                                  # inside the first seconds nothing happens
    m.t += 45 if strategy == "MA_S1" else 91
    m.quotes[GOLD] = quote(0.0)
    run()
    assert bool(m.positions_get()) is not (closed and strategy == "MA_S1")   # MA_M1: quick exit off (11 Dec 2026)
