"""Demo execution: approval gate, hard account block, gates, protection verification, duplicates, kill switch, trailing, exits and costs (fake broker)."""
from datetime import datetime, timedelta, timezone

import pytest

from gold_unified.demo.config import DemoConfigError, config_hash, load_config
from gold_unified.demo.executor import (AccountBlocked, NotApproved, enforce_kill, flatten_all, manage_trailing, modify_sltp, process_signal, sync_trades)
from gold_unified.demo.ledger import DemoLedger
from gold_unified.demo.model import DemoSignal
from tests.fake_broker import FakeMT5

NOW = datetime(2026, 12, 2, 10, 0, tzinfo=timezone.utc)

TOML = """
[meta]
mode = "DEMO_ONLY"
[account]
number = 100000001
server = "XMGlobal-MT5 2"
allowed_servers = ["XMGlobal-MT5 2"]
terminal_path = "C:/x/terminal64.exe"
required_trade_mode = "DEMO"
[sizing]
equity_basis = "fixed_lot"
fixed_lot = 0.01
reporting_reference_equity = 10000.0
[risk]
per_trade_risk_limit_pct = 0.5
exit_slippage_allowance_spreads = 1.0
daily_loss_limit_pct = 1.5
weekly_loss_limit_pct = 3.0
max_open_positions = 3
group_open_risk_cap_pct = 1.0
total_open_risk_cap_pct = 3.0
max_spread_to_stop_ratio = 0.15
max_entry_drift_to_stop_ratio = 0.25
max_feed_offset_to_stop_ratio = 0.10
max_stop_distance_change_ratio = 0.20
kill_switch_file = "{kill}"
kill_on_drawdown_pct = 10.0
[protection]
require_sl = true
require_tp = true
protective_tp_r = 10.0
[execution]
deviation_points = 30
[strategies.P6]
enabled = true
timeframe = "M15"
magic = 27110102
has_native_tp = true
trailing = "none"
max_signal_age_min = 10
[strategies.P6.symbol_map]
GOLD = "GOLD.i#"
[strategies.S4N]
enabled = true
timeframe = "H4"
magic = 27110105
has_native_tp = false
trailing = "peak_trail_r"
trail_value = 1.2
max_signal_age_min = 20
[strategies.S4N.symbol_map]
GOLD = "GOLD.i#"
[strategies.module_b]
enabled = true
experimental = true
timeframe = "D1"
magic = 27110101
has_native_tp = false
trailing = "chandelier_close_d1"
trail_value = 3.0
max_signal_age_min = 60
[strategies.module_b.symbol_map]
EURUSD = "EURUSD#"
USDJPY = "USDJPY#"
[strategies.S4]
enabled = true
timeframe = "H4"
magic = 27110104
has_native_tp = false
trailing = "peak_trail_r"
trail_value = 1.2
max_signal_age_min = 20
max_hold_hours = 960
[strategies.S4.symbol_map]
GOLD = "GOLD.i#"
[strategies.forward_h4b]
enabled = true
timeframe = "M5"
magic = 27110106
has_native_tp = true
trailing = "none"
max_signal_age_min = 10
allow_concurrent = true
source = "forward_h4b_ledger"
[strategies.forward_h4b.symbol_map]
GOLD = "GOLD.i#"
[strategies.forward_h4pb]
enabled = true
timeframe = "H4"
magic = 27110107
has_native_tp = true
trailing = "none"
max_signal_age_min = 20
max_hold_hours = 120
allow_concurrent = true
source = "forward_h4pb_ledger"
[strategies.forward_h4pb.symbol_map]
GOLD = "GOLD.i#"
[strategies.P9b]
enabled = false
timeframe = "M15"
magic = 27110103
has_native_tp = true
trailing = "none"
[strategies.P9b.symbol_map]
GOLD = "GOLD.i#"
"""


@pytest.fixture
def env(tmp_path):
    cfgp = tmp_path / "demo_execution.toml"
    cfgp.write_text(TOML.format(kill=(tmp_path / "KILL_DEMO").as_posix()), encoding="utf-8")
    cfg = load_config(cfgp)
    appr = tmp_path / "DEMO_APPROVAL.txt"
    appr.write_text(f"I APPROVE DEMO ORDER TRADING\nCONFIG SHA256: {config_hash(cfgp)}\nACCOUNT: 100000001\nNO LIVE TRADING\n", encoding="utf-8")
    return dict(cfg=cfg, led=DemoLedger(tmp_path / "demo.db"), mt5=FakeMT5(), appr=appr, tmp=tmp_path)


def sig(strategy="P6", sid="s1", direction=1, entry=3600.30, sl=3590.30, tp=3630.30, symbol="GOLD.i#", market="GOLD", group="METALS", age=2, news="VALID"):
    return DemoSignal(signal_id=sid, strategy=strategy, version="legacy", market=market, symbol=symbol, direction=direction, bar_time="2026-12-02 12:45:00",
                      timeframe="M15", signal_time_utc=(NOW - timedelta(minutes=age)).isoformat(), entry_ref=entry, sl=sl, tp=tp, news_class=news, group=group,
                      reason="HAMMER at H4 support 3591.2 with volume 1.6x.", source="test")


def run(env, s, **k):
    return process_signal(env["mt5"], env["cfg"], env["led"], s, now_utc=NOW, approval_path=env["appr"], **k)


# ------------------------------------------------------------------ configuration and approval
def test_config_rejects_live_mode_and_unsafe_values(tmp_path):
    for bad in (TOML.replace('mode = "DEMO_ONLY"', 'mode = "LIVE"'), TOML.replace("require_tp = true", "require_tp = false"),
                TOML.replace("per_trade_risk_limit_pct = 0.5", "per_trade_risk_limit_pct = 2.0"), TOML.replace("fixed_lot = 0.01", "fixed_lot = 0.05"), TOML.replace('equity_basis = "fixed_lot"', 'equity_basis = "virtual"'), TOML.replace('required_trade_mode = "DEMO"', 'required_trade_mode = "REAL"')):
        p = tmp_path / "bad.toml"
        p.write_text(bad.format(kill="x"), encoding="utf-8")
        with pytest.raises(DemoConfigError):
            load_config(p)


def test_no_order_without_written_approval_or_after_config_edit(env):
    env["appr"].unlink()
    with pytest.raises(NotApproved):
        run(env, sig())
    assert env["mt5"].sent == []
    env["appr"].write_text(f"I APPROVE DEMO ORDER TRADING\nCONFIG SHA256: {config_hash(env['cfg'].path)}\nACCOUNT: 100000001\nNO LIVE TRADING\n", encoding="utf-8")
    env["cfg"].path.write_text(env["cfg"].path.read_text(encoding="utf-8") + "\n# edited after approval\n", encoding="utf-8")
    with pytest.raises(NotApproved):                      # editing the configuration invalidates the approval
        run(env, sig())
    assert env["mt5"].sent == []


# ------------------------------------------------------------------ hard account block
@pytest.mark.parametrize("kw", [dict(trade_mode=2), dict(login=100000002), dict(server="XMGlobal-MT5 9"), dict(connected=False), dict(algo=False)])
def test_every_non_approved_account_is_blocked_before_any_order(env, kw):
    env["mt5"] = FakeMT5(**kw)
    with pytest.raises(AccountBlocked):
        run(env, sig())
    assert env["mt5"].sent == [] and env["mt5"].checked == []


# ------------------------------------------------------------------ a normal accepted order
def test_accepted_order_has_verified_sl_tp_correct_lots_and_full_record(env):
    out = run(env, sig())
    assert out["decision"] == "ACCEPT" and out["order_ok"]
    req = env["mt5"].sent[0]
    assert req["sl"] == 3590.30 and req["tp"] == 3630.30 and req["magic"] == 27110102
    # fixed lot: always 0.01 whatever the balance; stop 10.00 x $100 per price unit per lot x 0.01 = $10.00, plus 1 spread (0.30) of exit slippage = $10.30
    assert req["volume"] == pytest.approx(0.01)
    t = env["led"].open_trades()[0]
    assert t["status"] == "OPEN" and t["sl_current"] == 3590.30 and t["tp_current"] == 3630.30 and t["protective_tp"] == 0
    assert "HAMMER" in t["entry_reason"] and "P6" in t["entry_reason"] and "SL and TP verified" in t["entry_reason"]
    assert t["risk_usd"] == pytest.approx(10.30) and t["risk_price_usd"] == pytest.approx(10.0) and t["conversion_rate"] == pytest.approx(1.0) and t["spread_open"] == pytest.approx(0.30)
    d = env["led"].rows("SELECT * FROM decisions")[0]
    assert d["decision"] == "ACCEPT" and "stop distance valid" in d["checks"]
    assert env["led"].rows("SELECT status FROM orders")[0]["status"] == "filled"


def test_no_tp_in_the_frozen_strategy_gets_a_flagged_protective_tp(env):
    s = sig(strategy="S4N", sid="s4", tp=None)
    out = run(env, s)
    assert out["order_ok"] and env["mt5"].sent[0]["tp"] == pytest.approx(3600.30 + 10 * 10.0)        # 10R protective target
    t = env["led"].open_trades()[0]
    assert t["protective_tp"] == 1 and "NOT a strategy exit" in t["entry_reason"]


def test_slippage_is_recorded(env):
    env["mt5"].fill_offset = 0.20
    run(env, sig())
    assert env["led"].open_trades()[0]["slippage_open"] == pytest.approx(0.20)


# ------------------------------------------------------------------ duplicates
def test_duplicate_signal_places_exactly_one_order(env):
    assert run(env, sig())["order_ok"]
    assert run(env, sig())["decision"] == "DUPLICATE"
    assert len([r for r in env["mt5"].sent if r["action"] == 1]) == 1 and env["led"].count("orders") == 1


# ------------------------------------------------------------------ protection verification
def test_missing_protection_is_fixed_by_a_modification(env):
    env["mt5"].drop_protection = True
    out = run(env, sig())
    assert out["order_ok"]
    p = env["mt5"].positions[0]
    assert p.sl == 3590.30 and p.tp == 3630.30
    assert env["led"].rows("SELECT * FROM modifications")[0]["ok"] == 1


def test_unverifiable_protection_closes_the_position_immediately(env):
    env["mt5"].drop_protection = True
    env["mt5"].refuse_modify = True
    out = run(env, sig())
    assert out["order_ok"] is False and env["mt5"].positions == []
    assert any(e["level"] == "CRITICAL" for e in env["led"].rows("SELECT * FROM events"))
    sync_trades(env["mt5"], env["cfg"], env["led"])
    t = env["led"].closed_trades()[0]
    assert "protection (SL/TP) could not be verified" in t["exit_reason"]


# ------------------------------------------------------------------ gates
@pytest.mark.parametrize("name,kw,needle", [
    ("stale", dict(age=30), "signal is fresh"),
    ("news", dict(news="NEWS_PARTIAL"), "news class acceptable"),
    ("wrong side stop", dict(sl=3610.0), "stop distance valid"),
    ("drift", dict(entry=3590.0), "price has not drifted"),
    ("disabled strategy", dict(strategy="P9b"), "strategy enabled"),
])
def test_gate_rejections_are_recorded_with_reasons(env, name, kw, needle):
    out = run(env, sig(**kw))
    assert out["decision"] == "REJECT" and any(needle in r for r in out["reasons"]), out
    assert env["mt5"].sent == [] and env["led"].rows("SELECT decision FROM decisions")[0]["decision"] == "REJECT"


def test_spread_too_wide_for_the_stop_is_rejected(env):
    env["mt5"].quotes["GOLD.i#"] = (3600.0, 3603.0)
    out = run(env, sig(entry=3603.0, sl=3593.0))
    assert out["decision"] == "REJECT" and any("spread acceptable" in r for r in out["reasons"])


def test_stop_too_wide_for_the_fixed_lot_is_rejected_not_forced(env):
    out = run(env, sig(entry=3600.30, sl=3540.30))                           # stop $60 -> 0.01 lot risks $60.30 all-in = 0.60% of $10,000 > the 0.5% limit
    assert out["decision"] == "REJECT" and any("per-trade risk within the approved limit" in r for r in out["reasons"]) and env["mt5"].sent == []


def test_daily_loss_limit_blocks_new_entries(env):
    run(env, sig(sid="a"))                                                 # records the day-start equity (10,000)
    env["mt5"].equity_extra = -200.0                                       # -2.0% today
    out = run(env, sig(sid="b", strategy="S4N", tp=None))
    assert out["decision"] == "REJECT" and any("daily loss limit" in r for r in out["reasons"])


def test_group_cap_and_max_positions(env):
    assert run(env, sig(sid="a"))["order_ok"]                              # 0.5% in METALS (cap 1.0%)
    assert run(env, sig(sid="b", strategy="S4N", tp=None))["order_ok"]     # 1.0%
    out = run(env, sig(sid="c", strategy="P9b"))                           # disabled anyway; use module_b on another group below
    assert out["decision"] == "REJECT"
    s3 = sig(sid="d", strategy="P6", group="METALS")
    s3.symbol = "GOLD.i#"
    out = run(env, s3)
    assert out["decision"] == "REJECT" and any("one open trade" in r or "group open risk cap" in r or "open trade of this strategy" in r for r in out["reasons"])


def test_correlation_group_cap_rejects_a_third_gold_strategy(env):
    env["cfg"].strategies["P9b"].__dict__  # frozen dataclass: enable via a fresh config instead
    cfgp = env["cfg"].path
    cfgp.write_text(cfgp.read_text(encoding="utf-8").replace("enabled = false", "enabled = true").replace("group_open_risk_cap_pct = 1.0", "group_open_risk_cap_pct = 0.25"), encoding="utf-8")
    env["appr"].write_text(f"I APPROVE DEMO ORDER TRADING\nCONFIG SHA256: {config_hash(cfgp)}\nACCOUNT: 100000001\nNO LIVE TRADING\n", encoding="utf-8")
    env["cfg"] = load_config(cfgp)
    assert run(env, sig(sid="a"))["order_ok"] and run(env, sig(sid="b", strategy="S4N", tp=None))["order_ok"]
    out = run(env, sig(sid="c", strategy="P9b"))
    assert out["decision"] == "REJECT" and any("correlation-group open risk cap" in r for r in out["reasons"])


# ------------------------------------------------------------------ exits, costs, closed-only accounting
def test_stop_loss_exit_is_recorded_with_costs_and_reason(env):
    run(env, sig())
    t0 = env["led"].open_trades()[0]
    assert sync_trades(env["mt5"], env["cfg"], env["led"])["open"] == 1 and env["led"].closed_trades() == []        # an open trade is NOT a completed win or loss
    env["mt5"].close_position(t0["ticket"], 3590.30, env["mt5"].DEAL_REASON_SL, swap=-0.40, commission=-1.0)
    out = sync_trades(env["mt5"], env["cfg"], env["led"])
    assert out["closed_now"] == 1
    c = env["led"].closed_trades()[0]
    # price loss 10.0 x 0.01 lots x 100 = -10 ; commission -1 (entry) -1 (exit) ; swap -0.40
    assert c["profit"] == pytest.approx(-10.0) and c["commission"] == pytest.approx(-2.0) and c["swap"] == pytest.approx(-0.40)
    assert c["net_pnl"] == pytest.approx(-12.40) and c["net_r"] == pytest.approx(-12.40 / 10.30)
    assert "initial stop loss hit" in c["exit_reason"] and c["close_price"] == pytest.approx(3590.30)


def test_take_profit_and_manual_close_reasons(env):
    run(env, sig(sid="a"))
    t = env["led"].open_trades()[0]
    env["mt5"].close_position(t["ticket"], 3630.30, env["mt5"].DEAL_REASON_TP)
    sync_trades(env["mt5"], env["cfg"], env["led"])
    assert "take profit hit" in env["led"].closed_trades()[0]["exit_reason"]
    run(env, sig(sid="b", strategy="S4N", tp=None))
    t2 = env["led"].open_trades()[0]
    env["mt5"].close_position(t2["ticket"], 3605.0, env["mt5"].DEAL_REASON_CLIENT)
    sync_trades(env["mt5"], env["cfg"], env["led"])
    assert "closed manually by the user" in [c for c in env["led"].closed_trades() if c["ticket"] == t2["ticket"]][0]["exit_reason"]


# ------------------------------------------------------------------ trailing stops
class Data:
    def __init__(self, peak=None):
        self._p = peak

    def peak_since(self, t):
        return self._p


def test_trailing_moves_only_tighter_and_is_logged_then_hit_as_trailing(env):
    run(env, sig(sid="b", strategy="S4N", tp=None))
    t = env["led"].open_trades()[0]                                         # entry 3600.30, SL 3590.30 (risk 10.0); trail 1.2R = 12.0
    env["mt5"].quotes["GOLD.i#"] = (3640.0, 3640.30)                        # the market has moved up with the trade
    assert manage_trailing(env["mt5"], env["cfg"], env["led"], Data(peak=3640.0), approval_path=env["appr"]) == 1      # new SL = 3628.0
    p = env["mt5"].positions[0]
    assert p.sl == pytest.approx(3628.0)
    assert manage_trailing(env["mt5"], env["cfg"], env["led"], Data(peak=3620.0), approval_path=env["appr"]) == 0      # lower peak: never loosens
    m = env["led"].rows("SELECT * FROM modifications")
    assert len(m) == 1 and "trailing stop" in m[0]["reason"] and m[0]["ok"] == 1
    env["mt5"].close_position(t["ticket"], 3628.0, env["mt5"].DEAL_REASON_SL)
    sync_trades(env["mt5"], env["cfg"], env["led"])
    assert "trailing stop hit" in env["led"].closed_trades()[0]["exit_reason"]


def test_drawdown_limit_trips_the_kill_switch(env):
    env["led"].set_state("start_balance", 10000.0)
    run(env, sig(sid="a"))
    env["mt5"].equity_extra = -1100.0                                       # -11% from the starting balance (limit 10%)
    out = enforce_kill(env["mt5"], env["cfg"], env["led"])
    assert out["killed"] and "drawdown" in out["reason"] and env["mt5"].positions == []


def test_market_outside_the_approved_list_is_rejected_and_recorded(env):
    s = sig(strategy="module_b", sid="x", symbol="", market="AUDNZD", group="FX_COMMODITY", entry=1.1, sl=1.09, tp=None)
    out = run(env, s)
    assert out["decision"] == "REJECT" and any("market approved" in r for r in out["reasons"]) and env["mt5"].sent == []
    assert env["led"].has_signal("x")                                          # even rejected signals are recorded


def test_symbol_suffix_resolution():
    from gold_unified.demo.config import StrategyCfg
    c = StrategyCfg("m", True, {}, "D1", True, 1, False, "none", 0.0, 60, allowed_markets=("EURUSD",), symbol_suffix="#")
    assert c.resolve_symbol("EURUSD") == "EURUSD#" and c.resolve_symbol("GBPNZD") is None
