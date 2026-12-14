"""BTCUSD demo (S4 only): separation from the gold demo, the approval gate, the order path on a fake broker, the frozen-S4 signal adapter, and one full tick. No real terminal, no Telegram, no real ledger."""
import calendar
import json
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

import btc_demo
from btc_demo import tick as bt
from gold_unified.demo.config import check_approval, config_hash, load_config
from gold_unified.demo.executor import AccountBlocked, NotApproved, enforce_time_stops, flatten_all, manage_trailing, process_signal, sync_trades
from gold_unified.demo.ledger import DemoLedger
from tests.fake_broker import FakeMT5

ROOT = Path(r"C:\GOLD_UNIFIED")
NOW = datetime(2026, 12, 2, 12, 1, tzinfo=timezone.utc)
BTC = "BTCUSD#"


def btc_mt5():
    m = FakeMT5(symbols={BTC: dict(point=0.01, digits=2, tick_size=0.01, tick_value=0.01, vmin=0.01, vstep=0.01, vmax=80, stops=0, filling=2, trade_mode=4, contract=1.0, swap_long=-2417.4,
                                   swap_short=-1611.6, swap_mode=1),
                         "GOLD.i#": dict(point=0.01, digits=2, tick_size=0.01, tick_value=1.0, vmin=0.01, vstep=0.01, vmax=50, stops=0, filling=2, trade_mode=4, contract=100.0, swap_long=-30.0,
                                         swap_short=-5.0, swap_mode=1)})
    m.quotes = {BTC: (60931.35, 60946.35), "GOLD.i#": (3600.0, 3600.3)}
    return m


def sig(sid="b1", direction=-1, entry=60931.35, sl=63000.0, age=2, ref_close=None, bar="2026-12-02 08:00:00"):
    from gold_unified.demo.model import DemoSignal
    return DemoSignal(signal_id=sid, strategy="S4_BTC", version="S4-BTC-v1.0", market="BTCUSD", symbol=BTC, direction=direction, bar_time=bar, timeframe="H4",
                      signal_time_utc=(NOW - timedelta(minutes=age)).isoformat(), entry_ref=entry, sl=sl, tp=None, news_class="VALID", group="CRYPTO", reason="H4 close beyond 80-bar low",
                      source="test", ref_close=ref_close, ref_feed="standard")


@pytest.fixture
def env(tmp_path):
    cfgp = tmp_path / "btc.toml"
    cfgp.write_text(btc_demo.CONFIG.read_text(encoding="utf-8").replace("C:/GOLD_UNIFIED/config/KILL_BTC_DEMO", (tmp_path / "KILL_BTC").as_posix()), encoding="utf-8")
    cfg = load_config(cfgp)
    appr = tmp_path / "BTC_DEMO_APPROVAL.txt"
    appr.write_text(f"I APPROVE DEMO ORDER TRADING\nCONFIG SHA256: {config_hash(cfgp)}\nACCOUNT: 100000001\nNO LIVE TRADING\n", encoding="utf-8")
    m = btc_mt5()
    m.bars[(BTC, m.TIMEFRAME_H4)] = [dict(time=calendar.timegm(datetime(2026, 12, 2, 8, 0).timetuple()), close=60931.35)]
    return dict(cfg=cfg, led=DemoLedger(tmp_path / "btc.db"), mt5=m, appr=appr, tmp=tmp_path, cfgp=cfgp)


def run(env, s):
    return process_signal(env["mt5"], env["cfg"], env["led"], s, now_utc=NOW, approval_path=env["appr"])


# ------------------------------------------------------------------ separation from the gold demo
def test_btc_demo_is_a_separate_system_from_the_gold_demo():
    b, g = load_config(btc_demo.CONFIG), load_config()
    assert list(b.strategies) == ["S4_BTC", "H4B_BTC"] and b.strategies["S4_BTC"].symbol_map == {"BTCUSD": "BTCUSD#"} and b.fixed_lot == 0.01
    assert b.strategies["S4_BTC"].magic == 27110201 and b.strategies["S4_BTC"].magic not in {s.magic for s in g.strategies.values()}
    assert b.kill_file != g.kill_file and btc_demo.LEDGER != ROOT / "data" / "demo_ledger.db" and btc_demo.APPROVAL != ROOT / "config" / "DEMO_APPROVAL.txt"
    assert not any("BTC" in json.dumps(s.symbol_map) for s in g.strategies.values())                      # nothing of BTC in the gold configuration
    assert "S4_BTC" not in g.strategies and b.account_number == g.account_number
    assert not check_approval(b, ROOT / "config" / "DEMO_APPROVAL.txt")[0]                                # the gold approval does not approve BTC
    assert not check_approval(g, btc_demo.APPROVAL)[0] or not btc_demo.APPROVAL.exists()                    # and the BTC approval file (when it exists) does not approve gold
    import re
    code = "".join(re.sub(r"#.*", "", re.sub(r'"""[\s\S]*?"""', "", p.read_text(encoding="utf-8"))) for p in (ROOT / "btc_demo").glob("*.py"))      # code only: no docstrings, no comments
    code = code.replace('"config/DEMO_APPROVAL.txt"', "").replace("GOLD_WATCH_TERMINALS", "")      # the message text the BTC tick re-labels; the shared .env key that lists the terminal paths                                                  # the message text the BTC tick re-labels
    for gold in (r"(?<!btc_)demo_ledger\.db", r"(?<!btc_)demo_execution\.toml", r"(?<!BTC_)DEMO_APPROVAL\.txt", r"update_gold_store", r"data.{0,12}gold", r"GOLD"):
        assert not re.search(gold, code), gold                                                              # nothing of the gold system is referenced


def test_the_btc_engine_never_touches_gold_positions(env):
    m = env["mt5"]
    run(env, sig())
    m.positions.append(NS(ticket=555, symbol="GOLD.i#", type=0, volume=0.01, price_open=3600.0, sl=3590.0, tp=3630.0, magic=27110104, comment="gold", time=m.t, profit=0.0))
    assert flatten_all(m, env["cfg"], env["led"], "test kill") == 1                                         # only the BTC position
    assert [p.ticket for p in m.positions] == [555]
    sync_trades(m, env["cfg"], env["led"])
    assert [p.ticket for p in m.positions] == [555]


# ------------------------------------------------------------------ approval, account, gates
def test_no_order_without_the_btc_approval_or_after_a_config_edit(env):
    with pytest.raises(NotApproved):
        process_signal(env["mt5"], env["cfg"], env["led"], sig(), now_utc=NOW, approval_path=env["tmp"] / "missing.txt")
    env["cfgp"].write_text(env["cfgp"].read_text(encoding="utf-8") + "\n# edit\n", encoding="utf-8")
    with pytest.raises(NotApproved):
        run(env, sig(sid="b2"))
    assert env["mt5"].sent == []


@pytest.mark.parametrize("kw", [dict(trade_mode=2), dict(login=111222333), dict(server="Other-Live"), dict(algo=False)])
def test_every_non_approved_account_is_blocked(env, kw):
    for k, v in kw.items():
        setattr(env["mt5"], "algo" if k == "algo" else k, v)
    with pytest.raises(AccountBlocked):
        run(env, sig())
    assert env["mt5"].sent == []


def test_accepted_btc_order_is_fixed_lot_protected_and_recorded(env):
    out = run(env, sig())
    assert out["decision"] == "ACCEPT" and out["order_ok"]
    req = env["mt5"].sent[0]
    stop_dist = 63000.0 - 60931.35                                                                         # a SELL fills at the bid
    assert req["symbol"] == BTC and req["volume"] == pytest.approx(0.01) and req["magic"] == 27110201 and req["deviation"] == 2000
    assert req["sl"] == 63000.0 and req["tp"] == pytest.approx(round(60931.35 - 3 * stop_dist, 2))       # simple S4 (3 Dec 2026): the target starts at 3R and is trailed
    t = env["led"].open_trades()[0]
    assert t["strategy"] == "S4_BTC" and t["status"] == "OPEN" and t["protective_tp"] == 0 and t["symbol"] == BTC and "SL and TP verified" in t["entry_reason"]
    assert t["risk_price_usd"] == pytest.approx(stop_dist * 0.01)                                         # 0.01 BTC: $1 per $1 move per lot x 0.01
    assert t["risk_usd"] == pytest.approx(stop_dist * 0.01 + 15.0 * 0.01)                                 # plus one spread ($15) of exit slippage


def test_stale_signal_wrong_feed_and_duplicate_are_rejected(env):
    assert run(env, sig(sid="old", age=25))["decision"] == "REJECT" and env["mt5"].sent == []
    bad = btc_mt5()
    bad.bars[(BTC, bad.TIMEFRAME_H4)] = [dict(time=calendar.timegm(datetime(2026, 12, 2, 8, 0).timetuple()), close=60931.35 + 400.0)]      # 400 off = 19% of the stop (limit 10%)
    env2 = dict(env, mt5=bad)
    r = run(env2, sig(sid="feed", ref_close=60931.35))
    assert r["decision"] == "REJECT" and any("feed price check" in x for x in r["reasons"]) and bad.sent == []
    assert run(env, sig(sid="dup"))["order_ok"] and run(env, sig(sid="dup"))["decision"] == "DUPLICATE" and len(env["mt5"].sent) == 1


class Peak:
    def __init__(self, p):
        self.p = p

    def peak_since(self, t):
        return self.p


def test_trailing_follows_the_peak_by_1_2_r_and_never_loosens(env):
    from dataclasses import replace                                      # the standard (frozen) trailing, still available with variant = "standard"
    cfg = env["cfg"]
    env["cfg"] = replace(cfg, strategies={"S4_BTC": replace(cfg.strategies["S4_BTC"], trailing="peak_trail_r", trail_value=1.2)})
    run(env, sig(sid="t1"))
    t = env["led"].open_trades()[0]                                                                        # SELL, risk 2068.65, trail 1.2R = 2482.38 above the trough
    env["mt5"].quotes[BTC] = (57000.0, 57015.0)
    assert manage_trailing(env["mt5"], env["cfg"], env["led"], Peak(57000.0), env["appr"]) == 1
    assert env["mt5"].positions[0].sl == pytest.approx(round(57000.0 + 1.2 * abs(t["open_price"] - t["sl_initial"]), 2))
    assert manage_trailing(env["mt5"], env["cfg"], env["led"], Peak(58500.0), env["appr"]) == 0            # a higher trough: never loosens


def test_the_40_day_time_stop_closes_the_position(env):
    run(env, sig(sid="ts"))
    t = env["led"].open_trades()[0]
    opened = datetime.fromisoformat(t["open_time"])
    assert enforce_time_stops(env["mt5"], env["cfg"], env["led"], opened + timedelta(hours=959)) == 0
    assert enforce_time_stops(env["mt5"], env["cfg"], env["led"], opened + timedelta(hours=961)) == 1 and env["mt5"].positions == []


# ------------------------------------------------------------------ signals from the frozen S4
def test_candidates_become_btc_demo_signals_with_their_own_ids():
    cfg = load_config(btc_demo.CONFIG)
    c = dict(signal_time_utc="2026-11-21 06:00:00+00:00", bar_open_server="2026-11-21 04:00:00", bar_close=55778.65,
             sig=dict(dir=-1, sl=59347.01, entry_price=55778.65, atr=1427.34, setup="H4 close beyond 80-bar low", confirmation="H4 EMA50 slope agrees", level_price=57757.05))
    (s,) = bt.to_demo_signals([c], cfg)
    assert (s.strategy, s.symbol, s.direction, s.timeframe, s.tp, s.news_class, s.ref_feed) == ("S4_BTC", "BTCUSD#", -1, "H4", None, "VALID", "standard")
    from gold_unified.store import signal_id
    assert s.signal_id == signal_id("S4_BTC", "S4-BTC-v1.0", "BTCUSD", "2026-11-21 04:00:00", -1) and s.signal_id != signal_id("S4", "v1.0", "GOLD", "2026-11-21 04:00:00", -1)


def test_the_adapter_reproduces_the_research_run_of_the_frozen_s4(tmp_path):
    store = tmp_path / "h4.parquet"
    shutil.copy(ROOT / "work" / "btc_bt" / "BTC_H4_utc.parquet", store)                                    # the frame the BTC backtest used
    out = tmp_path / "o.json"
    r = subprocess.run([sys.executable, "-I", str(ROOT / "btc_demo" / "s4_btc_adapter.py"), "signals", "--store", str(store), "--lookback", "100000", "--out", str(out)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-300:]
    c = json.loads(out.read_text(encoding="utf-8"))["candidates"]
    assert sum(1 for x in c if x["signal_time_utc"] >= "2018-01-01") == 516                                 # the 516 signals of the BTC backtest report
    assert all(x["bar_open_server"] and x["sig"]["dir"] in (-1, 1) and x["sig"]["sl"] > 0 for x in c)


# ------------------------------------------------------------------ the tick
class Term(FakeMT5):
    def initialize(self, *a, **k):
        return True

    def shutdown(self):
        return True

    def last_error(self):
        return (0, "ok")

    def copy_rates_range(self, *a, **k):
        return None


class NoTelegram:
    def __init__(self, env):
        self.configured = False

    def send(self, *a, **k):
        return 0


@pytest.fixture
def tickenv(env, monkeypatch):
    t = btc_mt5()
    term = Term(symbols=t.symbols)
    term.quotes = t.quotes
    term.bars[(BTC, term.TIMEFRAME_H4)] = [dict(time=calendar.timegm(datetime(2026, 12, 2, 8, 0).timetuple()), close=60931.35)]
    monkeypatch.setitem(sys.modules, "MetaTrader5", term)
    monkeypatch.setattr("gold_unified.demo.telegram_trade.Notifier", NoTelegram)
    monkeypatch.setattr(bt, "HEARTBEAT", env["tmp"] / "hb.json")

    class NoLock:                                                    # the real MT5 lock is shared with the live tasks and can be held for minutes: the test must not depend on it
        def __init__(self, *a, **k):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False
    monkeypatch.setattr("gold_unified.lock.FileLock", NoLock)
    return dict(env, term=term)


def test_tick_is_idle_without_approval_and_sleeps_when_nothing_is_due(tickenv):
    e = tickenv
    r = bt.run_tick(NOW, config_path=e["cfgp"], approval_path=e["tmp"] / "nope.txt", ledger_path=e["tmp"] / "t.db")
    assert r["state"] == "idle" and "BTC_DEMO_APPROVAL.txt" in r["reason"] and e["term"].sent == []
    led = DemoLedger(e["tmp"] / "t2.db")
    _, close = bt.due(NOW, None)
    led.set_state("last_processed_h4", close.isoformat())
    led.set_state("last_processed_m5", bt.due_m5(NOW, None, e["cfg"])[1].isoformat())
    led.close()
    r = bt.run_tick(NOW, config_path=e["cfgp"], approval_path=e["appr"], ledger_path=e["tmp"] / "t2.db")
    assert r["state"] == "sleeping" and e["term"].sent == []


def test_a_closed_h4_bar_runs_the_whole_flow_once(tickenv):
    e = tickenv
    ok, close = bt.due(NOW, None)
    assert ok
    s = sig(sid="tick1", age=2)
    r = bt.run_tick(NOW, config_path=e["cfgp"], approval_path=e["appr"], ledger_path=e["tmp"] / "t3.db", collect_fn=lambda cfg, now: ([s], dict(added=1, gap=False)), collect_m5_fn=lambda cfg, now: [])
    assert r["state"] == "awake" and r["orders"] == ["S4_BTC BTCUSD#"] and len(e["term"].sent) == 1 and e["term"].sent[0]["magic"] == 27110201
    r2 = bt.run_tick(NOW + timedelta(minutes=5), config_path=e["cfgp"], approval_path=e["appr"], ledger_path=e["tmp"] / "t3.db", collect_fn=lambda cfg, now: ([s], dict(added=0, gap=False)), collect_m5_fn=lambda cfg, now: [])
    assert len(e["term"].sent) == 1 and r2["orders"] == []                                                  # the bar is processed once; the open position keeps the tick awake but nothing is re-sent
    led = DemoLedger(e["tmp"] / "t3.db")
    assert led.get_state("last_processed_h4") == close.isoformat()


# ------------------------------------------------------------------ h4b on BTCUSD (owner, 4 Dec 2026)
def test_h4b_btc_has_the_same_rules_as_the_gold_h4b():
    b, g = load_config(btc_demo.CONFIG).strategies["H4B_BTC"], load_config().strategies["forward_h4b_native"]
    for field in ("variant", "session_hours", "timeframe", "tp_rr", "sl_from_fill", "trailing", "trail_value", "require_news_class", "max_signal_age_min", "max_entry_drift", "allow_concurrent",
                  "no_entry_after_server_minute", "flatten_server_minute", "time_stop_bars", "max_hold_bars", "bar_minutes", "max_hold_hours"):
        assert getattr(b, field) == getattr(g, field), field
    assert b.magic == 27110202


def test_h4b_btc_is_checked_only_in_the_weekday_windows():
    cfg = load_config(btc_demo.CONFIG)
    at = lambda day, h, m: datetime(2026, 12, day, h, m, 30, tzinfo=timezone.utc)
    assert bt.due_m5(at(2, 9, 0), None, cfg)[0] and bt.due_m5(at(2, 16, 0), None, cfg)[0]
    assert not bt.due_m5(at(2, 6, 0), None, cfg)[0] and not bt.due_m5(at(2, 23, 0), None, cfg)[0]
    assert not bt.due_m5(at(5, 9, 0), None, cfg)[0]                                                          # Saturday
    assert not bt.due_m5(at(2, 9, 0), bt.due_m5(at(2, 9, 0), None, cfg)[1].isoformat(), cfg)[0]


def test_an_h4b_btc_signal_is_ordered_with_stop_2atr_target_3r_and_closed_before_server_midnight(env):
    from gold_unified.demo.executor import manage_native_exits
    from gold_unified.newscal import NewsCalendar
    c = dict(variant="trail", bar_time="2026-12-02 13:55:00", bar_close="2026-12-02 14:00:00", side=-1, close=60931.35, sl_dist=250.0, session="london", range_low=60940.0, range_high=61300.0)
    (s,) = bt.to_h4b_signals([c], env["cfg"], NewsCalendar(ROOT / "data" / "calendar"))
    assert (s.strategy, s.symbol, s.timeframe, s.direction, s.sl_dist) == ("H4B_BTC", BTC, "M5", -1, 250.0)
    m = env["mt5"]
    m.bars[(BTC, m.TIMEFRAME_M5)] = [dict(time=calendar.timegm(datetime(2026, 12, 2, 13, 55).timetuple()), close=60931.35)]
    from dataclasses import replace
    out = process_signal(m, env["cfg"], env["led"], replace(s, news_class="VALID"), now_utc=datetime(2026, 12, 2, 12, 1, tzinfo=timezone.utc), approval_path=env["appr"])
    assert out["order_ok"], out
    req = m.sent[0]
    assert req["magic"] == 27110202 and req["sl"] == pytest.approx(60931.35 + 250.0) and req["tp"] == pytest.approx(60931.35 - 750.0)
    assert manage_native_exits(m, env["cfg"], env["led"], datetime(2026, 12, 2, 21, 0, tzinfo=timezone.utc)) == 0      # 23:00 server
    assert manage_native_exits(m, env["cfg"], env["led"], datetime(2026, 12, 2, 21, 56, tzinfo=timezone.utc)) == 1     # 23:56 server: flat


def test_h4b_btc_gives_no_weekend_signal():
    import importlib.util
    spec = importlib.util.spec_from_file_location("h4b_btc_adapter", ROOT / "btc_demo" / "h4b_btc_adapter.py")
    a = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(a)
    assert a.weekday("2026-12-04 15:00:00") and not a.weekday("2026-12-05 15:00:00") and not a.weekday("2026-12-06 15:00:00")
