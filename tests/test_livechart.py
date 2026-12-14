"""Each bot tab shows the live chart of its main timeframe (dashboard_web/livechart.py): read-only, same shape as the next-trade charts."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "dashboard_web"))
import livechart as L  # noqa: E402


def test_every_bot_has_its_main_timeframe():
    assert {k: v[1] for k, v in L.MAIN.items()} == {"MA1": "M1", "MAS1": "M1", "MA5": "M5", "H4B": "M5", "P6": "M15", "P9b": "M15", "CARRY15": "M15", "M15ONCE": "M15", "M30ONCE": "M30", "GB4": "H1", "S4": "H4", "H4PB": "H4", "BTC": "H4"}


def test_a_bot_without_one_timeframe_has_no_chart():
    assert L.build("ALL")["ok"] is False and L.build("BTCH4B")["ok"] is False


def test_ma_chart_from_the_snapshot(tmp_path, monkeypatch):
    import json
    bars = [[f"2026-12-07T10:{i:02d}:00+00:00", 3600 + i, 3601 + i, 3599 + i, 3600.5 + i, 100] for i in range(60)]
    snap = dict(updated="2026-12-07T11:00:00+00:00", strategies={"MA_M1": dict(bars=bars, fast=[3600.0] * 60, slow=[3599.0] * 60, spans=[9, 21], support=3590.0, resistance=None)})
    f = tmp_path / "s.json"
    f.write_text(json.dumps(snap))
    monkeypatch.setattr(L, "SNAPSHOT", f)
    c = L.build("MA1")
    assert c["ok"] and c["tf"] == "M1" and len(c["bars"]) == 60
    assert [s["name"] for s in c["series"]] == ["EMA 9", "EMA 21"] and [l["name"] for l in c["levels"]] == ["support"]
    assert c["bars"][-1][4] == 3659.5


def test_saved_files_give_closed_candles_in_order():
    for bot in ("P6", "GB4", "S4", "M30ONCE"):
        c = L.build(bot)
        if not c["ok"]:
            pytest.skip("local market data is missing")
        t = [b[0] for b in c["bars"]]
        assert t == sorted(t) and all(b[2] >= b[3] for b in c["bars"])
