"""Atomic writes (no half-written shared files) and the digest's health freshness."""
import json
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import pytest

from gold_unified import atomic, digest


def test_atomic_parquet_is_never_seen_half_written(tmp_path):
    p = tmp_path / "s.parquet"
    big = pd.DataFrame({"time": pd.date_range("2020-01-01", periods=200_000, freq="min"), "v": range(200_000)})
    atomic.to_parquet(big.iloc[:10], p)
    stop, errs, reads = False, [], [0]

    def reader():
        while not stop:
            try:
                n = len(pd.read_parquet(p))
                assert n in (10, 200_000)                                                           # whole old file or whole new file, never a part
                reads[0] += 1
            except OSError:
                pass                                                                                # the instant of the swap: Windows may refuse to open the file or cut a read short (readers retry)
            except Exception as e:
                errs.append(repr(e)[:80])
    t = threading.Thread(target=reader)
    t.start()
    for _ in range(6):
        atomic.to_parquet(big, p)
        atomic.to_parquet(big.iloc[:10], p)
    stop = True
    t.join()
    assert errs == [] and reads[0] > 0
    assert [x.name for x in tmp_path.iterdir()] == ["s.parquet"]                                    # no temporary files left behind


def test_the_retrying_reader_survives_the_swap_instant(tmp_path, monkeypatch):
    p = tmp_path / "s.parquet"
    atomic.to_parquet(pd.DataFrame({"v": [1, 2, 3]}), p)
    calls = []
    real = pd.read_parquet

    def flaky(path, **k):
        calls.append(1)
        if len(calls) < 3:
            raise PermissionError("busy")
        return real(path, **k)
    monkeypatch.setattr(pd, "read_parquet", flaky)
    assert len(atomic.read_parquet(p, delay=0.01)) == 3 and len(calls) == 3
    monkeypatch.setattr(pd, "read_parquet", lambda *a, **k: (_ for _ in ()).throw(ValueError("not transient")))
    with pytest.raises(ValueError):
        atomic.read_parquet(p, delay=0.01)


def test_a_failed_write_keeps_the_old_file_and_leaves_nothing_behind(tmp_path):
    p = tmp_path / "x.json"
    atomic.write_text(p, '{"ok": 1}')

    class Boom:
        def to_parquet(self, path, **k):
            Path(path).write_bytes(b"partial")                                                      # a crash after part of the file was written
            raise RuntimeError("killed mid-write")
    with pytest.raises(RuntimeError):
        atomic.to_parquet(Boom(), p)
    assert json.loads(p.read_text()) == {"ok": 1} and [x.name for x in tmp_path.iterdir()] == ["x.json"]
    atomic.write_bytes(p, b"new")
    assert p.read_bytes() == b"new"


def test_the_shared_file_writers_use_atomic_writes():
    root = Path(r"C:\GOLD_UNIFIED")
    for f in ("scripts/update_gold_store.py", "btc_demo/store.py", "btc_demo/tick.py", "dashboard_web/charts.py", "dashboard_web/live_prices.py", "scripts/digest.py", "scripts/run_pipeline.py"):
        src = (root / f).read_text(encoding="utf-8")
        assert "atomic." in src, f
    assert ".to_parquet(f)" not in (root / "scripts" / "update_gold_store.py").read_text(encoding="utf-8").replace("atomic.to_parquet", "")


def test_the_digest_says_when_health_was_checked_and_flags_an_old_check(tmp_path, monkeypatch):
    if not (digest.ROOT / "data" / "gold" / "D1.parquet").exists():
        pytest.skip("needs the local market data (data/gold), which git does not keep")
    (tmp_path / "reports" / "status").mkdir(parents=True)
    f = tmp_path / "reports" / "status" / "health_latest.json"
    f.write_text(json.dumps([dict(name="task X", status="OK", detail="")] * 3))
    now = datetime.now(timezone.utc)
    m = digest.load_market()                                                                          # the real candles, loaded before ROOT points at the temporary folder
    monkeypatch.setattr(digest, "ROOT", tmp_path)
    snap = digest.collect(now, None, m)
    assert snap["health_total"] == 3 and snap["health_checked"] and not snap["health_issues"]
    assert "checks OK (checked " in "\n".join(digest.render(snap))
    old = time.time() - 9 * 3600
    import os
    os.utime(f, (old, old))
    snap = digest.collect(now, None, m)
    assert any("health check is 9 h old" in n for n, _ in snap["health_issues"])


def test_live_json_that_is_unreadable_is_served_as_empty_prices(tmp_path, monkeypatch):
    import importlib.util
    import urllib.request
    from http.server import ThreadingHTTPServer
    spec = importlib.util.spec_from_file_location("srv", r"C:\GOLD_UNIFIED\dashboard_web\server.py")
    S = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(S)
    monkeypatch.setattr(S, "IMAGE_ROOT", tmp_path)
    (tmp_path / "live.json").write_text('{"updated": "x", "prices": {"GOLD": {"bi')                 # a truncated file
    srv = ThreadingHTTPServer(("127.0.0.1", 0), S.Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        assert json.loads(urllib.request.urlopen(f"http://127.0.0.1:{srv.server_address[1]}/api/live").read()) == {"updated": None, "prices": {}}
    finally:
        srv.shutdown()
        srv.server_close()
