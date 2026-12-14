"""Follow-ups of the 2026-11-26 audit: tag-safe caption cut, per-chat delivery, BTC-only kill switch, pipeline exit code, atomic S4 store writes and demo heartbeat."""
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace as NS

import pandas as pd
import pytest

from gold_unified.demo.ledger import DemoLedger
from gold_unified.demo.telegram_trade import cut_html, send_once_per_chat
from gold_unified.store import Ledger

ROOT = Path(r"C:\GOLD_UNIFIED")


# ---- Telegram caption cut
def balanced(t):
    from html.parser import HTMLParser

    class V(HTMLParser):
        def __init__(self):
            super().__init__()
            self.st, self.bad = [], 0

        def handle_starttag(self, tag, a):
            self.st.append(tag)

        def handle_endtag(self, tag):
            if self.st and self.st[-1] == tag:
                self.st.pop()
            else:
                self.bad += 1
    v = V()
    v.feed(t)
    v.close()
    return not v.st and not v.bad


def test_cut_html_never_breaks_a_tag_or_an_entity_and_respects_the_limit():
    assert cut_html("short <b>x</b>", 1000) == "short <b>x</b>"
    for cut_at in range(930, 1000):                                      # the cut lands in every kind of place: inside <b>, inside <code>, inside an entity, between tags
        text = "x" * (cut_at - 40) + "<b>BOLD <i>both</i> &amp; <code>12345.6</code></b> " + "y" * 200 + " &lt;end&gt;"
        out = cut_html(text, 1000)
        assert len(out) <= 1000 and balanced(out) and not re.search(r"&[a-z]*$", out.replace("...", "").rstrip("</>bicode")), cut_at
    nested = "<b>" + "word " * 400 + "</b>"
    out = cut_html(nested, 1000)
    assert len(out) <= 1000 and balanced(out) and out.endswith("...</b>")


# ---- per-chat delivery
class Chats:
    def __init__(self, ids, fail=()):
        self.chats, self.fail, self.sent = list(ids), set(fail), []
        self.configured = True

    def send(self, text, png=None, details=None, chats=None, **k):
        n = 0
        for c in chats:
            if c in self.fail:
                continue
            self.sent.append(c)
            n += 1
        return n


def test_one_failing_chat_does_not_repeat_the_message_to_the_other_or_hide_it(tmp_path):
    led = DemoLedger(tmp_path / "d.db")
    n = Chats(["111", "222"], fail={"222"})
    assert send_once_per_chat(n, led, "exit_notified:7", "card") is False and n.sent == ["111"]
    assert send_once_per_chat(n, led, "exit_notified:7", "card") is False and n.sent == ["111"]          # the retry goes only to the chat that missed it
    n.fail.clear()
    assert send_once_per_chat(n, led, "exit_notified:7", "card") is True and n.sent == ["111", "222"]
    assert send_once_per_chat(n, led, "exit_notified:7", "card") is True and n.sent == ["111", "222"]     # delivered to everyone: nothing more is sent
    keys = [r["key"] for r in led.rows("SELECT key FROM state WHERE key LIKE 'exit_notified:7:%'")]
    assert len(keys) == 2 and not any("111" in k or "222" in k for k in keys)                            # chat ids are never stored, only a hash


# ---- BTC kill switch
class FakeBroker:
    def __init__(self, balance=10000.0, equity=10000.0, positions=()):
        self.balance, self.equity, self.positions = balance, equity, list(positions)
        self.closed = []

    def account_info(self):
        return NS(balance=self.balance, equity=self.equity, login=100000001)

    def positions_get(self, symbol=None, ticket=None):
        return tuple(p for p in self.positions if (ticket is None or p.ticket == ticket))


def btc_cfg(tmp_path):
    import btc_demo
    from gold_unified.demo.config import load_config
    p = tmp_path / "btc.toml"
    p.write_text(btc_demo.CONFIG.read_text(encoding="utf-8").replace("C:/GOLD_UNIFIED/config/KILL_BTC_DEMO", (tmp_path / "KILL").as_posix()), encoding="utf-8")
    return load_config(p)


def test_a_gold_loss_does_not_trip_the_btc_kill_switch_but_a_btc_loss_does(tmp_path, monkeypatch):
    from btc_demo import killswitch
    cfg = btc_cfg(tmp_path)
    led = DemoLedger(tmp_path / "b.db")
    mt5 = FakeBroker(balance=10000.0, equity=10000.0)
    flat = []
    monkeypatch.setattr("gold_unified.demo.executor.flatten_all", lambda m, c, l, reason, exit_type="kill_switch": flat.append(reason) or 0)
    assert killswitch.enforce_kill(mt5, cfg, led)["killed"] is False                        # first tick stores the starting balance
    mt5.equity = 8000.0                                                                      # the account is 20% down because of the GOLD demo: BTC has no loss
    assert killswitch.enforce_kill(mt5, cfg, led)["killed"] is False and flat == []
    mt5.positions = [NS(ticket=1, magic=27110201, profit=-1100.0, swap=-5.0)]                # BTC itself is 11% down
    out = killswitch.enforce_kill(mt5, cfg, led)
    assert out["killed"] is True and "BTC demo loss" in out["reason"] and flat and led.get_state("kill")
    led2 = DemoLedger(tmp_path / "b2.db")
    led2.set_state("start_balance", 10000.0)
    led2.add_trade(ticket=5, signal_id="s", strategy="S4_BTC", version="v", market="BTCUSD", symbol="BTCUSD#", group_name="C", direction=1, lots=0.01, timeframe="H4", open_time="a", open_price=1.0, sl_initial=0.5,
                   tp_initial=2.0, sl_current=0.5, tp_current=2.0, protective_tp=1, risk_usd=10.0, entry_reason="x", spread_open=0.0, slippage_open=0.0, status="OPEN", balance_before=1e4, equity_before=1e4,
                   real_risk_pct=0.1, reference_risk_pct=0.1, hold_hours_limit=None, risk_price_usd=10.0, reward_usd=10.0, risk_costs_usd=0.0, usd_per_price_unit=1.0, conversion_rate=1.0, swap_night_usd=0.0)
    led2.update_trade(5, status="CLOSED", net_pnl=-1200.0)                                   # realised losses count too
    assert killswitch.btc_loss_pct(FakeBroker(), cfg, led2) == pytest.approx(-12.0)
    (tmp_path / "KILL").write_text("x")
    assert killswitch.enforce_kill(FakeBroker(), cfg, DemoLedger(tmp_path / "b3.db"))["killed"] is True        # the manual kill file still works


# ---- pipeline exit code
def test_error_streak_counts_consecutive_failed_runs_only(tmp_path):
    led = Ledger(tmp_path / "l.db")
    assert led.error_streak("gold_store") == 0
    led.log_event("gold_store", "ERROR", "x")
    assert led.error_streak("gold_store") == 1
    led.log_event("gold_store", "WARN", "skipped")                                              # a skip is not a run
    led.log_event("gold_store", "ERROR", "y")
    assert led.error_streak("gold_store") == 2
    led.log_event("gold_store", "OK", "fine")
    assert led.error_streak("gold_store") == 0
    led.log_event("gold_store", "ERROR", "z")
    assert led.error_streak("gold_store") == 1 and led.error_streak("other") == 0
    src = (ROOT / "scripts" / "run_pipeline.py").read_text(encoding="utf-8")
    assert "if led.error_streak(n) >= 2:" in src


# ---- atomic S4 store and demo heartbeat
def test_the_s4_adapter_swaps_its_store_files_atomically(tmp_path, monkeypatch):
    sys.path.insert(0, str(ROOT / "adapters"))
    import importlib
    s4 = importlib.import_module("s4_adapter")
    p = tmp_path / "GOLD_H4.parquet"
    s4._atomic_parquet(pd.DataFrame({"v": [1, 2, 3]}), p)
    assert len(s4._read_parquet(p)) == 3 and [x.name for x in tmp_path.iterdir()] == ["GOLD_H4.parquet"]

    class Boom:
        def to_parquet(self, path):
            Path(path).write_bytes(b"partial")
            raise RuntimeError("killed")
    with pytest.raises(RuntimeError):
        s4._atomic_parquet(Boom(), p)
    assert len(s4._read_parquet(p)) == 3 and [x.name for x in tmp_path.iterdir()] == ["GOLD_H4.parquet"]    # the old store is intact
    src = (ROOT / "adapters" / "s4_adapter.py").read_text(encoding="utf-8")
    assert "out.to_parquet(STORE / f)" not in src and "h4.to_parquet(STORE" not in src


def test_the_demo_heartbeat_is_written_atomically(tmp_path, monkeypatch):
    import gold_unified.demo.pipeline as pl
    monkeypatch.setattr(pl, "ROOT", tmp_path)
    pl._heartbeat("sleeping", {"x": 1})
    f = tmp_path / "reports" / "status" / "demo_heartbeat.json"
    assert f.exists() and '"state": "sleeping"' in f.read_text() and [x.name for x in f.parent.iterdir()] == ["demo_heartbeat.json"]
