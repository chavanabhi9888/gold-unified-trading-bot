"""MA demo (MA 1m, MA 5m): separation, approval and lock, live rules against the study, order path, safety limits and the tick, on a fake broker. No real terminal, Telegram or ledger."""
import calendar
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import ma_demo
from ma_demo import rules
from ma_demo import tick as g
from gold_unified.demo.config import check_approval, config_hash, load_config
from gold_unified.demo.executor import process_signal
from gold_unified.demo.safety import adaptive_ma_stop, adaptive_ma_target
from gold_unified.demo.ledger import DemoLedger
from gold_unified.demo.model import DemoSignal
from tests.fake_broker import FakeMT5

ROOT = Path(r"C:\GOLD_UNIFIED")
NOW = datetime(2026, 12, 2, 12, 0, 10, tzinfo=timezone.utc)
GOLD = "GOLD.i#"
ENTRY_BAR = calendar.timegm(datetime(2026, 12, 2, 14, 0).timetuple())          # server epoch of the entry candle


def sig(sid="m1", strategy="MA_M1", side=1, age_s=10, dist=3.0):
    tf = "M1" if strategy == "MA_M1" else "M5"
    return DemoSignal(signal_id=sid, strategy=strategy, version=ma_demo.VERSIONS[strategy], market="GOLD", symbol=GOLD, direction=side, bar_time="2026-12-02 13:59:00", timeframe=tf,
                      signal_time_utc=(NOW - timedelta(seconds=age_s)).isoformat(), entry_ref=3600.0, sl=3600.0 - side * dist, tp=3600.0 + side * 6.0, group="GOLD", reason="test", source="test", payload=({"atr": dist / 2.5, "stop_dist": dist, "support": None, "resistance": None} if strategy == "MA_M1" else {}), sl_dist=(dist if strategy == "MA_M1" else None))


@pytest.fixture
def env(tmp_path):
    cfgp = tmp_path / "ma.toml"
    cfgp.write_text(ma_demo.CONFIG.read_text(encoding="utf-8").replace("enabled = false                          # owner 14 Dec 2026: MA 1m scalp off", "enabled = true  #").replace("stop_min_usd = 6.00", "stop_min_usd = 0.00").replace("stop_max_atr = 0.01", "stop_max_atr = 2.50").replace("min_reward_r = 10.00", "min_reward_r = 1.50").replace("max_reward_r = 10.00", "max_reward_r = 2.50").replace("C:/GOLD_UNIFIED/config/KILL_MA_DEMO", (tmp_path / "KILL").as_posix()), encoding="utf-8")
    appr = tmp_path / "MA_DEMO_APPROVAL.txt"
    appr.write_text(f"I APPROVE DEMO ORDER TRADING\nCONFIG SHA256: {config_hash(cfgp)}\nACCOUNT: 100000001\nNO LIVE TRADING\n", encoding="utf-8")
    m = FakeMT5()
    m.t = ENTRY_BAR + 10
    return dict(cfg=load_config(cfgp), cfgp=cfgp, appr=appr, led=DemoLedger(tmp_path / "ma.db"), mt5=m, tmp=tmp_path)


def order(env, s):
    return process_signal(env["mt5"], env["cfg"], env["led"], s, now_utc=NOW, approval_path=env["appr"])


# ------------------------------------------------------------------ separation, approval, lock
def test_separate_from_the_other_demos_and_locked():
    c = load_config(ma_demo.CONFIG)
    others = [load_config(), load_config(ROOT / "config" / "btc_demo_execution.toml"), load_config(ROOT / "config" / "gb4_demo_execution.toml")]
    assert list(c.strategies) == ["MA_M1", "MA_S1", "SR_M15", "LIQ_M5", "MA_M5"] and c.fixed_lot == 0.01
    assert c.strategies["MA_M1"].sl_from_fill and c.strategies["MA_M1"].adaptive_tp_sr
    assert c.strategies["MA_M1"].min_reward_r == 10.0 and c.strategies["MA_M1"].max_reward_r == 10.0
    assert c.strategies["MA_M1"].stop_max_atr == 0.01 and c.strategies["MA_M1"].stop_min_usd == 6.0 and c.strategies["MA_M1"].take_profit_max_usd == 0.0 and c.risk["max_entry_drift_to_stop_ratio"] == 0.25
    assert c.raw["rule"]["max_trades_per_day"] == {"MA_M1": 40, "MA_M5": 10, "MA_S1": 40, "SR_M15": 4, "LIQ_M5": 2}
    assert c.raw["rule"]["daily_loss_stop_usd"] == 80.0
    assert not c.strategies["MA_M5"].sl_from_fill and not c.strategies["MA_M5"].adaptive_tp_sr
    assert all(s.allow_concurrent and s.tp_rr == 0.0 for s in c.strategies.values())
    assert not {s.magic for s in c.strategies.values()} & {s.magic for x in others for s in x.strategies.values()}
    assert c.kill_file not in {x.kill_file for x in others} and ma_demo.LEDGER.name == "ma_demo_ledger.db" and c.risk["kill_on_drawdown_pct"] == 3.0
    assert g.check_lock(c)[0], g.check_lock(c)
    for other in ("DEMO_APPROVAL.txt", "BTC_DEMO_APPROVAL.txt", "GB4_DEMO_APPROVAL.txt"):
        assert not check_approval(c, ROOT / "config" / other)[0]


def test_a_changed_rule_file_breaks_the_lock(env, tmp_path):
    import shutil
    for f in ma_demo.LOCKED_FILES:
        (tmp_path / "copy" / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / f, tmp_path / "copy" / f)
    assert g.check_lock(env["cfg"], tmp_path / "copy")[0]
    (tmp_path / "copy" / "ma_demo" / "rules.py").write_text("# changed", encoding="utf-8")
    assert not g.check_lock(env["cfg"], tmp_path / "copy")[0]


# ------------------------------------------------------------------ the live rules against the study
@pytest.fixture(scope="module")
def history():
    sys.path.insert(0, str(ROOT / "research" / "ma_learn_m1"))
    import learn
    return learn, learn.load()


def test_m1_rule_is_ema_9_21_without_model_score_filter():
    assert rules.SPANS["MA_M1"] == (9, 21)
    assert not hasattr(rules, "model") and not hasattr(rules, "SCORE_MIN")


def test_m5_live_decision_equals_the_checked_rules(history):
    _, d = history
    m5 = d.set_index("time").resample("5min", label="left", closed="left").agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum", "spread": "first"}).dropna().reset_index()
    diff = (m5.close.ewm(span=20, adjust=False).mean() - m5.close.ewm(span=50, adjust=False).mean()).to_numpy()
    prev = np.r_[np.nan, diff[:-1]]
    side = np.where((diff > 0) & (prev <= 0), 1, np.where((diff < 0) & (prev >= 0), -1, 0))
    atr = rules.atr14(m5).to_numpy()
    picks = [int(i) for i in np.flatnonzero(side) if i > 400000][::400]
    late = [int(i) for i in np.flatnonzero(side) if (m5.time.iat[i] + pd.Timedelta(minutes=5)).hour == 23 and (m5.time.iat[i] + pd.Timedelta(minutes=5)).minute >= 12][:3]
    assert len(picks) >= 10 and late
    for i in picks + late:
        got = rules.decide_m5(m5.iloc[i + 1 - rules.M5_WINDOW:i + 1].reset_index(drop=True))
        closes = m5.time.iat[i] + pd.Timedelta(minutes=5)
        minute = closes.hour * 60 + closes.minute
        assert got["cross"] == side[i] and got["signal"] == (0 < minute < 23 * 60 + 12) and abs(got["atr"] - atr[i]) < 1e-6
    quiet = int(np.flatnonzero(side == 0)[-1])
    assert rules.decide_m5(m5.iloc[quiet - 2999:quiet + 1].reset_index(drop=True))["signal"] is False
    assert rules.decide_m5(m5.iloc[:500])["signal"] is False                                   # too little history: no decision


# ------------------------------------------------------------------ the order path on a fake broker
def test_the_order_carries_the_stop_and_target_price_levels_for_buy_and_sell(env):
    for s in (sig("b", "MA_M1", 1), sig("s", "MA_M5", -1)):
        r = order(env, s)
        assert r["order_ok"], r
    trades = {t["strategy"]: t for t in env["led"].open_trades()}
    positions = {p.magic: p for p in env["mt5"].positions_get()}
    # MA_M1 protection is anchored to the actual fill (the fake broker
    # deliberately fills with spread/slippage); MA_M5 retains its old plan.
    m1 = trades["MA_M1"]
    m1_pos = positions[27110401]
    assert m1["sl_initial"] == pytest.approx(m1_pos.price_open - 3.0)
    assert m1["tp_initial"] == pytest.approx(m1_pos.price_open + 7.5)
    assert m1["lots"] == 0.01
    m5 = trades["MA_M5"]
    assert m5["sl_initial"] == pytest.approx(3600.0 + 3.0)
    assert m5["tp_initial"] == pytest.approx(3600.0 - 6.0)
    assert m5["lots"] == 0.01
    assert {p.magic for p in env["mt5"].positions_get()} == {27110401, 27110402}


def test_several_trades_may_be_open_but_never_twice_for_one_signal_and_a_stale_signal_is_refused(env):
    assert order(env, sig("a"))["order_ok"]
    assert order(env, sig("b", side=-1))["order_ok"]
    assert order(env, sig("c", "MA_M5"))["order_ok"] and order(env, sig("d", "MA_M5"))["order_ok"]
    assert len(env["led"].open_trades()) == 4 and len(env["mt5"].positions_get()) == 4
    assert order(env, sig("a"))["decision"] == "DUPLICATE"
    fresh = DemoLedger(env["tmp"] / "other.db")
    r = process_signal(env["mt5"], env["cfg"], fresh, sig("old", age_s=75), now_utc=NOW, approval_path=env["appr"])
    assert r["decision"] == "REJECT" and any("fresh" in x for x in r["reasons"])


def test_the_time_limit_closes_every_open_trade(env):
    assert order(env, sig("x"))["order_ok"] and order(env, sig("y"))["order_ok"]
    env["mt5"].bars[(GOLD, 1)] = [dict(time=ENTRY_BAR + 60 * i, close=3600.0) for i in range(60)][::-1]
    assert g.manage_time_limit(env["mt5"], env["cfg"], env["led"], env["appr"]) == 2 and not env["mt5"].positions_get()


def test_ma_m1_has_no_score_threshold():
    assert not hasattr(rules, "score")
    assert rules.SPANS["MA_M1"] == (9, 21)


def test_safety_limits(env, monkeypatch):
    led = env["led"]
    assert g.blocked_by_limits(env["cfg"], led, "MA_M1", NOW) == ""
    monkeypatch.setattr(led, "closed_trades", lambda: [dict(net_pnl=-80.5, close_time="2026-12-02 09:00:00+00:00")])
    assert "daily loss stop" in g.blocked_by_limits(env["cfg"], led, "MA_M1", NOW)
    monkeypatch.setattr(led, "closed_trades", lambda: [dict(net_pnl=-80.5, close_time="2026-12-01 09:00:00+00:00")])
    assert g.blocked_by_limits(env["cfg"], led, "MA_M1", NOW) == ""
    monkeypatch.setattr(led, "rows", lambda q, a=(): [dict(n=40)])
    assert "limit 40" in g.blocked_by_limits(env["cfg"], led, "MA_M1", NOW)
    monkeypatch.setattr(led, "rows", lambda q, a=(): [dict(n=10)])
    assert "limit 10" in g.blocked_by_limits(env["cfg"], led, "MA_M5", NOW)


def test_the_time_limit_closes_after_sixty_candles(env):
    assert order(env, sig("t"))["order_ok"]
    bars = lambda n: [dict(time=ENTRY_BAR + 60 * i, close=3600.0) for i in range(n)][::-1]
    env["mt5"].bars[(GOLD, 1)] = bars(59)
    assert g.manage_time_limit(env["mt5"], env["cfg"], env["led"], env["appr"]) == 0
    env["mt5"].bars[(GOLD, 1)] = bars(60)
    assert g.manage_time_limit(env["mt5"], env["cfg"], env["led"], env["appr"]) == 1 and not env["mt5"].positions_get()


def test_own_loss_kill_closes_only_this_bots_trades(env, monkeypatch):
    assert order(env, sig("k"))["order_ok"]
    g.enforce_kill(env["mt5"], env["cfg"], env["led"])
    assert not env["led"].get_state("kill")
    monkeypatch.setattr(env["led"], "closed_trades", lambda: [dict(net_pnl=-400.0)])
    out = g.enforce_kill(env["mt5"], env["cfg"], env["led"])
    assert out["killed"] and env["led"].get_state("kill") and not env["mt5"].positions_get()


# ------------------------------------------------------------------ the tick
def fake_data(n_m1=200, n_m5=200):
    def frame(n, step):
        t = pd.date_range(end="2026-12-02 13:59:00" if step == 1 else "2026-12-02 13:55:00", periods=n, freq=f"{step}min")
        c = 3600 + np.sin(np.arange(n) / 7.0)
        return pd.DataFrame(dict(time=t, open=c, high=c + 0.3, low=c - 0.3, close=c, volume=100, spread=0.5))
    return dict(M1=frame(n_m1, 1), M5=frame(n_m5, 5))


def test_unapproved_tick_sends_nothing_and_saves_what_the_dashboard_shows(env, monkeypatch):
    monkeypatch.setattr(g, "_heartbeat", lambda *a, **k: None)
    monkeypatch.setitem(sys.modules, "MetaTrader5", env["mt5"])
    monkeypatch.setattr(rules, "DECIDE", {n: (lambda d, n=n: dict(cross=1, signal=True, why="test", stop_dist=3.0, close=3600.0, atr=1.0)) for n in ("MA_M1", "MA_M5")})
    env["appr"].unlink()
    out = g.run_tick(now_utc=NOW, force=True, config_path=env["cfgp"], approval_path=env["appr"], ledger_path=env["tmp"] / "u.db", collect_fn=lambda mt5, now: fake_data(), snapshot_path=env["tmp"] / "snap.json")
    assert out["state"] == "idle" and not env["mt5"].sent
    import json
    snap = json.loads((env["tmp"] / "snap.json").read_text(encoding="utf-8"))
    assert set(snap["strategies"]) == {"MA_M1", "MA_M5", "MA_S1"} and len(snap["strategies"]["MA_M1"]["bars"]) == 100 and snap["strategies"]["MA_M1"]["spans"] == [9, 21]
    assert snap["strategies"]["MA_M5"]["last_cross"]["side"] == 1


@pytest.fixture(autouse=True)
def _reel_rules_off(request, monkeypatch):
    """The old MA_M5 tests do not care about the 8 Dec Reel rules (session hours, daily pivot side); tests with 'reel' in the name keep them on."""
    if "reel" not in request.node.name:
        monkeypatch.setattr(g.sr, "reel_session", lambda close_utc: None)
        monkeypatch.setattr(g.sr, "reel_close_due", lambda now_utc, opened_utc: None)
        monkeypatch.setattr(g.sr, "pivot_side", lambda side, price, pv: None)


def test_reel_rules_refuse_london_hours_and_the_wrong_pivot_side(env, monkeypatch):
    monkeypatch.setattr(rules, "DECIDE", {"MA_M5": lambda d: dict(cross=-1, signal=True, why="test", stop_dist=3.0, close=3600.0, atr=1.0)})
    monkeypatch.setattr(g.sr, "levels_pivots", lambda m5, as_of: ([3590.0], [3601.5], dict(P=3590.0)))
    london = datetime(2026, 12, 2, 12, 0, 5, tzinfo=timezone.utc)
    s, _, d = g.evaluate(fake_data(), env["cfg"], env["led"], london)
    assert "MA_M5" not in [x.strategy for x in s] and "London hours" in d["MA_M5"]["why"]
    monkeypatch.setattr(g.sr, "reel_session", lambda close_utc: None)                                    # inside the window: only the pivot side decides
    s, _, d = g.evaluate(fake_data(), env["cfg"], DemoLedger(env["tmp"] / "n1.db"), london)
    assert "MA_M5" not in [x.strategy for x in s] and "SELL needs the close below the daily pivot" in d["MA_M5"]["why"]


def test_evaluate_builds_signals_and_does_not_repeat_a_handled_candle(env, monkeypatch):
    original_averages = rules.averages
    def fake_averages(d, fast, slow):
        f = d.close.ewm(span=fast, adjust=False).mean()
        sl = d.close.ewm(span=slow, adjust=False).mean()
        crosses = np.zeros(len(d), dtype=int)
        crosses[-1] = -1
        return f, sl, crosses
    monkeypatch.setattr(rules, "averages", fake_averages)
    monkeypatch.setattr(rules, "DECIDE", {"MA_M5": lambda d: dict(cross=-1, signal=True, why="test", stop_dist=3.0, close=3600.0, atr=1.0)})
    now = datetime(2026, 12, 2, 12, 0, 5, tzinfo=timezone.utc)
    monkeypatch.setattr(g.sr, "levels", lambda m5, as_of: ([3590.0], [3601.5]))
    signals, mark, _ = g.evaluate(fake_data(), env["cfg"], env["led"], now)
    assert [s.strategy for s in signals] == ["MA_M1", "MA_S1", "MA_M5"]
    m1 = next(s for s in signals if s.strategy == "MA_M1")
    assert m1.direction == -1 and 0 < m1.sl_dist <= 2.5 * m1.payload["atr"] + 1e-9 and m1.sl == pytest.approx(m1.entry_ref + m1.sl_dist)
    assert m1.payload["support"] == 3590.0 and m1.payload["resistance"] == 3601.5
    assert m1.payload["sr_frozen_as_of"]
    for name, bar in mark.items():
        env["led"].set_state(f"last_bar:{name}", bar)
    assert g.evaluate(fake_data(), env["cfg"], env["led"], now)[0] == []
    fresh = DemoLedger(env["tmp"] / "late.db")
    assert g.evaluate(fake_data(), env["cfg"], fresh, now + timedelta(minutes=10))[0] == []


def test_m5_open_position_consumes_crossover_and_requires_a_new_one_after_close(env, monkeypatch):
    # Force a deterministic M5 crossover for each newly evaluated candle.
    monkeypatch.setattr(
        rules,
        "DECIDE",
        {
            "MA_M1": lambda d: dict(cross=-1, signal=True, why="test",
                                    stop_dist=3.0, close=3600.0, atr=1.0),
            "MA_M5": lambda d: dict(cross=-1, signal=True, why="test",
                                    stop_dist=3.0, close=3600.0, atr=1.0),
        },
    )
    monkeypatch.setattr(g.sr, "levels", lambda m5, as_of: ([3590.0], [3601.5]))

    # Open an existing M5 position.
    assert order(env, sig("existing-m5", "MA_M5"))["order_ok"]

    data = fake_data()
    now = datetime(2026, 12, 2, 12, 0, 5, tzinfo=timezone.utc)

    signals, mark, decisions = g.evaluate(data, env["cfg"], env["led"], now)

    # The crossover while the M5 position is open must be consumed.
    assert not any(s.strategy == "MA_M5" for s in signals)
    assert mark["MA_M5"] == str(data["M5"].time.iat[-1].to_pydatetime())
    assert decisions["MA_M5"]["signal"] is False
    assert "position already open" in decisions["MA_M5"]["why"]

    # Simulate the normal run_tick cursor persistence, then close the position.
    env["led"].set_state("last_bar:MA_M5", mark["MA_M5"])
    trade = next(t for t in env["led"].open_trades() if t["strategy"] == "MA_M5")
    env["led"].update_trade(trade["ticket"], status="CLOSED")

    # Re-evaluating the same candle must not create a late/repeated entry.
    same_signals, _, _ = g.evaluate(data, env["cfg"], env["led"], now)
    assert not any(s.strategy == "MA_M5" for s in same_signals)

    # A later newly closed M5 candle with a fresh crossover may create a signal.
    next_bar = data["M5"].iloc[[-1]].copy()
    next_bar.loc[:, "time"] = next_bar["time"] + pd.Timedelta(minutes=5)
    later_data = dict(data)
    later_data["M5"] = pd.concat([data["M5"], next_bar], ignore_index=True)

    later_now = now + timedelta(minutes=5)
    later_signals, later_mark, later_decisions = g.evaluate(
        later_data, env["cfg"], env["led"], later_now
    )

    assert any(s.strategy == "MA_M5" for s in later_signals)
    assert later_mark["MA_M5"] == str(later_data["M5"].time.iat[-1].to_pydatetime())
    assert later_decisions["MA_M5"]["cross"] == -1


# ------------------------------------------------------------------ version 3: stop, target and profit lock from support and resistance
from ma_demo import sr


def m5_frame(lows, highs, start="2026-12-02 10:00:00"):
    t = pd.date_range(start, periods=len(lows), freq="5min")
    return pd.DataFrame(dict(time=t, open=lows, high=highs, low=lows, close=highs))


def test_a_turning_point_is_known_only_after_three_later_candles_have_closed():
    lows = [3610, 3608, 3606, 3600, 3605, 3607, 3609, 3611]
    d = m5_frame(lows, [v + 2 for v in lows])
    low_time = d.time.iat[3]
    assert 3600 not in sr.levels(d, low_time + pd.Timedelta(minutes=15))[0]                       # only two candles after it had closed
    assert 3600 in sr.levels(d, low_time + pd.Timedelta(minutes=20))[0]
    later = pd.concat([d, m5_frame([3500] * 5, [3700] * 5, "2026-12-02 10:40:00")], ignore_index=True)
    assert sr.levels(later, low_time + pd.Timedelta(minutes=20)) == sr.levels(d, low_time + pd.Timedelta(minutes=20))      # later candles change nothing


def test_levels_older_than_two_trading_days_are_ignored():
    shape = [3610, 3608, 3606, 3600, 3605, 3607, 3609, 3611]
    days = [m5_frame([v - 50 * k for v in shape], [v + 2 - 50 * k for v in shape], f"2026-12-0{k + 1} 10:00:00") for k in range(4)]
    lows = sr.levels(pd.concat(days, ignore_index=True), pd.Timestamp("2026-12-04 12:00:00"))[0]
    assert 3600 not in lows and {3550, 3500, 3450} <= set(lows)


def test_nearest_levels_and_the_plan_for_buy_and_sell():
    assert sr.nearest([3590, 3596, 3602], [3598, 3606, 3620], 3600.0) == (3596, 3606)
    b = sr.plan(1, 3600.0, 0.26, 3596.0, 3606.0, atr=3.0)
    assert b["ok"] and b["tp"] == 3605.0 and b["sl"] == 3595.0 and b["reward"] == pytest.approx(4.74) and b["risk"] == pytest.approx(5.26)
    s = sr.plan(-1, 3600.0, 0.26, 3595.0, 3603.0, atr=3.0)
    assert s["ok"] and s["tp"] == 3596.26 and s["sl"] == 3605.0 and s["reward"] == pytest.approx(3.74) and s["risk"] == pytest.approx(5.0)      # level stop 4.26 widened to the 5.00 minimum


def test_levels_never_refuse_an_m5_crossover_they_only_shape_stop_and_target():
    near = sr.plan(1, 3600.0, 0.26, 3596.0, 3601.5, atr=3.0)                      # resistance too near: 1.5 x the stop
    assert near["ok"] and near["risk"] == pytest.approx(5.26) and near["reward"] == pytest.approx(7.89) and near["tp"] == 3608.15
    far = sr.plan(1, 3600.0, 0.26, 3500.0, 3620.0, atr=3.0)                       # support far away: stop capped at 3 x ATR
    assert far["ok"] and far["risk"] == pytest.approx(9.0)
    none = sr.plan(-1, 3600.0, 0.26, None, None, atr=1.0)                         # no level at all: minimum stop and 1.5 x
    assert none["ok"] and none["risk"] == pytest.approx(5.0) and none["sl"] == 3605.0 and none["tp"] == 3592.5
    sell = sr.plan(-1, 3600.0, 0.26, 3590.0, 3606.0, atr=3.0)                     # a level with room is still used, from the correct side
    assert sell["ok"] and sell["tp"] == 3591.26 and sell["sl"] == 3607.26

def test_profit_lock_levels_never_move_back():
    # BUY: trailing starts at +4.0, follows 2.5 behind best.
    assert sr.lock_stop(1, 3600.0, 3602.99, 3595.0) is None
    assert sr.LOCK_START == 3.5 and sr.lock_stop(1, 3600.0, 3603.49, 3595.0) is None and sr.lock_stop(1, 3600.0, 3603.5, 3595.0) == pytest.approx(3601.0)
    assert sr.lock_stop(1, 3600.0, 3604.0, 3595.0) == pytest.approx(3601.5)
    assert sr.lock_stop(1, 3600.0, 3608.0, 3601.5) == pytest.approx(3605.5)
    assert sr.lock_stop(1, 3600.0, 3604.0, 3605.5) is None

    # SELL: same rules in the opposite direction.
    assert sr.lock_stop(-1, 3600.0, 3597.01, 3605.0) is None
    assert sr.lock_stop(-1, 3600.0, 3596.0, 3605.0) == pytest.approx(3598.5)
    assert sr.lock_stop(-1, 3600.0, 3592.0, 3598.5) == pytest.approx(3594.5)
    assert sr.lock_stop(-1, 3600.0, 3596.0, 3594.5) is None

def m1_bars(side, entry, last_time, end_gain, n=300, quiet=False, against=False):
    """Closed M1 candles trending 0.4 a candle with the trade and ending end_gain from the entry."""
    way = -1 if against else 1
    close = [entry + side * (end_gain - way * 0.4 * (n - 1 - i)) for i in range(n)]
    out = np.zeros(n, dtype=[("time", "i8"), ("open", "f8"), ("high", "f8"), ("low", "f8"), ("close", "f8"), ("tick_volume", "i8")])
    for i, c in enumerate(close):
        out[i] = (last_time - 60 * (n - 1 - i), c, c + 0.3, c - 0.3, c, 10 if quiet and i == n - 1 else 100)
    return out


def real_m1_trade(env, side):
    env["cfgp"].write_text(ma_demo.CONFIG.read_text(encoding="utf-8").replace("C:/GOLD_UNIFIED/config/KILL_MA_DEMO", (env["tmp"] / "KILL").as_posix()), encoding="utf-8")
    env["appr"].write_text(f"I APPROVE DEMO ORDER TRADING\nCONFIG SHA256: {config_hash(env['cfgp'])}\nACCOUNT: 100000001\nNO LIVE TRADING\n", encoding="utf-8")
    env["cfg"] = load_config(env["cfgp"])
    r = order(env, sig(f"v5{side}", "MA_M1", side, dist=6.0))
    assert r["order_ok"], r
    m, pos = env["mt5"], env["mt5"].positions_get()[0]
    quote = lambda gain: (pos.price_open + gain, pos.price_open + gain + 0.26) if side > 0 else (pos.price_open - gain - 0.26, pos.price_open - gain)
    return m, pos, quote, lambda: g.manage_lock(m, env["cfg"], env["led"], env["appr"])


@pytest.mark.parametrize("side", [1, -1])
def test_m1_order_has_a_six_dollar_stop_and_only_a_far_safety_target(env, side):
    m, pos, quote, run = real_m1_trade(env, side)
    assert side * (pos.price_open - pos.sl) == pytest.approx(6.0, abs=0.011) and side * (pos.tp - pos.price_open) == pytest.approx(60.0, abs=0.02)


@pytest.mark.parametrize("side", [1, -1])
def test_m1_stop_waits_for_five_then_locks_one_then_follows_the_line(env, side):
    m, pos, quote, run = real_m1_trade(env, side)
    gain = lambda: side * (m.positions_get()[0].sl - pos.price_open)
    line = lambda bars: side * (float(pd.Series(bars["close"]).ewm(span={1: 9, -1: 21}[side], adjust=False).mean().iat[-1]) - side * 3.0 - pos.price_open)   # BUY EMA 9, SELL EMA 21
    m.quotes[GOLD] = quote(2.9)
    assert run() == dict(moved=0, closed=0) and gain() == pytest.approx(-6.0, abs=0.011)
    m.quotes[GOLD] = quote(3.0)
    assert run()["moved"] == 1 and gain() == pytest.approx(0.3, abs=0.011)                       # profit ladder (7 Dec 2026): best +3 -> stop +0.3
    m.bars[(GOLD, m.TIMEFRAME_M1)] = m1_bars(side, pos.price_open, 6000, 8.0)
    m.quotes[GOLD] = quote(5.0)
    assert run()["moved"] == 1 and gain() == pytest.approx(1.5, abs=0.011)                       # best +5 -> +1.5 (higher than the old +1.00 first lock)
    m.quotes[GOLD] = quote(14.0)
    assert run()["moved"] == 1 and gain() == pytest.approx(8.4, abs=0.011)                       # best +14 keeps 60%
    later = m1_bars(side, pos.price_open, 6060, 14.0)
    m.bars[(GOLD, m.TIMEFRAME_M1)] = later
    tp = m.positions_get()[0].tp
    want = max(8.4, line(later))                                                                     # the highest of the profit ladder (+8.4) and the EMA line wins
    assert line(later) > 1.0 and run()["moved"] == (1 if line(later) > 8.4 else 0) and gain() == pytest.approx(want, abs=0.011)
    m.bars[(GOLD, m.TIMEFRAME_M1)] = m1_bars(side, pos.price_open, 6120, 11.0)
    assert run() == dict(moved=0, closed=0) and gain() == pytest.approx(want, abs=0.011)  # a looser line never moves the stop back
    assert m.positions_get()[0].tp == tp and len(m.positions_get()) == 1


@pytest.mark.parametrize("side", [1, -1])
def test_m1_mode_is_the_line_only_in_a_strong_move(side):
    frame = lambda **kw: pd.DataFrame(m1_bars(side, 3600.0, 60000, 10.0, **kw))
    assert sr.m1_mode(frame(), side) == "LINE"
    assert sr.m1_mode(frame(against=True), side) == "TREND"                                     # the move is against the trade
    assert sr.m1_mode(frame(n=100), side) == "TREND"                                            # too few candles to know the usual ATR


@pytest.mark.parametrize("side", [1, -1])
def test_an_open_m1_trade_switches_between_the_two_exits_and_records_it(env, side):
    m, pos, quote, run = real_m1_trade(env, side)
    gain = lambda: side * (m.positions_get()[0].sl - pos.price_open)
    mode = lambda: env["led"].get_state(f"m1_mode:{pos.ticket}")
    m.bars[(GOLD, m.TIMEFRAME_M1)] = m1_bars(side, pos.price_open, 60000, 8.0)
    m.quotes[GOLD] = quote(14.0)
    assert run()["moved"] == 1 and gain() == pytest.approx(8.4, abs=0.011) and mode() is None
    m.bars[(GOLD, m.TIMEFRAME_M1)] = m1_bars(side, pos.price_open, 60060, 9.0)
    run()
    assert mode() == "EMA line"
    m.bars[(GOLD, m.TIMEFRAME_M1)] = m1_bars(side, pos.price_open, 60120, 12.0, n=100, quiet=True)
    assert run()["moved"] == 1 and mode() == "Trend + volume" and gain() == pytest.approx(11.0, abs=0.011)   # low volume: 3.00 behind the best (+14)
    assert [x.split(" ", 1)[1] for x in env["led"].get_state(f"m1_mode_history:{pos.ticket}").split("; ")] == ["EMA line", "Trend + volume"]
    m.bars[(GOLD, m.TIMEFRAME_M1)] = m1_bars(side, pos.price_open, 60180, 12.0, n=100, against=True)
    assert run()["closed"] == 1 and not m.positions_get()                                       # trend and volume mode: trend over


@pytest.mark.parametrize("side", [1, -1])
def test_m1_closes_when_price_is_already_back_through_the_first_lock(env, side):
    m, pos, quote, run = real_m1_trade(env, side)
    env["led"].set_state(f"best:{pos.ticket}", pos.price_open + side * 5.5)
    m.quotes[GOLD] = quote(0.5)
    assert run()["closed"] == 1 and not m.positions_get()




def test_the_watcher_checks_while_a_trade_is_open_and_stops_in_time(env, monkeypatch):
    monkeypatch.setattr(g, "ROOT", env["tmp"])
    (env["tmp"] / "work").mkdir()
    env["mt5"].initialize = lambda **k: True
    env["mt5"].shutdown = lambda: None
    now = [1_000_000.0]
    tick = lambda s: now.__setitem__(0, now[0] + s)
    assert g.watch(env["mt5"], env["cfg"], env["led"], env["appr"], now[0], until_s=20, clock=lambda: now[0], sleep=tick)["checks"] == 0       # nothing open
    assert order(env, sig("w", dist=5.0))["order_ok"]
    out = g.watch(env["mt5"], env["cfg"], env["led"], env["appr"], now[0], until_s=20, clock=lambda: now[0], sleep=tick)
    assert out["checks"] == 6 and env["mt5"].positions_get()
    start = [6000.0 + 40]                                                                        # second 40 of a minute: it must stop before second 55
    out = g.watch(env["mt5"], env["cfg"], env["led"], env["appr"], start[0], clock=lambda: start[0], sleep=lambda s: start.__setitem__(0, start[0] + s))
    assert 1 <= out["checks"] <= 5 and start[0] % 60 < 59


def test_sr_never_refuses_an_m1_or_m5_crossover(env, monkeypatch):
    def fake_averages(d, fast, slow):
        f = d.close.ewm(span=fast, adjust=False).mean()
        sl = d.close.ewm(span=slow, adjust=False).mean()
        crosses = np.zeros(len(d), dtype=int)
        crosses[-1] = -1
        return f, sl, crosses
    monkeypatch.setattr(rules, "averages", fake_averages)
    monkeypatch.setattr(rules, "DECIDE", {"MA_M5": lambda d: dict(cross=-1, signal=True, why="test", stop_dist=3.0, close=3600.0, atr=1.0)})
    monkeypatch.setattr(g.sr, "levels", lambda m5, as_of: ([3590.0], [3601.5]))             # support 10 below: far enough, a SELL is taken (the 3 Dec rule: levels shape the stop only)
    signals, mark, decisions = g.evaluate(fake_data(), env["cfg"], env["led"], datetime(2026, 12, 2, 12, 0, 5, tzinfo=timezone.utc))
    assert [s.strategy for s in signals] == ["MA_M1", "MA_S1", "MA_M5"]
    assert decisions["MA_M1"]["signal"] is True
    assert decisions["MA_M5"]["signal"] is True
    assert env["led"].rows("SELECT COUNT(*) AS n FROM events WHERE step='sr_skip'")[0]["n"] == 0


def test_m1_sell_refused_near_support_but_scalp_still_trades(env, monkeypatch):
    def fake_averages(d, fast, slow):
        crosses = np.zeros(len(d), dtype=int)
        crosses[-1] = -1
        return d.close.ewm(span=fast, adjust=False).mean(), d.close.ewm(span=slow, adjust=False).mean(), crosses
    monkeypatch.setattr(rules, "averages", fake_averages)
    data = fake_data()
    close = float(data["M1"].close.iat[-1])
    monkeypatch.setattr(g.sr, "levels", lambda m5, as_of: ([close - 2.0], [close + 30.0]))      # support 2.00 below
    signals, mark, decisions = g.evaluate(data, env["cfg"], env["led"], datetime(2026, 12, 2, 12, 0, 5, tzinfo=timezone.utc))
    names = [s.strategy for s in signals]
    assert "MA_M1" not in names and "MA_S1" in names
    assert env["led"].rows("SELECT COUNT(*) AS n FROM events WHERE step='sr_skip' AND message LIKE 'MA_M1 SELL%'")[0]["n"] == 1


def test_m1_and_scalp_crossovers_are_refused_by_the_entry_check(env, monkeypatch):
    def fake_averages(d, fast, slow):
        crosses = np.zeros(len(d), dtype=int)
        crosses[-1] = -1
        return d.close.ewm(span=fast, adjust=False).mean(), d.close.ewm(span=slow, adjust=False).mean(), crosses
    monkeypatch.setattr(rules, "averages", fake_averages)
    monkeypatch.setattr(g.sr, "levels", lambda m5, as_of: ([], []))
    monkeypatch.setattr(g.sr, "m1_entry_check", lambda d, side, s, r: "a big buy candle is against the SELL")
    signals, mark, decisions = g.evaluate(fake_data(), env["cfg"], env["led"], datetime(2026, 12, 2, 12, 0, 5, tzinfo=timezone.utc))
    assert "MA_M1" not in [s.strategy for s in signals] and "MA_S1" not in [s.strategy for s in signals]
    assert env["led"].rows("SELECT COUNT(*) AS n FROM events WHERE step='trend_skip'")[0]["n"] == 2


def test_m5_sell_is_refused_near_a_support_but_m1_is_not(env, monkeypatch):
    monkeypatch.setattr(rules, "DECIDE", {"MA_M5": lambda d: dict(cross=-1, signal=True, why="test", stop_dist=3.0, close=3600.0, atr=1.0)})
    monkeypatch.setattr(g.sr, "levels", lambda m5, as_of: ([3598.0], [3620.0]))             # support only 2.00 below the entry (owner, 7 Dec 2026)
    monkeypatch.setattr(g.sr, "h1_trend", lambda m5, as_of: 1)                                # the 1h trend is UP: does not back a SELL
    signals, mark, decisions = g.evaluate(fake_data(), env["cfg"], env["led"], datetime(2026, 12, 2, 12, 0, 5, tzinfo=timezone.utc))
    assert "MA_M5" not in [s.strategy for s in signals]
    assert decisions["MA_M5"]["signal"] is False and "support 3598.00 is only 2.00 away" in decisions["MA_M5"]["why"] and "1h trend (up)" in decisions["MA_M5"]["why"]
    assert env["led"].rows("SELECT COUNT(*) AS n FROM events WHERE step='sr_skip'")[0]["n"] == 1


def test_m5_sell_at_a_support_is_taken_when_the_1h_trend_is_down(env, monkeypatch):
    monkeypatch.setattr(rules, "DECIDE", {"MA_M5": lambda d: dict(cross=-1, signal=True, why="test", stop_dist=3.0, close=3600.0, atr=1.0)})
    monkeypatch.setattr(g.sr, "levels", lambda m5, as_of: ([3598.0], [3620.0]))
    monkeypatch.setattr(g.sr, "h1_trend", lambda m5, as_of: -1)
    signals, mark, decisions = g.evaluate(fake_data(), env["cfg"], env["led"], datetime(2026, 12, 2, 12, 0, 5, tzinfo=timezone.utc))
    assert "MA_M5" in [s.strategy for s in signals] and "allowed: the 1h trend is down" in decisions["MA_M5"]["why"]


@pytest.mark.parametrize("side,levels,expected", [
    (1, {"resistance": 3605.0, "support": 3590.0}, 3604.7),
    (-1, {"support": 3595.0, "resistance": 3610.0}, 3595.3),
])
def test_adaptive_target_uses_frozen_sr_buffer_and_caps_at_two_point_five_r(side, levels, expected):
    scfg = type("Cfg", (), {"max_reward_r": 2.5, "min_reward_r": 1.5, "sr_buffer_atr": 0.10})()
    target, rr, why = adaptive_ma_target(3600.0, side, 3.0, levels, scfg)
    assert target == pytest.approx(expected)
    assert rr == pytest.approx(side * (target - 3600.0) / 3.0)
    assert 1.5 <= rr <= 2.5

def test_adaptive_target_keeps_one_and_a_half_r_when_the_level_is_too_near():
    scfg = type("Cfg", (), {"max_reward_r": 2.5, "min_reward_r": 1.5, "sr_buffer_atr": 0.10})()
    target, rr, why = adaptive_ma_target(3600.0, 1, 3.0, {"resistance": 3604.0}, scfg)
    assert target == pytest.approx(3604.5) and rr == pytest.approx(1.5)
    assert adaptive_ma_target(3600.0, 1, 3.0, {"resistance": 3600.1}, scfg)[1] == pytest.approx(1.5)          # a level right at the entry is "too near", not "no level"
    assert adaptive_ma_target(3600.0, -1, 3.0, {"support": 3598.0}, scfg)[0] == pytest.approx(3595.5)


STOP_CFG = type("Cfg", (), {"stop_max_atr": 2.5, "sr_buffer_atr": 0.10})()


def test_m1_stop_is_beyond_the_level_and_capped_at_two_and_a_half_atr():
    p = {"atr": 2.0, "support": 3597.0, "resistance": 3602.0}
    assert adaptive_ma_stop(3600.0, 1, p, STOP_CFG) == pytest.approx(3.2)                      # 3597.00 - 0.20
    assert adaptive_ma_stop(3600.0, -1, p, STOP_CFG, spread=0.26) == pytest.approx(2.46)       # 3602.00 + 0.20 + 0.26
    assert adaptive_ma_stop(3600.0, 1, dict(p, support=3580.0), STOP_CFG) == pytest.approx(5.0)      # too far: capped
    assert adaptive_ma_stop(3600.0, 1, dict(p, support=None), STOP_CFG) == pytest.approx(5.0)        # no level
    assert adaptive_ma_stop(3596.0, 1, p, STOP_CFG) == pytest.approx(5.0)                            # price already beyond the level
    assert adaptive_ma_stop(3600.0, 1, p, type("C", (), {"stop_max_atr": 0.0, "sr_buffer_atr": 0.1})()) == 2.0


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("fill_offset", [0.0, 0.07, -0.13])
def test_m1_order_stop_is_from_the_fill_and_a_near_level_never_closes_the_trade(env, side, fill_offset):
    env["mt5"].fill_offset = fill_offset
    s = sig(f"n{side}{fill_offset}", "MA_M1", side, dist=3.0)
    s = DemoSignal(**{**s.__dict__, "payload": {"atr": 2.0, "support": 3597.0 if side > 0 else 3599.0, "resistance": 3601.0 if side > 0 else 3603.0}})
    r = order(env, s)
    assert r["order_ok"], r
    t = env["led"].open_trades()[0]
    risk, reward = side * (t["open_price"] - t["sl_initial"]), side * (t["tp_initial"] - t["open_price"])
    assert 0 < risk <= 5.0 + 0.011 and 1.49 <= reward / risk <= 2.51 and len(env["mt5"].positions_get()) == 1
@pytest.mark.parametrize("side,expected", [
    (1, 3607.5),
    (-1, 3592.5),
])
def test_adaptive_target_caps_at_2_5r_without_sr_obstacle(side, expected):
    scfg = type("Cfg", (), {
        "max_reward_r": 2.5,
        "min_reward_r": 1.5,
        "sr_buffer_atr": 0.10,
    })()

    target, rr, why = adaptive_ma_target(
        3600.0, side, 3.0, {}, scfg
    )

    assert target == pytest.approx(expected)
    assert rr == pytest.approx(2.5)

def test_m5_trailing_starts_at_four_dollars_and_follows_four_behind():
    for risk in (5.0, 9.0):                                                                  # the first stop size no longer changes the steps
        assert sr.lock_stop_r(1, 3600.0, 3603.99, 3595.0, risk) is None
        assert sr.lock_stop_r(1, 3600.0, 3604.0, 3595.0, risk) == pytest.approx(3601.0)      # +4: stop to +1
        assert sr.lock_stop_r(1, 3600.0, 3607.5, 3601.0, risk) == pytest.approx(3603.5)      # 4 behind
    assert sr.lock_stop_r(1, 3600.0, 3606.0, 3603.5, 5.0) is None                            # a pullback never loosens the stop
    assert sr.lock_stop_r(-1, 3600.0, 3596.0, 3605.0, 5.0) == pytest.approx(3599.0)
    assert sr.lock_stop_r(-1, 3600.0, 3590.0, 3599.0, 5.0) == pytest.approx(3594.0)
    assert sr.lock_stop_r(1, 3600.0, 3620.0, 3595.0, 0.0) is None


def test_m5_opposite_cross_pauses_and_same_direction_cross_resumes():
    assert sr.m5_pause_after_cross(False, -1, 1) is True
    assert sr.m5_pause_after_cross(True, 0, 1) is True
    assert sr.m5_pause_after_cross(True, 1, 1) is False
    assert sr.m5_pause_after_cross(False, 1, 1) is False
    assert sr.m5_pause_after_cross(False, 1, -1) is True


@pytest.mark.parametrize("side", [1, -1])
def test_m5_tp_extends_one_r_when_price_enters_last_quarter_r(side):
    tp = 3610.0 if side > 0 else 3590.0
    price = 3609.1 if side > 0 else 3590.9
    # Risk 4: 0.25R proximity is 1.0 price unit.
    assert sr.m5_tp_extension(side, tp, price, 4.0, previous_gap=1.2) == pytest.approx(tp + side * 4.0)
    # Do not extend repeatedly while price remains in the near zone.
    assert sr.m5_tp_extension(side, tp, price, 4.0, previous_gap=0.8) is None
    # Not yet close enough.
    assert sr.m5_tp_extension(side, tp, price - side * 1.0, 4.0, previous_gap=2.0) is None


def test_m5_lock_uses_risk_from_initial_stop_not_current_stop():
    risk = abs(3600.0 - 3595.0)
    assert sr.lock_stop_r(1, 3600.0, 3620.0, 3602.0, risk) == pytest.approx(3616.0)


# ------------------------------------------------------------------ adaptive MA_M1 trend runner helpers
@pytest.mark.parametrize("side", [1, -1])
def test_m1_runner_trend_confirms_direction_from_completed_candles(side):
    close = 3600.0 + side * np.arange(80, dtype=float) * 0.20
    d = pd.DataFrame({
        "time": pd.date_range("2026-12-02 10:00:00", periods=len(close), freq="1min"),
        "high": close + 0.30,
        "low": close - 0.30,
        "close": close,
    })
    result = sr.runner_trend(d, side)
    assert result["strong"] is True
    assert result["atr"] > 0
    assert result["ema21"] is not None
    assert result["bar"] == str(d.time.iat[-1])


def test_m1_runner_trend_rejects_flat_or_insufficient_history():
    flat = np.full(40, 3600.0)
    d = pd.DataFrame({"high": flat + 0.2, "low": flat - 0.2, "close": flat})
    assert sr.runner_trend(d, 1)["strong"] is False
    assert sr.runner_trend(d.iloc[:21], 1)["strong"] is False


@pytest.mark.parametrize("side", [1, -1])
def test_m1_runner_stop_only_tightens_in_trade_direction(side):
    current = 3595.0 if side > 0 else 3605.0
    candidate = sr.runner_stop(side, 3600.0, 3604.0, 4.0, current)
    assert candidate is not None
    assert side * (candidate - current) > 0
    assert sr.runner_stop(side, 3600.0, 3590.0 if side > 0 else 3610.0, 1.0, current) == pytest.approx(3600.0)
    already_locked = 3601.0 if side > 0 else 3599.0
    assert sr.runner_stop(side, 3600.0, 3590.0 if side > 0 else 3610.0, 1.0, already_locked) is None


def test_runner_parameters_are_fixed_and_m5_trailing_parameters_unchanged():
    assert sr.RUNNER_TRIGGER_R == pytest.approx(2.0)
    assert sr.RUNNER_TP_NEAR_ATR == pytest.approx(0.25)
    assert sr.RUNNER_TP_EXTENSION_ATR == pytest.approx(1.0)
    assert sr.RUNNER_MAX_EXTENSIONS == 5
    assert sr.RUNNER_SL_ATR_BUFFER == pytest.approx(0.25)
    assert (sr.M5_LOCK_START, sr.M5_LOCK_MIN, sr.M5_TRAIL) == (4.0, 1.0, 4.0)
    assert (sr.M5_TP_NEAR_R, sr.M5_TP_EXTENSION_R) == (0.25, 1.0)


@pytest.mark.parametrize("side", [1, -1])
def test_m1_runner_best_price_freezes_during_weak_trend(side):
    saved = 3610.0 if side > 0 else 3590.0
    excursion = 3620.0 if side > 0 else 3580.0
    assert sr.runner_best_price(side, saved, excursion, frozen=True) == pytest.approx(saved)
    assert sr.runner_best_price(side, saved, excursion, frozen=False) == pytest.approx(excursion)


@pytest.mark.parametrize("side", [1, -1])
def test_m1_runner_tp_extension_is_retryable_until_committed(side):
    tp = 3610.0 if side > 0 else 3590.0
    price = 3609.1 if side > 0 else 3590.9
    # No committed bar marker means repeated checks can propose the same extension after a broker failure.
    candidate = sr.runner_tp_extension(side, tp, price, 4.0, 0, None, "bar-1")
    assert candidate == pytest.approx(tp + side * 4.0)
    # After broker success, same-bar repeat is blocked.
    assert sr.runner_tp_extension(side, tp, price, 4.0, 1, "bar-1", "bar-1") is None
    # Max extensions and wrong-side/too-far prices are blocked.
    assert sr.runner_tp_extension(side, tp, price, 4.0, sr.RUNNER_MAX_EXTENSIONS, None, "bar-2") is None
    assert sr.runner_tp_extension(side, tp, price - side * 2.0, 4.0, 0, None, "bar-2") is None


MIN_CFG = type("Cfg", (), {"stop_max_atr": 2.5, "stop_min_usd": 4.0, "sr_buffer_atr": 0.10})()


@pytest.mark.parametrize("side", [1, -1])
def test_m1_stop_is_never_nearer_than_the_minimum(side):
    level = lambda d: {"support": 3600.0 - d, "resistance": 3600.0 + d}
    assert adaptive_ma_stop(3600.0, side, {"atr": 2.0, **level(1.0)}, MIN_CFG) == pytest.approx(4.0)          # level near: widened to 4
    assert adaptive_ma_stop(3600.0, side, {"atr": 2.0, **level(4.5)}, MIN_CFG) == pytest.approx(4.7)          # level between 4 and the 5.00 cap: kept
    assert adaptive_ma_stop(3600.0, side, {"atr": 2.0, **level(20.0)}, MIN_CFG) == pytest.approx(5.0)         # too far: 2.5 ATR
    assert adaptive_ma_stop(3600.0, side, {"atr": 0.8, **level(1.0)}, MIN_CFG) == pytest.approx(4.0)          # quiet market, 2.5 ATR = 2: still 4
    assert adaptive_ma_stop(3600.0, side, {"atr": 0.8, "support": None, "resistance": None}, MIN_CFG) == pytest.approx(4.0)




CAP_CFG = type("Cfg", (), {"max_reward_r": 2.5, "min_reward_r": 1.5, "sr_buffer_atr": 0.10, "take_profit_max_usd": 7.0})()


@pytest.mark.parametrize("side", [1, -1])
def test_m1_target_is_never_farther_than_seven(side):
    assert adaptive_ma_target(3600.0, side, 4.0, {}, CAP_CFG)[0] == pytest.approx(3600.0 + side * 7.0)         # 2.5R = 10 is capped
    assert adaptive_ma_target(3600.0, side, 2.0, {}, CAP_CFG)[0] == pytest.approx(3600.0 + side * 5.0)         # already nearer: unchanged
    target, rr, _ = adaptive_ma_target(3600.0, side, 7.5, {}, CAP_CFG)                                        # wide stop: still exits at 7 (under 1.5R)
    assert target == pytest.approx(3600.0 + side * 7.0) and rr == pytest.approx(7.0 / 7.5)


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("stop,fill_offset", [(4.0, 0.0), (4.0, 0.13), (7.5, 0.07), (9.0, -0.11)])
def test_an_order_with_a_capped_target_stays_open(env, side, stop, fill_offset):
    env["cfgp"].write_text(env["cfgp"].read_text(encoding="utf-8").replace("take_profit_max_usd = 0.00", "take_profit_max_usd = 7.00"), encoding="utf-8")
    env["appr"].write_text(f"I APPROVE DEMO ORDER TRADING\nCONFIG SHA256: {config_hash(env['cfgp'])}\nACCOUNT: 100000001\nNO LIVE TRADING\n", encoding="utf-8")
    env["cfg"] = load_config(env["cfgp"])
    env["mt5"].fill_offset = fill_offset
    r = order(env, sig(f"c{side}{stop}{fill_offset}", "MA_M1", side, dist=stop))
    assert r["order_ok"], r
    t = env["led"].open_trades()[0]
    assert 0 < side * (t["tp_initial"] - t["open_price"]) <= 7.0 + 0.011 and len(env["mt5"].positions_get()) == 1


@pytest.mark.parametrize("side", [1, -1])
def test_m5_stop_is_never_nearer_than_five_dollars(side):
    near = sr.plan(side, 3600.0, 0.26, 3598.0 if side > 0 else 3593.0, 3607.0 if side > 0 else 3601.0, atr=3.0)
    assert near["ok"] and near["risk"] == pytest.approx(5.0) and side * (near["entry"] - near["sl"]) == pytest.approx(5.0)
    far = sr.plan(side, 3600.0, 0.26, 3594.0 if side > 0 else 3593.0, 3607.0, atr=3.0)
    assert far["ok"] and far["risk"] > 5.0                                                       # a farther level keeps its own stop
    quiet = sr.plan(side, 3600.0, 0.26, 3598.0 if side > 0 else 3593.0, 3607.0 if side > 0 else 3601.0, atr=1.0)
    assert quiet["ok"] and quiet["risk"] == pytest.approx(5.0)                                    # 3 x ATR = 3 does not refuse the 5.00 stop


# ------------------------------------------------------------------ MA_M5 closes at the next opposite crossover (owner, 3 Dec 2026)
def m5_rates(side, reversal: bool):
    """600 completed M5 candles ending just after the entry: a steady trend in the trade's direction, then (reversal=True) a hard move against it that crosses EMA 20/50."""
    n, back = 600, 60
    close = 3600.0 - side * 0.05 * np.arange(n)[::-1]
    if reversal:
        close[-back:] = close[-back - 1] - side * 1.0 * np.arange(1, back + 1)
    times = [ENTRY_BAR + 300 * (i - n + back) for i in range(n)]                       # the last `back` candles come after the entry
    return [dict(time=t, open=c, high=c + 0.2, low=c - 0.2, close=c) for t, c in zip(times, close)]


@pytest.mark.parametrize("side", [1, -1])
def test_an_m5_trade_closes_at_the_opposite_crossover_and_not_before(env, side):
    s = sig("m5x", "MA_M5", side, dist=50.0)
    s = DemoSignal(**{**s.__dict__, "tp": 3600.0 + side * 200.0})
    assert order(env, s)["order_ok"]
    m = env["mt5"]
    pos = m.positions_get()[0]
    m.quotes[GOLD] = (pos.price_open - 0.15, pos.price_open + 0.15)
    m.bars[(GOLD, 5)] = m5_rates(side, False)
    assert g.manage_lock(m, env["cfg"], env["led"], env["appr"])["closed"] == 0 and m.positions_get()
    env["led"].set_state(f"m5_trail_bar:{pos.ticket}", str(pd.Timestamp(ENTRY_BAR, unit="s")))
    m.bars[(GOLD, 5)] = m5_rates(side, True)
    assert g.manage_lock(m, env["cfg"], env["led"], env["appr"])["closed"] == 1 and not m.positions_get()


@pytest.mark.parametrize("side", [1, -1])
def test_m5_stop_follows_completed_candle_extremes_and_the_half_lock(env, side):
    """owner, 7 Dec 2026: the candle trail uses completed candles only (+10, then 10 behind). owner, 10 Dec 2026: from a best price of +10 the stop is at least half of the best gain, never back."""
    s = sig("m5c", "MA_M5", side, dist=50.0)
    s = DemoSignal(**{**s.__dict__, "tp": 3600.0 + side * 200.0})
    assert order(env, s)["order_ok"]
    m = env["mt5"]
    pos = m.positions_get()[0]
    sl = lambda: m.positions_get()[0].sl
    sl0 = sl()
    at = lambda gain: (pos.price_open + side * gain - 0.13, pos.price_open + side * gain + 0.13)
    m.bars[(GOLD, 5)] = m5_rates(side, False)
    m.quotes[GOLD] = at(9.0)                                                                            # under +10: nothing moves
    g.manage_lock(m, env["cfg"], env["led"], env["appr"])
    assert sl() == sl0
    rates = m5_rates(side, False)
    rates[-3]["high" if side > 0 else "low"] = pos.price_open + side * 12.0                          # a completed candle after the entry reached +12
    m.bars[(GOLD, 5)] = rates
    m.quotes[GOLD] = at(9.0)
    g.manage_lock(m, env["cfg"], env["led"], env["appr"])
    assert side * (sl() - pos.price_open) == pytest.approx(2.0, abs=0.02)                            # candle trail: +12 minus the 10 gap (the best live price was only +9.0)
    m.quotes[GOLD] = at(16.0)                                                                           # live best +16: half lock +8 beats the candle trail +2
    g.manage_lock(m, env["cfg"], env["led"], env["appr"])
    assert side * (sl() - pos.price_open) == pytest.approx(8.0, abs=0.15)
    m.quotes[GOLD] = at(11.0)
    g.manage_lock(m, env["cfg"], env["led"], env["appr"])
    assert side * (sl() - pos.price_open) == pytest.approx(8.0, abs=0.15)                            # a pullback never loosens it
    assert env["led"].rows("SELECT COUNT(*) AS n FROM modifications WHERE reason LIKE '%half-profit lock%'")[0]["n"] == 1


def test_m5_half_lock_function():
    f = sr.m5_half_lock
    assert f(1, 3600.0, None, 3590.0) is None and f(1, 3600.0, 3609.9, 3590.0) is None                 # under +10: nothing
    assert f(1, 3600.0, 3610.0, 3590.0) == pytest.approx(3605.0)                                        # +10: stop +5
    assert f(1, 3600.0, 3630.0, 3605.0) == pytest.approx(3615.0)                                        # +30: stop +15
    assert f(1, 3600.0, 3620.0, 3615.0) is None                                                         # never loosens
    assert f(-1, 3600.0, 3580.0, 3610.0) == pytest.approx(3590.0)
    assert f(-1, 3600.0, 3591.0, 3610.0) is None


def test_the_sixty_candle_limit_no_longer_applies_to_m5(env):
    assert order(env, sig("keep", "MA_M5"))["order_ok"]
    env["mt5"].bars[(GOLD, 5)] = [dict(time=ENTRY_BAR + 300 * i, close=3600.0) for i in range(80)][::-1]
    assert g.manage_time_limit(env["mt5"], env["cfg"], env["led"], env["appr"]) == 0 and env["mt5"].positions_get()


# ------------------------------------------------------------------ MA_M1: target and stop move together near the target (owner, 4 Dec 2026)
@pytest.mark.parametrize("side", [1, -1])
def test_m1_target_and_stop_move_together_near_the_target(side):
    e, T = 3600.0, 7.0
    step = lambda gain, sl_off, tp_off: sr.m1_target_trail(side, e, T, e + side * gain, e + side * sl_off, e + side * tp_off)
    assert step(6.0, 1.0, 7.0) is None                                                           # not near yet: the broker target stays
    sl, tp = step(6.3, 3.8, 7.0)
    assert side * (sl - e) == pytest.approx(5.0) and side * (tp - e) == pytest.approx(10.0)      # near: lock T-2, target ahead
    sl, tp = step(7.0, 5.0, 10.0)
    assert side * (sl - e) == pytest.approx(6.0) and side * (tp - e) == pytest.approx(10.0)      # target reached: lock T-1
    sl, tp = step(12.0, 6.0, 10.0)
    assert side * (sl - e) == pytest.approx(9.0) and side * (tp - e) == pytest.approx(15.0)      # then 3 behind
    sl, tp = step(8.0, 9.0, 15.0)
    assert side * (sl - e) == pytest.approx(9.0) and side * (tp - e) == pytest.approx(15.0)      # never back




# ------------------------------------------------------------------ MA_M1: one side at a time (owner, 4 Dec 2026)
def test_m1_does_not_open_against_an_open_opposite_trade(env, monkeypatch):
    monkeypatch.setattr(g, "ROOT", env["tmp"])                                      # no .env there: no Telegram
    monkeypatch.setattr(g, "_heartbeat", lambda *a, **k: None)
    env["mt5"].initialize = lambda **k: True
    env["mt5"].shutdown = lambda: None
    from gold_unified.demo import executor as ex
    monkeypatch.setattr(ex, "guard", lambda *a, **k: None)
    go = lambda s: g._trade(env["mt5"], env["cfg"], env["led"], [s], {"MA_M1": s.bar_time}, NOW, env["appr"], 0.0)
    assert go(sig("buy1", "MA_M1", 1, dist=50.0))["orders"]
    assert go(sig("sell1", "MA_M1", -1, dist=50.0))["orders"] == []                  # opposite while open: skipped
    assert go(sig("buy2", "MA_M1", 1, dist=50.0))["orders"]                          # same direction still allowed
    m5 = sig("m5sell", "MA_M5", -1, dist=50.0)
    m5 = DemoSignal(**{**m5.__dict__, "payload": {"support": 3540.0, "resistance": 3650.0, "atr": 20.0}})
    assert go(m5)["orders"]                                                           # MA 5m is not affected
    assert sorted(t["direction"] for t in env["led"].open_trades("MA_M1")) == [1, 1]
    assert env["led"].rows("SELECT COUNT(*) AS n FROM events WHERE step='one_side_skip'")[0]["n"] == 1


@pytest.fixture(autouse=True)
def _no_owner_levels(tmp_path, monkeypatch):
    """Tests never read the real data/manual_levels.json of the owner."""
    monkeypatch.setattr(sr, "MANUAL_LEVELS", tmp_path / "no_manual_levels.json")


@pytest.fixture(autouse=True)
def _flat_check_off(request, monkeypatch):
    """Older tests use made-up candles; only tests with 'adx' in the name keep the 15-minute ADX entry rule."""
    if "adx" not in request.node.name:
        monkeypatch.setattr(sr, "M1_MIN_ADX15", 0.0)


def _m1_candles(step: float, n: int = 15 * 60) -> pd.DataFrame:
    t = pd.date_range("2026-12-01 00:00", periods=n, freq="1min")
    wave = np.sin(np.arange(n) / 7.0) * 0.3
    c = 3600.0 + step * np.arange(n) + wave
    return pd.DataFrame(dict(time=t, open=c, high=c + 0.4, low=c - 0.4, close=c))


def test_adx15_is_high_in_a_trend_and_low_when_flat():
    assert sr.adx15(_m1_candles(0.05)) > 25 and sr.m1_flat(_m1_candles(0.05)) is None
    assert sr.adx15(_m1_candles(0.0)) < 25 and "flat market" in sr.m1_flat(_m1_candles(0.0))
    assert sr.adx15(_m1_candles(0.05, n=200)) is None and "cannot be measured" in sr.m1_flat(_m1_candles(0.05, n=200))


def test_adx15_uses_only_finished_15_minute_candles():
    d = _m1_candles(0.05)
    before = sr.adx15(d.iloc[:-5])                                           # 900 candles = 60 full 15-minute candles; 5 removed: the last one is unfinished
    later = d.copy()
    later.loc[later.index[-5:], ["high", "low", "close"]] = [[9000.0, 3000.0, 9000.0]] * 5
    assert sr.adx15(later.iloc[:-1]) == pytest.approx(before)                 # a jump inside the unfinished candle changes nothing


def test_m1_and_scalp_crossover_in_a_flat_market_is_refused_by_adx(env, monkeypatch):
    def fake_averages(d, fast, slow):
        crosses = np.zeros(len(d), dtype=int)
        crosses[-1] = -1
        return d.close.ewm(span=fast, adjust=False).mean(), d.close.ewm(span=slow, adjust=False).mean(), crosses
    monkeypatch.setattr(rules, "averages", fake_averages)
    monkeypatch.setattr(g.sr, "levels", lambda m5, as_of: ([], []))
    monkeypatch.setattr(g.sr, "adx15", lambda d: 18.0)
    signals, mark, decisions = g.evaluate(fake_data(), env["cfg"], env["led"], datetime(2026, 12, 2, 12, 0, 5, tzinfo=timezone.utc))
    names = [s.strategy for s in signals]
    assert "MA_M1" not in names and "MA_S1" not in names
    for name in ("MA_M1", "MA_S1"):
        assert env["led"].rows(f"SELECT COUNT(*) AS n FROM events WHERE step='flat_skip' AND message LIKE '{name} SELL%ADX 18.0%'")[0]["n"] == 1
    monkeypatch.setattr(g.sr, "adx15", lambda d: 31.0)
    signals, mark, decisions = g.evaluate(fake_data(), env["cfg"], env["led"], datetime(2026, 12, 2, 12, 0, 5, tzinfo=timezone.utc))
    assert "MA_M1" in [s.strategy for s in signals] and "MA_S1" in [s.strategy for s in signals]
