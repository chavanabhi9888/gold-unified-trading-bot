"""Required tests: duplicate order, restart recovery, tier gate, demo guard in front of order_send."""
import sqlite3
from types import SimpleNamespace

import pytest

import gold_unified.registry as reg
from gold_unified.execution.gateway import OrderRefused, place_market_order, recover
from gold_unified.guard import GuardRefusal
from gold_unified.store import Ledger, signal_id

ENV = {"GOLD_BOT_MODULE_B_ACCOUNT": "100000001"}


class FakeMT5:
    ACCOUNT_TRADE_MODE_DEMO = 0
    TRADE_ACTION_DEAL, ORDER_TYPE_BUY, ORDER_TYPE_SELL, ORDER_TIME_GTC, ORDER_FILLING_IOC, TRADE_RETCODE_DONE = 1, 0, 1, 0, 1, 10009

    def __init__(self, login=100000001, trade_mode=0, fail=False):
        self.login, self.trade_mode, self.fail, self.sent, self.positions = login, trade_mode, fail, [], []

    def account_info(self):
        return SimpleNamespace(login=self.login, trade_mode=self.trade_mode)

    def symbol_info_tick(self, s):
        return SimpleNamespace(ask=100.2, bid=100.0)

    def order_send(self, req):
        self.sent.append(req)
        if self.fail:
            raise RuntimeError("connection lost mid-send")
        self.positions.append(SimpleNamespace(magic=req["magic"], comment=req["comment"], ticket=555))
        return SimpleNamespace(retcode=10009, order=555)

    def positions_get(self):
        return list(self.positions)


def sig(direction=1):
    sid = signal_id("module_b", "MB-v1.0", "EURUSD", "2026-11-20", direction)
    return dict(signal_id=sid, symbol="EURUSD#", direction=direction, lots=0.1, stop=99.0, comment=sid[:24]), sid


@pytest.fixture
def ledger(tmp_path):
    return Ledger(tmp_path / "ledger.db")


@pytest.fixture
def tier_b(monkeypatch):
    monkeypatch.setitem(reg.REGISTRY, "module_b", reg.StrategyEntry("module_b", "MB-v1.0", "B", 26110101))


def add(ledger, s, sid):
    assert ledger.add_signal(signal_id=sid, created_utc="t", strategy="module_b", version="MB-v1.0", tier="B", market="EURUSD", bar_time="2026-11-20",
                             direction=s["direction"], entry=100.0, stop=99.0, lots=0.1, risk_usd=50.0, status="new")


def test_tier_c_strategy_never_reaches_order_send(ledger):
    s, sid = sig()
    add(ledger, s, sid)
    mt5 = FakeMT5()
    with pytest.raises(OrderRefused):
        place_market_order(mt5, ledger, "module_b", "module_b", s, ENV)     # module_b is tier C in the registry
    assert mt5.sent == [] and ledger.get_signal(sid)["status"] == "shadow"


def test_duplicate_signal_sends_exactly_one_order(ledger, tier_b):
    s, sid = sig()
    add(ledger, s, sid)
    mt5 = FakeMT5()
    assert place_market_order(mt5, ledger, "module_b", "module_b", s, ENV)["ok"]
    with pytest.raises(OrderRefused):
        place_market_order(mt5, ledger, "module_b", "module_b", s, ENV)
    assert len(mt5.sent) == 1
    assert ledger.add_signal(signal_id=sid, created_utc="t", strategy="x", version="x", tier="B", market="m", bar_time="b", direction=1, status="new") is False


def test_wrong_account_blocks_order_before_send(ledger, tier_b):
    s, sid = sig()
    add(ledger, s, sid)
    mt5 = FakeMT5(login=100000002)
    with pytest.raises(GuardRefusal):
        place_market_order(mt5, ledger, "module_b", "module_b", s, ENV)
    assert mt5.sent == []


def test_real_account_blocks_order(ledger, tier_b):
    s, sid = sig()
    add(ledger, s, sid)
    with pytest.raises(GuardRefusal):
        place_market_order(FakeMT5(trade_mode=2), ledger, "module_b", "module_b", s, ENV)


def test_restart_recovery_confirms_without_resending(tmp_path, tier_b):
    path = tmp_path / "l.db"
    ledger = Ledger(path)
    s, sid = sig()
    add(ledger, s, sid)
    mt5 = FakeMT5(fail=True)
    with pytest.raises(RuntimeError):                      # crash mid-send: order claimed, position exists broker-side
        place_market_order(mt5, ledger, "module_b", "module_b", s, ENV)
    mt5.positions.append(SimpleNamespace(magic=26110101, comment=sid[:24], ticket=777))
    ledger.close()
    ledger2 = Ledger(path)                                 # "restart"
    out = recover(mt5, ledger2)
    assert out == {"confirmed": 1, "unconfirmed": 0}
    assert ledger2.get_signal(sid)["status"] == "filled" and len(mt5.sent) == 1
    with pytest.raises(OrderRefused):                      # and the same signal can never be sent again
        place_market_order(FakeMT5(), ledger2, "module_b", "module_b", s, ENV)


def test_restart_recovery_flags_unconfirmed_never_resends(tmp_path, tier_b):
    ledger = Ledger(tmp_path / "l2.db")
    s, sid = sig(-1)
    add(ledger, s, sid)
    mt5 = FakeMT5(fail=True)
    with pytest.raises(RuntimeError):
        place_market_order(mt5, ledger, "module_b", "module_b", s, ENV)
    out = recover(FakeMT5(), ledger)
    assert out["unconfirmed"] == 1 and ledger.get_signal(sid)["status"] == "unconfirmed"


def test_signal_id_is_deterministic_and_distinct():
    a = signal_id("module_b", "MB-v1.0", "EURUSD", "2026-11-20", 1)
    assert a == signal_id("module_b", "MB-v1.0", "EURUSD", "2026-11-20", 1)
    assert a != signal_id("module_b", "MB-v1.0", "EURUSD", "2026-11-20", -1) and a != signal_id("module_b", "MB-v1.0", "EURUSD", "2026-11-23", 1)
