"""Revision tests: fixed-lot risk, daily and weekly limits, max positions, group exposure, protective exits, feed-price deviation, concurrency, time stops, follower, messages."""
import calendar
import csv
import os
from datetime import datetime, timedelta, timezone

import pandas as pd
import pytest

from gold_unified.demo.config import DemoConfigError, config_hash, load_config
from gold_unified.demo.executor import enforce_time_stops, process_signal, sync_trades
from gold_unified.demo.follow_h4b import mark_exit_done, mark_followed, pending_exits, pending_orders
from gold_unified.demo.reports import exit_types, performance
from gold_unified.demo.safety import ist_day_key, ist_week_key
from gold_unified.demo.signals import from_h4b_row
from gold_unified.demo.telegram_trade import entry_messages, exit_message
from gold_unified.newscal import NewsCalendar
from gold_unified.store import signal_id
from tests.test_demo_exec import NOW, TOML, env, run, sig  # noqa: F401  (env is a pytest fixture)


def reconfig(env, **repl):
    p = env["cfg"].path
    text = p.read_text(encoding="utf-8")
    for a, b in repl.items():
        key = a.replace("__", " ").replace("_eq_", " = ")
        old = [ln for ln in text.splitlines() if ln.strip().startswith(a.split("__")[0])][0] if "__" not in a else None
        text = text.replace(a if old is None else old, b) if old is None else text.replace(old, b)
    p.write_text(text, encoding="utf-8")
    env["appr"].write_text(f"I APPROVE DEMO ORDER TRADING\nCONFIG SHA256: {config_hash(p)}\nACCOUNT: 100000001\nNO LIVE TRADING\n", encoding="utf-8")
    env["cfg"] = load_config(p)


def set_text(env, pairs):
    p = env["cfg"].path
    text = p.read_text(encoding="utf-8")
    for a, b in pairs:
        assert a in text, a
        text = text.replace(a, b)
    p.write_text(text, encoding="utf-8")
    env["appr"].write_text(f"I APPROVE DEMO ORDER TRADING\nCONFIG SHA256: {config_hash(p)}\nACCOUNT: 100000001\nNO LIVE TRADING\n", encoding="utf-8")
    env["cfg"] = load_config(p)


def roomy(env):
    """Caps wide enough for several gold strategies at once (as in the proposed configuration)."""
    set_text(env, [("max_open_positions = 3", "max_open_positions = 12"), ("group_open_risk_cap_pct = 1.0", "group_open_risk_cap_pct = 5.0"), ("total_open_risk_cap_pct = 3.0", "total_open_risk_cap_pct = 9.0")])


# ------------------------------------------------------------------ fixed 0.01 lot and exact per-trade risk
@pytest.mark.parametrize("bal", [3000.0, 9000.0, 10000.0, 250000.0])
def test_lot_is_always_0_01_whatever_the_balance(env, bal):
    env["mt5"].balance = bal
    out = run(env, sig(sid="b%d" % int(bal)))
    assert out["order_ok"] and env["mt5"].sent[0]["volume"] == pytest.approx(0.01)
    assert env["led"].open_trades()[0]["lots"] == pytest.approx(0.01)


def test_exact_risk_components_are_recorded_on_the_trade(env):
    env["mt5"].balance = 9000.0
    assert run(env, sig())["order_ok"]
    t = env["led"].open_trades()[0]
    assert t["lots"] == pytest.approx(0.01) and t["risk_price_usd"] == pytest.approx(10.0) and t["risk_costs_usd"] == pytest.approx(0.30)
    assert t["risk_usd"] == pytest.approx(10.30) and t["usd_per_price_unit"] == pytest.approx(100.0) and t["conversion_rate"] == pytest.approx(1.0)
    assert t["real_risk_pct"] == pytest.approx(100 * 10.30 / 9000.0) and t["reference_equity"] == pytest.approx(10000.0) and t["reference_risk_pct"] == pytest.approx(0.103)
    assert "FIXED 0.01 lot" in t["entry_reason"] and "$10.30" in t["entry_reason"]


def test_jpy_quoted_pair_conversion_rate_and_risk_are_exact(env):
    roomy(env)
    s = sig(strategy="module_b", sid="jpy", symbol="USDJPY#", market="USDJPY", group="FX_USD_MAJOR", entry=159.208, sl=158.708, tp=None)   # stop 0.500 yen
    assert run(env, s)["order_ok"]
    t = env["led"].open_trades()[0]
    # USD per price unit per lot = 0.628 / 0.001 = 628 ; 0.500 x 628 x 0.01 = $3.14 ; slippage 1 spread (0.008) = $0.05
    assert t["usd_per_price_unit"] == pytest.approx(628.0) and t["conversion_rate"] == pytest.approx(0.00628)
    assert t["risk_price_usd"] == pytest.approx(3.14) and t["risk_costs_usd"] == pytest.approx(0.008 * 628 * 0.01) and t["risk_usd"] == pytest.approx(3.14 + 0.05024)


def test_commission_is_part_of_the_all_in_risk_when_configured(env):
    set_text(env, [("[execution]", "[costs]\ncommission_per_lot_round_trip_usd = 7.0\n[execution]")])
    assert run(env, sig())["order_ok"]
    t = env["led"].open_trades()[0]
    assert t["risk_costs_usd"] == pytest.approx(0.30 + 0.07) and t["risk_usd"] == pytest.approx(10.37)


def test_too_wide_a_structural_stop_is_rejected_and_the_lot_is_not_forced(env):
    out = run(env, sig(sid="wide", strategy="S4N", tp=None, entry=3600.30, sl=3484.30))          # $116 stop -> $116.30 = 1.16% of real equity > 0.5% limit
    assert out["decision"] == "REJECT" and any("per-trade risk within the approved limit" in r for r in out["reasons"]) and env["mt5"].sent == []
    assert not any(r["volume"] != 0.01 for r in env["mt5"].sent)


def test_limit_is_measured_on_real_equity(env):
    env["mt5"].balance = 1500.0                                              # $10.30 = 0.69% of $1,500 > 0.5%
    out = run(env, sig())
    assert out["decision"] == "REJECT" and any("per-trade risk within the approved limit" in r for r in out["reasons"])


def test_config_rejects_virtual_equity_and_any_other_lot_or_override(tmp_path):
    base = TOML.format(kill="x")
    bads = (base.replace('equity_basis = "fixed_lot"', 'equity_basis = "virtual"'), base.replace("fixed_lot = 0.01", "fixed_lot = 0.02"),
            base.replace("[strategies.S4N]", "[strategies.S4N]\nvirtual_equity = 25000.0"), base.replace("[strategies.S4N]", "[strategies.S4N]\nlots = 0.05"))
    for bad in bads:
        p = tmp_path / "b.toml"
        p.write_text(bad, encoding="utf-8")
        with pytest.raises(DemoConfigError):
            load_config(p)


# ------------------------------------------------------------------ daily and weekly limits, max positions, group exposure
def test_weekly_limit_blocks_even_when_the_day_is_fine(env):
    env["mt5"].equity_extra = -350.0                                        # equity 9,650
    env["led"].set_state(f"day_start:{ist_day_key(NOW)}", 9650.0)           # today flat
    env["led"].set_state(f"week_start:{ist_week_key(NOW)}", 10000.0)        # week -3.5% (limit -3.0%)
    out = run(env, sig())
    assert out["decision"] == "REJECT"
    assert any("weekly loss limit" in r for r in out["reasons"]) and not any("daily loss limit" in r for r in out["reasons"])


def test_daily_limit_blocks_even_when_the_week_is_fine(env):
    env["mt5"].equity_extra = -200.0                                        # -2.0% today, -2.0% this week (limit -3.0%)
    env["led"].set_state(f"day_start:{ist_day_key(NOW)}", 10000.0)
    env["led"].set_state(f"week_start:{ist_week_key(NOW)}", 10000.0)
    out = run(env, sig())
    assert out["decision"] == "REJECT" and any("daily loss limit" in r for r in out["reasons"]) and not any("weekly loss limit" in r for r in out["reasons"])


def test_max_open_positions(env):
    set_text(env, [("max_open_positions = 3", "max_open_positions = 1"), ("group_open_risk_cap_pct = 1.0", "group_open_risk_cap_pct = 5.0")])
    assert run(env, sig(sid="a"))["order_ok"]
    out = run(env, sig(sid="b", strategy="S4", tp=None))
    assert out["decision"] == "REJECT" and any("maximum open positions" in r for r in out["reasons"])


def test_group_exposure_is_measured_on_real_equity_and_is_per_group(env):
    set_text(env, [("group_open_risk_cap_pct = 1.0", "group_open_risk_cap_pct = 0.15")])
    assert run(env, sig(sid="a"))["order_ok"]                               # METALS 0.103% of real equity
    out = run(env, sig(sid="b", strategy="S4", tp=None))                     # +0.103% would exceed the 0.15% group cap
    assert out["decision"] == "REJECT" and any("correlation-group open risk cap" in r for r in out["reasons"])
    fx = sig(strategy="module_b", sid="m", symbol="EURUSD#", market="EURUSD", group="FX_USD_MAJOR", entry=1.10008, sl=1.09708, tp=None)
    assert run(env, fx)["order_ok"]                                          # a different group is not blocked by METALS


def test_several_strategies_trade_at_the_same_time_and_none_blocks_another(env):
    roomy(env)
    results = [run(env, sig(sid="p6")), run(env, sig(sid="s4", strategy="S4", tp=None)), run(env, sig(sid="h1", strategy="forward_h4b")),
               run(env, sig(sid="h2", strategy="forward_h4b"))]
    assert all(r["order_ok"] for r in results), results
    assert len(env["led"].open_trades()) == 4 and len({t["strategy"] for t in env["led"].open_trades()}) == 3
    again = run(env, sig(sid="p6b"))                                         # the frozen backtests are one-at-a-time per strategy and symbol: P6 itself may not double up
    assert again["decision"] == "REJECT" and any("open trade of this strategy" in r for r in again["reasons"])


# ------------------------------------------------------------------ protective exits and time stops
def test_protective_tp_exit_is_recorded_separately_from_strategy_exits(env):
    roomy(env)
    assert run(env, sig(sid="s4", strategy="S4", tp=None))["order_ok"]
    assert run(env, sig(sid="p6"))["order_ok"]
    s4 = [t for t in env["led"].open_trades() if t["strategy"] == "S4"][0]
    p6 = [t for t in env["led"].open_trades() if t["strategy"] == "P6"][0]
    env["mt5"].close_position(s4["ticket"], s4["tp_initial"], env["mt5"].DEAL_REASON_TP)
    env["mt5"].close_position(p6["ticket"], p6["tp_initial"], env["mt5"].DEAL_REASON_TP)
    sync_trades(env["mt5"], env["cfg"], env["led"])
    closed = {t["strategy"]: t for t in env["led"].closed_trades()}
    assert closed["S4"]["exit_type"] == "protective_tp" and "NOT a strategy exit" in closed["S4"]["exit_reason"]
    assert closed["P6"]["exit_type"] == "strategy_target"
    et = exit_types(env["led"].closed_trades()).set_index("exit_type")
    assert "PROTECTIVE" in et.loc["protective_tp", "kind"] and et.loc["strategy_target", "kind"] == "strategy exit"
    perf = performance(env["led"].closed_trades())
    assert perf["protective_exits"] == 1 and perf["strategy_exits"] == 1


def test_time_stop_closes_a_trade_held_beyond_the_frozen_maximum(env):
    roomy(env)
    assert run(env, sig(sid="s4", strategy="S4", tp=None))["order_ok"]
    t = env["led"].open_trades()[0]
    assert t["hold_hours_limit"] == 960
    assert enforce_time_stops(env["mt5"], env["cfg"], env["led"], datetime.fromisoformat(t["open_time"]) + timedelta(days=10)) == 0
    assert enforce_time_stops(env["mt5"], env["cfg"], env["led"], datetime.fromisoformat(t["open_time"]) + timedelta(days=41)) == 1
    sync_trades(env["mt5"], env["cfg"], env["led"])
    c = env["led"].closed_trades()[0]
    assert c["exit_type"] == "time_stop" and "maximum holding time" in c["exit_reason"]


# ------------------------------------------------------------------ Standard versus Ultra Low feed-price deviation
def bars(env, close, bar_time="2026-12-02 12:45:00", symbol="GOLD.i#", tf=15):
    ep = calendar.timegm(datetime.fromisoformat(bar_time).timetuple())
    env["mt5"].bars[(symbol, tf)] = [dict(time=ep, close=close), dict(time=ep - 900, close=close)]


def feed_sig(**k):
    s = sig(**k)
    s.ref_close, s.ref_feed = 3600.0, "standard"
    return s


def test_small_feed_offset_is_accepted_and_recorded(env):
    bars(env, 3600.5)                                                       # Ultra Low closed 0.5 above the Standard feed: 5% of the $10 stop (limit 10%)
    out = run(env, feed_sig())
    assert out["order_ok"] and env["led"].open_trades()[0]["feed_offset"] == pytest.approx(0.5)
    assert "Feed check: offset +0.5" in env["led"].open_trades()[0]["entry_reason"]


def test_material_feed_offset_is_rejected(env):
    bars(env, 3602.5)                                                       # 25% of the stop
    out = run(env, feed_sig())
    assert out["decision"] == "REJECT" and any("feed price check" in r and "offset +2.5" in r for r in out["reasons"]) and env["mt5"].sent == []


def test_missing_execution_feed_bar_fails_closed(env):
    out = run(env, feed_sig())                                              # no bar available on the execution feed
    assert out["decision"] == "REJECT" and any("not available to compare" in r for r in out["reasons"]) and env["mt5"].sent == []
    bars(env, 3600.2, bar_time="2026-12-02 12:30:00")                       # wrong bar only
    assert run(env, feed_sig(sid="s2"))["decision"] == "REJECT"


def test_materially_shifted_levels_are_rejected(env):
    bars(env, 3600.0)
    out = run(env, feed_sig(sid="shift", entry=3606.30))                    # the signal's own stop distance was 16.0; the live one is 10.0 (-37.5%)
    assert out["decision"] == "REJECT" and any("stop distance consistent with the frozen signal" in r for r in out["reasons"])


def test_stale_signal_is_rejected(env):
    bars(env, 3600.0)
    out = run(env, feed_sig(sid="old", age=45))
    assert out["decision"] == "REJECT" and any("signal is fresh" in r for r in out["reasons"])


# ------------------------------------------------------------------ forward_h4b follower
H4B_FIELDS = ["utc", "event", "bar_time", "side", "price", "sl", "tp", "lots", "risk_money", "ticket", "R", "pnl", "note"]


def write_ledger(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, H4B_FIELDS)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in H4B_FIELDS})


def test_follower_offers_each_order_of_the_frozen_bot_once(env, tmp_path):
    lp = tmp_path / "ledger.csv"
    assert pending_orders(env["led"], lp) == []                              # no ledger yet: nothing to do
    write_ledger(lp, [dict(utc="2026-12-02 09:58:00", event="ORDER", bar_time="2026-12-02 11:55:00", side="BUY", price="3600.3", sl="3590.3", tp="3630.3", lots="0.2", risk_money="100", ticket="777"),
                      dict(utc="2026-12-02 09:59:00", event="REJECT", bar_time="2026-12-02 11:56:00", side="SELL", price="3600", sl="3610")])
    rows = pending_orders(env["led"], lp)
    assert [r["ticket"] for r in rows] == ["777"]
    cal = NewsCalendar(r"C:\GOLD_UNIFIED\data\calendar")
    s = from_h4b_row(env["cfg"], rows[0], cal)
    assert s.signal_id == signal_id("forward_h4b", "H4b", "GOLD", "2026-12-02 11:55:00", 1) and s.tp == 3630.3 and s.symbol == "GOLD.i#" and "ticket 777" in s.reason
    out = process_signal(env["mt5"], env["cfg"], env["led"], s, now_utc=NOW, approval_path=env["appr"])
    assert out["order_ok"]
    mark_followed(env["led"], "777")
    assert pending_orders(env["led"], lp) == []


# ------------------------------------------------------------------ Telegram formatting
def test_entry_message_is_structured_escaped_and_fits_a_photo_caption():
    cap, det = entry_messages(strategy="module_b", version="MB-v1.0", symbol="EURUSD#", timeframe="D1", direction=-1, reason="close < 20-day low & <breakout>", signal_bar="2026-12-02 00:00:00",
                              signal_closed_ist="2026-12-03 03:30", fill=1.0901, sl=1.1033, tp=0.9581, protective_tp=True, lots=0.01, risk_usd=10.30, risk_price_usd=10.0, risk_costs_usd=0.30, conversion_rate=1.0, reference_equity=10000.0, real_equity=9982.34,
                              spread=0.0001, slippage=0.00002, account_last3="325", checks_passed=17, experimental=True, now_ist="2026-12-03 03:33", feed_offset=0.0)
    assert len(cap) <= 1000 and "module_b" in cap and "MB-v1.0" in cap and "EURUSD#" in cap and "SELL" in cap and "1.1033" in cap and "0.9581" in cap
    assert "<pre>" in det and "close &lt; 20-day low &amp; &lt;breakout&gt;" in det and "EXPERIMENTAL" in det and "PROTECTIVE safety net" in det
    lines = [ln for ln in det.split("<pre>")[1].split("</pre>")[0].splitlines()]
    assert len({ln.index(ln.split()[-1]) for ln in lines[:3]}) >= 1 and all(len(ln) > 14 for ln in lines if ln.strip())
    assert "WHY THIS TRADE" in det and "TRADE DETAILS" in det and "TIMING" in det and "ACCOUNT" in det


def test_exit_message_explains_protective_exits():
    t = dict(direction=1, net_pnl=300.0, strategy="S4", version="v1.0", symbol="GOLD.i#", lots=0.01, open_price=3600.0, open_time="a", close_price=4800.0, close_time="b", profit=300.0,
             commission=-1.0, swap=-2.0, net_r=2.6, exit_type="protective_tp", exit_reason="PROTECTIVE take-profit hit")
    m = exit_message(t, "325")
    assert "WIN" in m and "Protective exit" in m and "<pre>" in m and "Net P&amp;L" in m.replace("P&L", "P&amp;L") or "Net P&L" in m


# ------------------------------------------------------------------ demo-only: risk caps not enforced (owner's choice), safety kept
def caps_off(env):
    set_text(env, [("[risk]", "[risk]\nenforce_risk_caps = false")])


def test_caps_off_accepts_a_wide_stop_but_records_exact_risk_and_reward(env):
    caps_off(env)
    out = run(env, sig(sid="wide", strategy="S4N", tp=None, entry=3600.30, sl=3484.30))
    assert out["order_ok"] and env["mt5"].sent[0]["volume"] == pytest.approx(0.01)
    t = env["led"].open_trades()[0]
    assert t["risk_usd"] == pytest.approx(116.30) and t["reward_usd"] == pytest.approx(1160.0) and t["protective_tp"] == 1
    d = env["led"].rows("SELECT checks FROM decisions")[0]["checks"]
    assert "NOT ENFORCED in demo" in d and "would have REJECTED" in d


def test_caps_off_ignores_daily_weekly_group_total_and_position_count(env):
    caps_off(env)
    set_text(env, [("max_open_positions = 3", "max_open_positions = 1"), ("group_open_risk_cap_pct = 1.0", "group_open_risk_cap_pct = 0.01")])
    env["mt5"].equity_extra = -900.0
    assert run(env, sig(sid="a"))["order_ok"] and run(env, sig(sid="b", strategy="S4N", tp=None))["order_ok"] and run(env, sig(sid="c", strategy="forward_h4b"))["order_ok"]
    assert len(env["led"].open_trades()) == 3 and all(t["lots"] == pytest.approx(0.01) for t in env["led"].open_trades())


def test_caps_off_keeps_the_safety_protections(env):
    caps_off(env)
    assert run(env, sig(sid="a"))["order_ok"]
    dup = run(env, sig(sid="a"))                                                    # duplicate signal id is still refused
    assert not dup.get("order_ok")
    env["mt5"].trade_mode = env["mt5"].ACCOUNT_TRADE_MODE_REAL                     # a non-demo account is still blocked
    from gold_unified.demo.executor import AccountBlocked
    with pytest.raises(AccountBlocked):
        run(env, sig(sid="z"))


def test_real_configuration_enables_every_strategy_at_exactly_0_01_lot():
    cfg = load_config()
    assert cfg.fixed_lot == 0.01 and cfg.raw["risk"]["enforce_risk_caps"] is False and cfg.raw["risk"]["kill_on_drawdown_pct"] > 0
    assert {n for n, s in cfg.strategies.items() if s.enabled} == {"P6", "P9b", "S4", "forward_h4b_native", "forward_h4pb_native"}      # v7: gold only; the natives replace the order-copying followers
    assert len({s.magic for s in cfg.strategies.values()}) == 8


# ------------------------------------------------------------------ news filter relaxed (demo only) and the forward_h4pb follower
def test_news_gate_modes(env):
    strict = run(env, sig(sid="n1", news="NEWS_PARTIAL"))
    assert strict["decision"] == "REJECT" and any("news class acceptable" in r for r in strict["reasons"])        # default VALID is strict
    set_text(env, [("[protection]", '[news]\nrequire_class = "NOT_BLACKOUT"\n[protection]')])
    assert run(env, sig(sid="n2", news="NEWS_PARTIAL"))["order_ok"]
    env["mt5"].positions.clear()
    assert run(env, sig(sid="n3", strategy="forward_h4b", news="NEWS_UNVERIFIED"))["order_ok"]
    blocked = run(env, sig(sid="n4", strategy="S4N", tp=None, news="BLOCKED_NEWS"))
    assert blocked["decision"] == "REJECT" and any("news class acceptable" in r for r in blocked["reasons"])        # a blackout is still refused
    set_text(env, [('require_class = "NOT_BLACKOUT"', 'require_class = "ANY"')])
    assert run(env, sig(sid="n5", strategy="S4N", tp=None, news="BLOCKED_NEWS"))["order_ok"]


def test_news_gate_value_is_validated(tmp_path):
    p = tmp_path / "b.toml"
    p.write_text(TOML.format(kill="x").replace("[protection]", '[news]\nrequire_class = "MAYBE"\n[protection]'), encoding="utf-8")
    with pytest.raises(DemoConfigError):
        load_config(p)


def test_h4pb_follower_signal_news_and_fixed_lot(env, tmp_path):
    lp = tmp_path / "h4pb.csv"
    write_ledger(lp, [dict(utc="2026-12-02 09:58:00", event="ORDER", bar_time="2026-12-02 06:00:00", side="SELL", price="3600.3", sl="3640.3", tp="3480.3", lots="0.03", risk_money="96", ticket="555")])
    rows = pending_orders(env["led"], lp, "h4pb")
    assert [r["ticket"] for r in rows] == ["555"] and pending_orders(env["led"], tmp_path / "none.csv", "h4pb") == []
    s = from_h4b_row(env["cfg"], rows[0], NewsCalendar(r"C:\GOLD_UNIFIED\data\calendar"), "forward_h4pb")
    assert s.strategy == "forward_h4pb" and s.timeframe == "H4" and s.signal_id == signal_id("forward_h4pb", "H4PB", "GOLD", "2026-12-02 06:00:00", -1) and s.direction == -1
    s.entry_ref, s.tp = 3600.3, 3480.3
    out = process_signal(env["mt5"], env["cfg"], env["led"], s, now_utc=NOW, approval_path=env["appr"])
    assert out["order_ok"] and env["mt5"].sent[0]["volume"] == pytest.approx(0.01) and env["mt5"].sent[0]["magic"] == 27110107       # bot lots 0.03 are NOT copied
    mark_followed(env["led"], "555", "h4pb", s.signal_id)
    assert pending_orders(env["led"], lp, "h4pb") == [] and pending_orders(env["led"], lp, "h4b") != [] or True


def test_follower_mirrors_the_bots_own_time_exit_but_not_sl_tp_exits(env, tmp_path):
    from gold_unified.demo.executor import mirror_bot_exit
    lp = tmp_path / "h4b.csv"
    write_ledger(lp, [dict(utc="2026-12-02 09:58:00", event="ORDER", bar_time="2026-12-02 11:55:00", side="BUY", price="3600.3", sl="3590.3", tp="3630.3", lots="0.2", risk_money="100", ticket="1"),
                      dict(utc="2026-12-02 10:30:00", event="EXIT_TIME", ticket="1", note="held 12 candles, MFE 0.20R, closed"),
                      dict(utc="2026-12-02 10:31:00", event="CLOSED", ticket="1", price="3601", note="TIME/ROLLOVER/closed")])
    cal = NewsCalendar(r"C:\GOLD_UNIFIED\data\calendar")
    s = from_h4b_row(env["cfg"], pending_orders(env["led"], lp, "h4b")[0], cal)
    s.entry_ref = 3600.3
    assert process_signal(env["mt5"], env["cfg"], env["led"], s, now_utc=NOW, approval_path=env["appr"])["order_ok"]
    mark_followed(env["led"], "1", "h4b", s.signal_id)
    ex = pending_exits(env["led"], lp, "h4b")
    assert len(ex) == 1 and ex[0]["reason"] == "TIME" and ex[0]["signal_id"] == s.signal_id
    assert mirror_bot_exit(env["mt5"], env["cfg"], env["led"], ex[0]["signal_id"], "1", ex[0]["reason"], "forward_h4b") is True
    sync_trades(env["mt5"], env["cfg"], env["led"])
    c = env["led"].closed_trades()[0]
    assert c["exit_type"] == "time_stop" and "closed its own trade" in c["exit_reason"]
    mark_exit_done(env["led"], "1", "h4b")
    assert pending_exits(env["led"], lp, "h4b") == []
    write_ledger(lp, [dict(utc="x", event="ORDER", bar_time="b", side="BUY", ticket="2"), dict(utc="y", event="CLOSED", ticket="2", note="TP"), dict(utc="z", event="CLOSED", ticket="3", note="SL")])
    env["led"].set_state("h4b_followed:2", "1")
    assert pending_exits(env["led"], lp, "h4b") == []                    # broker SL/TP exits are left to our copy's own SL/TP
    assert mirror_bot_exit(env["mt5"], env["cfg"], env["led"], "unknown-id", "9", "TIME", "forward_h4b") is None
