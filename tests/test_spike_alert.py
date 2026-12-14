"""Telegram spike alert (dashboard_web/spike_alert.py): only above 3x, only with an open trade, once per chat, never late, and it can only send a message. No network."""
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(r"C:\GOLD_UNIFIED")
sys.path.insert(0, str(ROOT / "dashboard_web"))
import spike_alert as A  # noqa: E402

NOW = datetime(2026, 12, 2, 8, 1, tzinfo=timezone.utc)


def spike(minutes=1, ratio=3.6, market="GOLD", direction="UP", forming=False):
    return dict(market=market, at=(NOW - timedelta(minutes=minutes)).isoformat(), ratio=ratio, move=12.5, range=15.0, direction=direction, forming=forming)


def trade(market="GOLD", side="SELL", opened=60):
    return dict(status="open", market=market, side=side, strategy="h4pb", entry=3575.2, sl=3614.33, sl_now=3614.33, open=(NOW - timedelta(minutes=opened)).astimezone(A.IST).isoformat())


class Bot:
    configured, chats = True, ["111", "222"]

    def __init__(self, fail=()):
        self.fail, self.out = set(fail), []

    def send(self, text, chats=None):
        if chats[0] in self.fail:
            return 0
        self.out.append((chats[0], text))
        return 1


def put(folder, *spikes):
    (folder / "news_panel.json").write_text(json.dumps(dict(spikes=list(spikes))))


def test_only_recent_spikes_above_three_x_with_an_open_trade_of_that_market():
    t = [trade()]
    assert len(A.due([spike()], t, NOW)) == 1 and len(A.due([spike(minutes=-3, forming=True)], t, NOW)) == 1
    for s in (spike(ratio=3.0), spike(ratio=2.9), spike(minutes=11), spike(market="BTCUSD")):
        assert A.due([s], t, NOW) == [], s
    assert A.due([spike()], [], NOW) == [] and A.due([spike(minutes=8)], [trade(opened=2)], NOW) == []          # the trade was opened after the spike


def test_sent_once_per_chat_and_a_failed_chat_is_retried(tmp_path):
    put(tmp_path, spike())
    first = Bot(fail={"222"})
    assert A.run(NOW, tmp_path, first, [trade()])["sent"] == 1
    second = Bot()
    assert A.run(NOW + timedelta(minutes=1), tmp_path, second, [trade()])["sent"] == 1 and [c for c, _ in second.out] == ["222"]
    assert A.run(NOW + timedelta(minutes=2), tmp_path, Bot(), [trade()])["sent"] == 0
    saved = (tmp_path / "spike_sent.json").read_text()
    assert "111" not in json.dumps(list(json.loads(saved).values()))


def test_no_open_trade_means_no_message_and_no_credentials_are_read(tmp_path, monkeypatch):
    put(tmp_path, spike())
    monkeypatch.setattr(A, "_notifier", lambda: (_ for _ in ()).throw(AssertionError(".env must not be read")))
    assert A.run(NOW, tmp_path, None, [])["sent"] == 0


def test_the_message_says_against_or_in_favour_and_that_nothing_was_changed():
    text = A.message(spike(forming=True), [trade(), trade(side="BUY")], dict(bid=3590.0, ask=3590.6))
    assert "3.60x" in text and "AGAINST · h4pb SELL" in text and "in favour · h4pb BUY" in text and "still forming" in text
    assert "23.73 from stop" in text and "did not move a stop or close a trade" in text


def test_alert_only_it_cannot_touch_a_trade():
    code = (ROOT / "dashboard_web" / "spike_alert.py").read_text(encoding="utf-8")
    for banned in ("order_send", "order_check", "MetaTrader5", "TRADE_ACTION", "executor", "INSERT INTO", "UPDATE "):
        assert banned not in code, banned
