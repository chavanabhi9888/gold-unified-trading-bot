from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from gold_unified.monitor import AlertState, check_and_alert, terminal_problems, telegram_notifier


def fake(trade_allowed=True, connected=True, acct_allowed=True, info=True):
    ti = SimpleNamespace(trade_allowed=trade_allowed, connected=connected) if info else None
    return SimpleNamespace(terminal_info=lambda: ti, account_info=lambda: SimpleNamespace(trade_allowed=acct_allowed))


def test_algo_off_is_detected():
    assert terminal_problems(fake(trade_allowed=False)) == ["algo_trading_off"]
    assert terminal_problems(fake()) == []


def test_alert_once_then_recovery_message():
    sent, st = [], AlertState()
    t0 = datetime(2026, 11, 24, 12, 0, tzinfo=timezone.utc)
    check_and_alert(fake(trade_allowed=False), "forward_h4b", st, sent.append, t0)
    check_and_alert(fake(trade_allowed=False), "forward_h4b", st, sent.append, t0 + timedelta(minutes=1))
    check_and_alert(fake(trade_allowed=False), "forward_h4b", st, sent.append, t0 + timedelta(minutes=2))
    assert len(sent) == 1 and "ALGO TRADING IS OFF" in sent[0]
    check_and_alert(fake(), "forward_h4b", st, sent.append, t0 + timedelta(minutes=53))
    assert len(sent) == 2 and "RECOVERED" in sent[1] and "53.0 min" in sent[1]


def test_bots_alert_independently():
    sent, st = [], AlertState()
    check_and_alert(fake(trade_allowed=False), "a", st, sent.append)
    check_and_alert(fake(trade_allowed=False), "b", st, sent.append)
    assert len(sent) == 2


def test_disconnected_and_unavailable():
    assert "terminal_disconnected" in terminal_problems(fake(connected=False))
    assert terminal_problems(fake(info=False)) == ["terminal_info_unavailable"]


def test_notifier_without_credentials_only_prints(capsys):
    telegram_notifier({})("hello")
    assert "hello" in capsys.readouterr().out
