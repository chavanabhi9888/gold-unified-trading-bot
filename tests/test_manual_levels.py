"""The owner's own support / resistance levels: dashboard save (dashboard_web/levels.py) and how the MA bot reads them (ma_demo/sr.py)."""
import base64
import json
import sys
import threading
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dashboard_web"))
import levels  # noqa: E402
import server  # noqa: E402
from ma_demo import sr  # noqa: E402

PNG = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * 50).decode()
NOW = datetime(2026, 12, 8, 12, 0, tzinfo=timezone.utc)


@pytest.fixture
def store(tmp_path, monkeypatch):
    monkeypatch.setattr(levels, "FILE", tmp_path / "manual_levels.json")
    monkeypatch.setattr(levels, "FOLDER", tmp_path / "manual_levels")
    return tmp_path / "manual_levels.json"


def test_parse_accepts_the_ways_people_type_prices():
    assert levels.parse("3753, 3766\n3786/3795.5; 3753") == [3753.0, 3766.0, 3786.0, 3795.5]
    for bad in ("", "abc", "37.5.5", "3753, -1", " ".join(["3700"] * 13), "<script>"):
        with pytest.raises(ValueError):
            levels.parse(bad)


def test_save_then_the_bot_reads_them_until_changed(store):
    out = levels.save(dict(levels="3753, 3766, 3786, 3795", image=PNG), 3770.0, NOW)
    assert out["ok"] and levels.current()["image"] and levels.picture()[1] == "image/png"
    assert sr.block_levels(NOW + timedelta(hours=1), 3770.0, 3769.5, 3770.3, store) == (3766.0, 3786.0, True)
    assert sr.block_levels(NOW + timedelta(days=5), 3770.0, 3769.5, 3770.3, store) == (3766.0, 3786.0, True)          # no expiry: used until the next update
    assert sr.block_levels(NOW, 3800.0, 1.0, 2.0, store) == (3795.0, None, True)                                        # above every level: nothing on that side
    assert sr.manual_levels(NOW, 4500.0, store) == []                                                                    # far from the market: ignored
    levels.save(dict(clear=True), 3770.0, NOW)
    assert not store.exists() and sr.block_levels(NOW, 3770.0, 1.0, 2.0, store) == (1.0, 2.0, False)


def test_typing_mistakes_and_bad_files_are_refused(store):
    with pytest.raises(ValueError):
        levels.save(dict(levels="37660"), 3770.0, NOW)
    with pytest.raises(ValueError):
        levels.save(dict(levels="3766", image="data:text/html;base64," + base64.b64encode(b"<html>").decode()), 3770.0, NOW)
    assert not store.exists()
    store.write_text("not json", encoding="utf-8")
    assert sr.manual_levels(NOW, 3770.0, store) == []


def test_only_the_dashboard_itself_can_save(store):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"

    def post(headers):
        req = urllib.request.Request(base + "/api/levels", data=json.dumps(dict(levels="3766")).encode(), method="POST", headers=headers)
        try:
            return urllib.request.urlopen(req).status
        except urllib.error.HTTPError as e:
            return e.code

    try:
        assert post({}) == 403
        assert post({"X-Risk-Desk": "save-levels", "Origin": "http://evil.example"}) == 403
        assert post({"X-Risk-Desk": "save-levels", "Host": f"evil.example:{srv.server_address[1]}"}) == 403
        assert not store.exists()
        server.gold_price, old = (lambda: 3770.0), server.gold_price
        try:
            assert post({"X-Risk-Desk": "save-levels"}) == 200 and json.loads(store.read_text())["levels"] == [3766.0]
            assert json.load(urllib.request.urlopen(base + "/api/levels"))["levels"] == [3766.0]
        finally:
            server.gold_price = old
    finally:
        srv.shutdown()
        srv.server_close()


def test_gold_demo_strategies_use_the_levels_only_when_configured(store, monkeypatch):
    from types import SimpleNamespace as NS
    from gold_unified.demo.config import load_config
    from gold_unified.demo.executor import owner_level_check
    monkeypatch.setattr(sr, "MANUAL_LEVELS", store)
    c = load_config()
    assert c.strategies["P6"].owner_levels_block and c.strategies["P9b"].owner_levels_block
    assert not c.strategies["S4"].owner_levels_block
    assert owner_level_check(NS(direction=1), 3770.0, NOW)["ok"]                                   # nothing typed: passes
    levels.save(dict(levels="3766, 3772, 3795"), 3770.0, NOW)
    assert not owner_level_check(NS(direction=1), 3770.0, NOW)["ok"]                               # BUY 2.00 under 3772
    assert owner_level_check(NS(direction=-1), 3771.0, NOW)["ok"]                                  # SELL 5.00 above 3766
    assert not owner_level_check(NS(direction=-1), 3768.0, NOW)["ok"]
    assert not owner_level_check(NS(direction=1), 3770.0, NOW + timedelta(days=5))["ok"]           # still used days later
