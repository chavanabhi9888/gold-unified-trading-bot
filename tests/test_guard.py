import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from gold_unified.guard import (EXIT_NO_ACCOUNT, EXIT_NOT_DEMO, EXIT_WRONG_ACCOUNT, GuardRefusal, expected_account,
                                require_demo_account)

ENV = {"GOLD_BOT_MODULE_B_ACCOUNT": "100000001", "GOLD_BOT_OTHER_ACCOUNT": "100000002"}


def fake_mt5(login, trade_mode=0):
    acct = None if login is None else SimpleNamespace(login=login, trade_mode=trade_mode)
    return SimpleNamespace(ACCOUNT_TRADE_MODE_DEMO=0, account_info=lambda: acct)


def test_correct_demo_account_passes():
    assert require_demo_account(fake_mt5(100000001), "module_b", ENV)


def test_other_bots_account_is_refused():
    with pytest.raises(GuardRefusal) as e:
        require_demo_account(fake_mt5(100000002), "module_b", ENV)
    assert e.value.code == EXIT_WRONG_ACCOUNT


def test_real_account_is_refused_even_if_number_matches():
    with pytest.raises(GuardRefusal) as e:
        require_demo_account(fake_mt5(100000001, trade_mode=2), "module_b", ENV)
    assert e.value.code == EXIT_NOT_DEMO


def test_unconfigured_bot_is_refused():
    with pytest.raises(GuardRefusal) as e:
        require_demo_account(fake_mt5(100000001), "new_bot", ENV)
    assert e.value.code == EXIT_WRONG_ACCOUNT


def test_no_account_info_is_refused_and_notifies():
    sent = []
    with pytest.raises(GuardRefusal) as e:
        require_demo_account(fake_mt5(None), "module_b", ENV, notify=sent.append)
    assert e.value.code == EXIT_NO_ACCOUNT and sent


def test_messages_never_contain_full_account_numbers():
    sent = []
    with pytest.raises(GuardRefusal):
        require_demo_account(fake_mt5(100000002), "module_b", ENV, notify=sent.append)
    assert "100000002" not in sent[0] and "100000001" not in sent[0] and "***622" in sent[0]


def test_expected_account_parsing():
    assert expected_account("module_b", ENV) == 100000001
    assert expected_account("nobody", ENV) is None


def test_static_no_order_sending_outside_execution_package():
    """Exactly two files may send orders, each behind its own guard: the tier-gated shadow gateway and the approved-demo executor."""
    root = Path(__file__).resolve().parents[1] / "gold_unified"
    allowed = {"execution/gateway.py": "require_demo_account(", "demo/executor.py": "verify_account("}
    for p in root.rglob("*.py"):
        text = p.read_text(encoding="utf-8")
        if "order_send" in text:
            rel = p.relative_to(root).as_posix()
            assert rel in allowed, f"{rel} sends orders but is not an approved order-sending file"
            assert allowed[rel] in text and ("check_approval(" in text if rel.startswith("demo/") else True), f"{rel} sends orders without its guard"


def test_no_script_adapter_or_legacy_copy_can_send_orders():
    """Demo order trading is disabled: nothing outside the tier-gated gateway may contain an order call."""
    root = Path(__file__).resolve().parents[1]
    for sub in ("scripts", "adapters", "legacy"):
        for p in (root / sub).rglob("*.py"):
            text = p.read_text(encoding="utf-8", errors="ignore")
            assert "order_send" not in text and "TRADE_ACTION_DEAL" not in text, f"{p} contains an order call"
