"""H4 retry when the new daily bar is late, retry bookkeeping, and the shared P6 result (no silent skip on lock contention)."""
import json
import threading
import time
from datetime import datetime, timedelta, timezone

import pandas as pd
import pytest

from gold_unified.demo import pipeline as pl
from gold_unified.demo.ledger import DemoLedger
from gold_unified.lock import FileLock, LockBusy
from gold_unified.p6_shared import p6_result


def utc(y, m, d, h, mi=0):
    return datetime(y, m, d, h, mi, tzinfo=timezone.utc)


# ------------------------------------------------------------------ run_tick: failed collection is not marked processed
def _tick_env(tmp_path, monkeypatch):
    monkeypatch.setattr(pl, "ROOT", tmp_path)
    monkeypatch.setattr(pl, "_heartbeat", lambda *a, **k: None)
    led = DemoLedger(tmp_path / "l.db")
    return led


def test_retry_state_and_giveup(tmp_path, monkeypatch):
    led = _tick_env(tmp_path, monkeypatch)
    now = utc(2026, 11, 24, 22, 5)
    assert pl._retry_wait(led, "H4", now) is False
    led.set_state("retry_after:H4", (now + timedelta(seconds=300)).isoformat())
    assert pl._retry_wait(led, "H4", now) is True
    assert pl._retry_wait(led, "H4", now + timedelta(seconds=301)) is False
    led.set_state("retry_after:H4", "")
    assert pl._retry_wait(led, "H4", now) is False


# ------------------------------------------------------------------ shared P6 result
def _store(tmp_path, n=5):
    p = tmp_path / "M15.parquet"
    pd.DataFrame({"time": pd.date_range("2026-01-01", periods=n, freq="15min"), "close": range(n)}).to_parquet(p)
    return p


def test_p6_second_caller_reuses_result_instead_of_skipping(tmp_path):
    store, lock, cache = _store(tmp_path), tmp_path / "p6.lock", tmp_path / "c.json"
    calls = []

    def slow():
        calls.append(1)
        time.sleep(1.5)
        return {"n_bars": 5, "candidates": []}

    out = {}

    def first():
        out["a"] = p6_result(slow, wait_s=30, lock_path=lock, cache_path=cache, store=store, poll_s=0.1)

    t = threading.Thread(target=first)
    t.start()
    time.sleep(0.4)                                                                          # first holds the lock now
    out["b"] = p6_result(slow, wait_s=30, lock_path=lock, cache_path=cache, store=store, poll_s=0.1)
    t.join()
    assert len(calls) == 1                                                                   # computed once
    assert out["a"][1] == "computed" and out["b"][1] == "shared"
    assert out["a"][0] == out["b"][0]


def test_p6_recomputes_when_store_content_changed(tmp_path):
    store, lock, cache = _store(tmp_path, 5), tmp_path / "p6.lock", tmp_path / "c.json"
    n = []
    f = lambda: (n.append(1), {"n_bars": len(n), "candidates": []})[1]  # noqa: E731
    assert p6_result(f, 5, lock, cache, store)[1] == "computed"
    assert p6_result(f, 5, lock, cache, store)[1] == "shared"
    _store(tmp_path, 6)                                                                      # a new bar arrived
    assert p6_result(f, 5, lock, cache, store)[1] == "computed"
    assert len(n) == 2


def test_p6_never_returns_empty_when_lock_stays_busy(tmp_path):
    store, lock, cache = _store(tmp_path), tmp_path / "p6.lock", tmp_path / "c.json"
    with FileLock(lock, wait_s=0):
        with pytest.raises(LockBusy):                                                        # loud failure, not a silent empty result
            p6_result(lambda: {"candidates": []}, wait_s=0.5, lock_path=lock, cache_path=cache, store=store, poll_s=0.1)
    assert not cache.exists()


def test_p6_compute_error_is_not_cached_and_lock_released(tmp_path):
    store, lock, cache = _store(tmp_path), tmp_path / "p6.lock", tmp_path / "c.json"

    def boom():
        raise RuntimeError("adapter failed")

    with pytest.raises(RuntimeError):
        p6_result(boom, 5, lock, cache, store)
    assert not cache.exists() and not lock.exists()
    assert p6_result(lambda: {"candidates": []}, 5, lock, cache, store)[1] == "computed"


def test_cache_file_is_valid_json(tmp_path):
    store, lock, cache = _store(tmp_path), tmp_path / "p6.lock", tmp_path / "c.json"
    p6_result(lambda: {"n_bars": 1, "candidates": []}, 5, lock, cache, store)
    assert json.loads(cache.read_text())["result"]["n_bars"] == 1


# ------------------------------------------------------------------ run_tick end to end (stub broker): a late H4 bar is retried, then processed exactly once
def test_run_tick_retries_late_bar_then_marks_it_processed(tmp_path, monkeypatch):
    import sys
    import types

    from gold_unified.demo import executor as ex
    from tests.test_demo_support import make_cfg

    p, a = make_cfg(tmp_path)
    stub = types.SimpleNamespace(initialize=lambda path=None: True, shutdown=lambda: None, account_info=lambda: types.SimpleNamespace(login=100000001),
                                 last_error=lambda: (0, ""))
    monkeypatch.setitem(sys.modules, "MetaTrader5", stub)
    monkeypatch.setattr(pl, "_heartbeat", lambda *a, **k: None)
    monkeypatch.setattr(ex, "guard", lambda *a, **k: None)
    monkeypatch.setattr(ex, "enforce_kill", lambda *a, **k: {"killed": False})
    for f in ("sync_trades", "manage_trailing", "enforce_time_stops", "manage_native_exits"):
        monkeypatch.setattr(ex, f, lambda *a, **k: 0)
    from gold_unified.demo import signals as sg
    monkeypatch.setattr(sg, "LiveData", lambda *a, **k: object())
    calls = {"n": 0}

    def fake_collect(tf, cfg, cal, led, now_utc=None):
        calls["n"] += 1
        if calls["n"] == 1:
            raise pl.DataNotReady("H4 bar not in the data yet")
        return []

    monkeypatch.setattr(pl, "_collect", fake_collect)
    now = utc(2026, 11, 24, 22, 5)
    kw = dict(config_path=p, approval_path=a, ledger_path=tmp_path / "l.db", follower_ledgers={})
    pl.run_tick(now_utc=now, force_tfs=["H4"], **kw)
    led = DemoLedger(tmp_path / "l.db")
    assert "H4" not in json.loads(led.get_state("last_processed") or "{}")                  # NOT marked processed
    assert led.get_state("retry_after:H4")                                                  # retry scheduled
    pl.run_tick(now_utc=now + timedelta(minutes=6), force_tfs=["H4"], **kw)                 # the bar has arrived
    assert "H4" in json.loads(led.get_state("last_processed"))
    assert calls["n"] == 2


def test_run_tick_gives_up_loudly_when_the_bar_never_arrives(tmp_path, monkeypatch):
    import sys
    import types

    from gold_unified.demo import executor as ex
    from tests.test_demo_support import make_cfg

    p, a = make_cfg(tmp_path)
    monkeypatch.setitem(sys.modules, "MetaTrader5", types.SimpleNamespace(initialize=lambda path=None: True, shutdown=lambda: None,
                                                                          account_info=lambda: types.SimpleNamespace(login=100000001), last_error=lambda: (0, "")))
    monkeypatch.setattr(pl, "_heartbeat", lambda *a, **k: None)
    monkeypatch.setattr(ex, "guard", lambda *a, **k: None)
    monkeypatch.setattr(ex, "enforce_kill", lambda *a, **k: {"killed": False})
    for f in ("sync_trades", "manage_trailing", "enforce_time_stops", "manage_native_exits"):
        monkeypatch.setattr(ex, f, lambda *a, **k: 0)
    from gold_unified.demo import signals as sg
    monkeypatch.setattr(sg, "LiveData", lambda *a, **k: object())
    monkeypatch.setattr(pl, "_collect", lambda *a, **k: (_ for _ in ()).throw(pl.DataNotReady("never")))
    late = utc(2026, 11, 25, 5, 0)                                                          # 7 h after the 00:00 server close
    pl.run_tick(now_utc=late, force_tfs=["H4"], config_path=p, approval_path=a, ledger_path=tmp_path / "l.db", follower_ledgers={})
    led = DemoLedger(tmp_path / "l.db")
    assert "H4" in json.loads(led.get_state("last_processed"))
    assert any("GAVE UP" in r["message"] for r in led.rows("SELECT message FROM events WHERE level='ERROR'"))


def test_store_key_survives_a_torn_read_while_the_store_is_rewritten(tmp_path, monkeypatch):
    from gold_unified import p6_shared as ps
    store = _store(tmp_path)
    good = store.read_bytes()
    store.write_bytes(good[:20])                                                           # a half-written file, as seen mid-rewrite
    monkeypatch.setattr(ps.time, "sleep", lambda s: store.write_bytes(good))               # the writer finishes during the first pause
    assert ps.store_key(store).startswith("5|")
