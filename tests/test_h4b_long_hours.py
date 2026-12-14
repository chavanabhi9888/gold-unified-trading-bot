"""h4b longer hours (owner, 3 Dec 2026) and the order of the gold demo tick: h4b first. Temporary files and a fake broker only."""
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(r"C:\GOLD_UNIFIED")
RAW = Path(r"C:\Users\user\OneDrive\Desktop\gold_edge_scanner\data\raw")
sys.path.insert(0, str(ROOT / "adapters"))
import h4b_adapter as A  # noqa: E402
import h4b_long_live_adapter as LONG  # noqa: E402

from gold_unified.demo import executor as ex, pipeline  # noqa: E402
from gold_unified.demo.config import config_hash, load_config  # noqa: E402
from gold_unified.demo.schedule import due_timeframes, in_m5_window  # noqa: E402
from tests.fake_broker import FakeMT5  # noqa: E402
from tests.test_native_demo import TOML_N  # noqa: E402


def at(h, m, s=10, month=12):
    return datetime(2026, month, 2 if month == 12 else 1, h, m, s, tzinfo=timezone.utc)


def test_the_long_windows_in_winter_and_summer():
    assert not in_m5_window(at(12, 0)) and in_m5_window(at(12, 0), True)                        # London: now until the New York range
    assert not in_m5_window(at(14, 0), True)                                                    # while the New York range forms nothing is checked
    assert not in_m5_window(at(20, 0)) and in_m5_window(at(20, 0), True) and in_m5_window(at(21, 5, 0), True) and not in_m5_window(at(21, 10), True)
    assert in_m5_window(at(20, 5, 0, month=7), True) and not in_m5_window(at(20, 10, 0, month=7), True)      # New York ends an hour earlier in summer
    assert due_timeframes({"M5"}, at(12, 0), {}, True) == ["M5"] and due_timeframes({"M5"}, at(12, 0), {}) == []


def test_m5_is_read_five_seconds_after_the_close():
    assert due_timeframes({"M5"}, at(9, 0, 5), {}) == ["M5"]


def test_the_longer_hours_keep_every_standard_signal_and_add_only_later_ones():
    S, MD, SB = A.load()
    S.data.entry_tf, S.data.htf_tf = "M5", "H1"
    m5 = pd.read_csv(RAW / "M5.csv.gz", parse_dates=["time"]).sort_values("time").iloc[-40000:].reset_index(drop=True)
    h1 = pd.read_csv(RAW / "H1.csv.gz", parse_dates=["time"]).sort_values("time").reset_index(drop=True)
    d = MD(m5, h1, S)
    old = A.candidates(SB(S).generate(d), d, d.n)
    new = LONG.mark_extra(A.candidates(LONG.longer(SB)(S).generate(d), d, d.n))
    key = lambda c: (c["bar_time"], c["side"], c["session"], round(c["sl"], 6))
    added = [c for c in new if key(c) not in {key(c) for c in old}]
    assert old and added and {key(c) for c in old} <= {key(c) for c in new}
    assert all(c["extra_hours"] for c in added) and not any(c["extra_hours"] for c in new if key(c) in {key(o) for o in old})
    assert sys.modules[SB.__module__].BREAKOUT_HOURS == 3 and len(sys.modules[SB.__module__].RANGES_UTC) == 2          # the frozen settings are put back


def test_the_settings_use_long_hours_and_reject_a_typo(tmp_path):
    assert load_config(ROOT / "config" / "demo_execution.toml").strategies["forward_h4b_native"].session_hours == "long"
    bad = tmp_path / "c.toml"
    bad.write_text((ROOT / "config" / "demo_execution.toml").read_text(encoding="utf-8").replace('session_hours = "long"', 'session_hours = "longer"'), encoding="utf-8")
    with pytest.raises(Exception):
        load_config(bad)


def test_h4b_is_collected_and_ordered_before_the_slower_strategies(tmp_path, monkeypatch):
    cfgp = tmp_path / "demo.toml"
    cfgp.write_text(TOML_N.format(kill=(tmp_path / "KILL").as_posix()), encoding="utf-8")
    appr = tmp_path / "A.txt"
    appr.write_text(f"I APPROVE DEMO ORDER TRADING\nCONFIG SHA256: {config_hash(cfgp)}\nACCOUNT: 100000001\nNO LIVE TRADING\n", encoding="utf-8")
    calls = []
    broker = FakeMT5()
    broker.initialize, broker.shutdown = (lambda **k: True), (lambda: None)
    monkeypatch.setitem(sys.modules, "MetaTrader5", broker)
    (tmp_path / "work").mkdir()
    monkeypatch.setattr(pipeline, "ROOT", tmp_path)
    import gold_unified.newscal as nc
    monkeypatch.setattr(nc, "NewsCalendar", lambda *a, **k: None)

    class Sig:
        def __init__(self, s):
            self.strategy, self.symbol, self.signal_time_utc = "forward_h4b_native", "GOLD.i#", s

    monkeypatch.setattr(pipeline, "_collect", lambda tf, *a, **k: (calls.append("collect " + tf), [Sig(tf)] if tf == "M5" else [])[1])
    monkeypatch.setattr(ex, "process_signal", lambda *a, **k: (calls.append("order"), {"order_ok": True, "decision": "ACCEPT"})[1])
    monkeypatch.setattr(ex, "sync_trades", lambda *a, **k: {"open": 0, "closed_now": 0})
    monkeypatch.setattr(ex, "guard", lambda *a, **k: None)                                     # approval and account checks have their own tests
    out = pipeline.run_tick(now_utc=datetime(2026, 12, 2, 10, 1, 30, tzinfo=timezone.utc), config_path=cfgp, approval_path=appr, ledger_path=tmp_path / "l.db", follower_ledgers={})
    assert calls[:2] == ["collect M5", "order"] and len(calls) > 2 and all(c.startswith("collect") for c in calls[2:]), calls
    assert out["orders"] == ["forward_h4b_native GOLD.i#"]
