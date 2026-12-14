"""GB4 rule C demo: separation, approval and code lock, the order path and rule C on a fake broker, the signal function against the backtest, and the tick. No real terminal, Telegram or ledger."""
import calendar
import shutil
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import pytest

import gb4_demo
from gb4_demo import tick as g
from gold_unified.demo.config import check_approval, config_hash, load_config
from gold_unified.demo.executor import NotApproved, process_signal
from gold_unified.demo.ledger import DemoLedger
from gold_unified.demo.model import DemoSignal
from tests.fake_broker import FakeMT5

ROOT = Path(r"C:\GOLD_UNIFIED")
NOW = datetime(2026, 12, 2, 12, 1, tzinfo=timezone.utc)
GOLD = "GOLD.i#"
ENTRY_BAR = calendar.timegm(datetime(2026, 12, 2, 14, 0).timetuple())          # server epoch of the entry candle


def sig(sid="g1", rr=4.0, age=1):
    return DemoSignal(signal_id=sid, strategy="GB4_C", version="GB4C-v1.0", market="GOLD", symbol=GOLD, direction=1, bar_time="2026-12-02 13:00:00", timeframe="H1",
                      signal_time_utc=(NOW - timedelta(minutes=age)).isoformat(), entry_ref=3600.0, sl=3580.0, tp=None, group="GOLD", reason="test", source="test", payload=dict(rr=rr), sl_dist=20.0)


@pytest.fixture
def env(tmp_path):
    cfgp = tmp_path / "gb4.toml"
    cfgp.write_text(gb4_demo.CONFIG.read_text(encoding="utf-8").replace("C:/GOLD_UNIFIED/config/KILL_GB4_DEMO", (tmp_path / "KILL").as_posix()), encoding="utf-8")
    appr = tmp_path / "GB4_DEMO_APPROVAL.txt"
    appr.write_text(f"I APPROVE DEMO ORDER TRADING\nCONFIG SHA256: {config_hash(cfgp)}\nACCOUNT: 100000001\nNO LIVE TRADING\n", encoding="utf-8")
    m = FakeMT5()
    m.t = ENTRY_BAR + 70
    return dict(cfg=load_config(cfgp), cfgp=cfgp, appr=appr, led=DemoLedger(tmp_path / "gb4.db"), mt5=m, tmp=tmp_path)


def order(env, s):
    return process_signal(env["mt5"], g.with_target(env["cfg"], s), env["led"], s, now_utc=NOW, approval_path=env["appr"])


def bars(env, *closes):
    """Closed H1 candles from the entry candle on, newest first (the fake broker's order)."""
    env["mt5"].bars[(GOLD, 60)] = [dict(time=ENTRY_BAR + 3600 * i, close=c) for i, c in enumerate(closes)][::-1]


def rule_c(env):
    return g.manage_rule_c(env["mt5"], env["cfg"], env["led"], env["appr"])


# ------------------------------------------------------------------ separation, approval, lock
def test_separate_from_the_other_demos():
    c, gold, btc = load_config(gb4_demo.CONFIG), load_config(), load_config(ROOT / "config" / "btc_demo_execution.toml")
    assert list(c.strategies) == ["GB4_C"] and c.strategies["GB4_C"].magic == 27110301 and c.fixed_lot == 0.01 and not c.strategies["GB4_C"].allow_concurrent
    assert c.strategies["GB4_C"].magic not in {s.magic for x in (gold, btc) for s in x.strategies.values()}
    assert len({c.kill_file, gold.kill_file, btc.kill_file}) == 3 and gb4_demo.LEDGER.name == "gb4_demo_ledger.db"
    for other in ("DEMO_APPROVAL.txt", "BTC_DEMO_APPROVAL.txt"):
        assert not check_approval(c, ROOT / "config" / other)[0]


def test_the_shipped_config_locks_the_current_rule_files_and_a_change_stops_it(tmp_path):
    cfg = load_config(gb4_demo.CONFIG)
    assert g.check_lock(cfg) == (True, "rules locked")
    for f in gb4_demo.LOCKED_FILES:
        (tmp_path / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / f, tmp_path / f)
    assert g.check_lock(cfg, tmp_path)[0]
    with open(tmp_path / "research" / "h1_momentum" / "backtest_volume10.py", "a", encoding="utf-8") as h:
        h.write("# changed\n")
    ok, why = g.check_lock(cfg, tmp_path)
    assert not ok and "backtest_volume10.py" in why


def test_no_order_without_approval(env):
    with pytest.raises(NotApproved):
        process_signal(env["mt5"], g.with_target(env["cfg"], sig()), env["led"], sig(), now_utc=NOW, approval_path=env["tmp"] / "missing.txt")
    assert env["mt5"].sent == []


# ------------------------------------------------------------------ orders
@pytest.mark.parametrize("rr", [3.0, 4.0])
def test_order_is_fixed_lot_with_stop_and_target_from_the_fill_price(env, rr):
    assert order(env, sig(rr=rr))["order_ok"]
    req = env["mt5"].sent[0]
    assert req["volume"] == 0.01 and req["magic"] == 27110301 and req["sl"] == pytest.approx(3600.30 - 20) and req["tp"] == pytest.approx(3600.30 + rr * 20)
    assert env["led"].open_trades()[0]["protective_tp"] == 0


def test_one_trade_at_a_time_and_unknown_target_refused(env):
    order(env, sig(sid="a"))
    assert order(env, sig(sid="b"))["decision"] == "REJECT" and len(env["mt5"].sent) == 1
    with pytest.raises(ValueError):
        g.with_target(env["cfg"], sig(rr=10.0))


# ------------------------------------------------------------------ rule C
def test_stop_stays_without_an_h1_close_above_one_r(env):
    order(env, sig())
    bars(env, 3620.0, 3620.3)                                                     # +1R is 3620.30 from the fill: equal or below does not count
    env["mt5"].quotes[GOLD] = (3640.0, 3640.3)
    assert rule_c(env) == dict(moved=0, closed=0) and env["mt5"].positions[0].sl == pytest.approx(3580.30)


def test_close_above_one_r_moves_the_stop_once_and_it_stays(env):
    order(env, sig())
    bars(env, 3625.0)
    env["mt5"].quotes[GOLD] = (3625.0, 3625.3)
    assert rule_c(env)["moved"] == 1 and env["mt5"].positions[0].sl == pytest.approx(3620.30) and env["mt5"].positions[0].tp == pytest.approx(3680.30)
    bars(env, 3625.0, 3660.0)
    assert rule_c(env) == dict(moved=0, closed=0)


def test_candles_before_the_entry_do_not_count(env):
    order(env, sig())
    env["mt5"].bars[(GOLD, 60)] = [dict(time=ENTRY_BAR - 3600, close=3700.0)]
    env["mt5"].quotes[GOLD] = (3640.0, 3640.3)
    assert rule_c(env) == dict(moved=0, closed=0)


def test_price_already_back_at_the_level_closes_the_trade(env):
    order(env, sig())
    bars(env, 3625.0)
    env["mt5"].quotes[GOLD] = (3619.0, 3619.3)
    assert rule_c(env)["closed"] == 1 and env["mt5"].positions == []


def test_too_near_for_the_broker_waits_then_moves(env):
    order(env, sig())
    bars(env, 3625.0)
    env["mt5"].symbols[GOLD]["stops"] = 100                                       # broker minimum distance $1.00
    env["mt5"].quotes[GOLD] = (3620.8, 3621.1)
    assert rule_c(env) == dict(moved=0, closed=0) and env["mt5"].positions[0].sl == pytest.approx(3580.30)
    env["mt5"].quotes[GOLD] = (3623.0, 3623.3)
    assert rule_c(env)["moved"] == 1


def test_closes_after_48_h1_candles(env):
    order(env, sig())
    bars(env, *[3601.0] * 47)
    assert rule_c(env)["closed"] == 0
    bars(env, *[3601.0] * 48)
    assert rule_c(env)["closed"] == 1 and env["mt5"].positions == []


# ------------------------------------------------------------------ safety stops
def test_own_loss_kill_ignores_other_trades_and_flattens_only_its_own(env):
    from types import SimpleNamespace as NS
    order(env, sig())
    other = NS(ticket=5, symbol=GOLD, type=0, volume=0.01, price_open=3600.0, sl=3500.0, tp=3700.0, magic=27110109, comment="x", time=env["mt5"].t, profit=-5000.0)
    env["mt5"].positions.append(other)
    assert not g.enforce_kill(env["mt5"], env["cfg"], env["led"])["killed"]
    env["mt5"].positions[0].profit = -1001.0
    r = g.enforce_kill(env["mt5"], env["cfg"], env["led"])
    assert r["killed"] and r["flattened"] == 1 and [p.ticket for p in env["mt5"].positions] == [5]


def test_fall_in_r(env):
    class L:
        def closed_trades(self):
            return [dict(net_r=x) for x in (3, -1, -1, 4, -1, -1, -1)]
    assert g.fall_r(L()) == pytest.approx(3.0) and load_config(gb4_demo.CONFIG).raw["rule"]["stop_new_entries_at_fall_r"] == 22.0


# ------------------------------------------------------------------ signals: the same as the backtest
def test_signals_from_matches_the_backtest_candle_by_candle():
    sys.path.insert(0, str(ROOT / "research" / "h1_momentum"))
    import backtest as b
    import backtest_owner_rule as o
    import backtest_volume10 as v
    if not (b.RAW / "H1.csv.gz").exists():
        pytest.skip("research candles not on this PC")
    read = lambda tf: pd.read_csv(b.RAW / f"{tf}.csv.gz", parse_dates=["time"]).sort_values("time").reset_index(drop=True)
    h1, h4, d1 = read("H1"), read("H4"), read("D1")
    buy, strong = v.signals(h1, "V1")[0], o.strong_market(h1, h4, d1)
    hits = [i for i in buy.nonzero()[0] if i > 20000][-40:]
    seen = set()
    for i in hits + [hits[-1] - 1]:
        end = h1.time.iat[i] + pd.Timedelta(hours=1)                               # what the live bot has: 1000 candles of each, up to this candle's close
        got = g.signals_from(h1.iloc[i - 999:i + 1].reset_index(drop=True), h4[h4.time < end].tail(1000).reset_index(drop=True), d1[d1.time < end].tail(1000).reset_index(drop=True), GOLD)
        assert len(got) == int(buy[i] != 0)
        if got:
            s = got[0]
            assert s.payload["rr"] == (4.0 if strong[i] else 3.0) and s.sl_dist == pytest.approx(1.5 * b.atr_before(h1).iat[i], rel=1e-6) and s.entry_ref == h1.close.iat[i]
            seen.add(s.payload["rr"])
    assert seen


# ------------------------------------------------------------------ the tick
class Term(FakeMT5):
    def initialize(self, *a, **k):
        return True

    def shutdown(self):
        return True

    def last_error(self):
        return (0, "ok")


@pytest.fixture
def tickenv(env, monkeypatch):
    term = Term()
    term.t = ENTRY_BAR + 70

    class NoTelegram:
        configured = False

        def __init__(self, e):
            pass

        def send(self, *a, **k):
            return 0

    class NoLock:
        def __init__(self, *a, **k):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False
    monkeypatch.setitem(sys.modules, "MetaTrader5", term)
    monkeypatch.setattr("gold_unified.demo.telegram_trade.Notifier", NoTelegram)
    monkeypatch.setattr("gold_unified.lock.FileLock", NoLock)
    monkeypatch.setattr(g, "HEARTBEAT", env["tmp"] / "hb.json")
    return dict(env, term=term)


def tick(e, when, found, ledger="t.db", approval=None):
    return g.run_tick(when, config_path=e["cfgp"], approval_path=approval or e["appr"], ledger_path=e["tmp"] / ledger, collect_fn=lambda cfg, now, mt5, close: (found, True))


def test_tick_idle_without_approval(tickenv):
    r = tick(tickenv, NOW, [sig()], approval=tickenv["tmp"] / "none.txt")
    assert r["state"] == "idle" and "GB4_DEMO_APPROVAL.txt" in r["reason"] and tickenv["term"].sent == []


def test_tick_places_one_order_once_per_candle(tickenv):
    r = tick(tickenv, NOW, [sig()])
    assert r["orders"] == ["GB4_C GOLD.i#"] and len(tickenv["term"].sent) == 1
    assert tick(tickenv, NOW + timedelta(minutes=1), [sig()])["orders"] == [] and len(tickenv["term"].sent) == 1


def test_tick_sleeps_after_the_candle_is_handled(tickenv):
    assert tick(tickenv, NOW, [])["orders"] == []
    assert tick(tickenv, NOW + timedelta(minutes=1), [sig()])["state"] == "sleeping" and tickenv["term"].sent == []


def test_tick_blocks_new_entries_after_the_rule_fall(tickenv):
    led = DemoLedger(tickenv["tmp"] / "f.db")
    for i in range(23):
        led.add_trade(ticket=i + 1, signal_id=f"old{i}", strategy="GB4_C", status="CLOSED", close_time=f"2026-11-{i + 1:02d}", net_r=-1.0, net_pnl=-1.0, direction=1, lots=0.01)
        led.set_state(f"exit_notified:{i + 1}", "1")
    led.close()
    assert tick(tickenv, NOW, [sig()], ledger="f.db")["orders"] == [] and tickenv["term"].sent == []


def test_a_signal_is_retried_when_the_demo_terminal_fails_once(tickenv, monkeypatch):
    term, calls = tickenv["term"], []
    monkeypatch.setattr(term, "initialize", lambda *a, **k: bool(calls.append(1)) or len(calls) > 1, raising=False)
    assert tick(tickenv, NOW, [sig()], ledger="r.db")["state"] == "mt5_error" and term.sent == []
    assert tick(tickenv, NOW + timedelta(minutes=1), [sig()], ledger="r.db")["orders"] == ["GB4_C GOLD.i#"] and len(term.sent) == 1


def test_a_signal_is_retried_when_algo_trading_is_off_for_a_moment(tickenv):
    term = tickenv["term"]
    term.algo = False
    r = tick(tickenv, NOW, [sig()], ledger="a.db")
    assert r["state"] == "blocked" and "algo trading is OFF" in r["reason"] and term.sent == []
    term.algo = True
    assert tick(tickenv, NOW + timedelta(minutes=1), [sig()], ledger="a.db")["orders"] == ["GB4_C GOLD.i#"] and len(term.sent) == 1
