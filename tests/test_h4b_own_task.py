"""h4b has its own scheduled task (owner, 3 Dec 2026): the h4b run does only M5, the main run does everything else, and they keep separate progress and heartbeats. Fake broker, temporary files."""
import json
import sys
from datetime import datetime, timezone

import pytest

from gold_unified.demo import executor as ex, pipeline
from gold_unified.demo.config import config_hash
from gold_unified.demo.ledger import DemoLedger
from tests.fake_broker import FakeMT5
from tests.test_native_demo import TOML_N

NOW = datetime(2026, 12, 2, 10, 1, 30, tzinfo=timezone.utc)                      # an H4, M15 and M5 candle have just closed


@pytest.fixture
def env(tmp_path, monkeypatch):
    cfgp = tmp_path / "demo.toml"
    cfgp.write_text(TOML_N.format(kill=(tmp_path / "KILL").as_posix()), encoding="utf-8")
    appr = tmp_path / "A.txt"
    appr.write_text(f"I APPROVE DEMO ORDER TRADING\nCONFIG SHA256: {config_hash(cfgp)}\nACCOUNT: 100000001\nNO LIVE TRADING\n", encoding="utf-8")
    broker = FakeMT5()
    broker.initialize, broker.shutdown = (lambda **k: True), (lambda: None)
    monkeypatch.setitem(sys.modules, "MetaTrader5", broker)
    (tmp_path / "work").mkdir()
    monkeypatch.setattr(pipeline, "ROOT", tmp_path)
    import gold_unified.newscal as nc
    monkeypatch.setattr(nc, "NewsCalendar", lambda *a, **k: None)
    calls = []
    monkeypatch.setattr(pipeline, "_collect", lambda tf, *a, **k: (calls.append(tf), [])[1])
    monkeypatch.setattr(ex, "guard", lambda *a, **k: None)
    monkeypatch.setattr(ex, "sync_trades", lambda *a, **k: {"open": 0, "closed_now": 0})
    run = lambda lane: pipeline.run_tick(now_utc=NOW, config_path=cfgp, approval_path=appr, ledger_path=tmp_path / "l.db", follower_ledgers={}, lane=lane)
    return dict(run=run, calls=calls, tmp=tmp_path)


def test_each_run_handles_only_its_own_timeframes_and_keeps_its_own_progress(env):
    env["run"]("main")
    assert "M5" not in env["calls"] and {"H4", "M15"} & set(env["calls"])
    env["calls"].clear()
    env["run"]("h4b")
    assert env["calls"] == ["M5"]
    led = DemoLedger(env["tmp"] / "l.db")
    assert list(json.loads(led.get_state("last_processed_m5"))) == ["M5"] and "M5" not in json.loads(led.get_state("last_processed"))
    status = env["tmp"] / "reports" / "status"
    assert (status / "demo_heartbeat.json").exists() and (status / "h4b_demo_heartbeat.json").exists()
    env["calls"].clear()
    assert env["run"]("h4b")["state"] == "sleeping" and env["run"]("main")["state"] == "sleeping" and env["calls"] == []      # each candle once
