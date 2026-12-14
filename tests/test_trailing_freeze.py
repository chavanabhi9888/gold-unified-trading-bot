"""Trailing freeze switch (owner, 11 Dec 2026): config/TRAILING_FREEZE.txt pauses stop moves per bot; the rules stay in the code."""
from pathlib import Path

import pytest

from gold_unified.demo import freeze
from gold_unified.demo.freeze import frozen, frozen_names


def test_names_comments_and_blank_lines(tmp_path):
    f = tmp_path / "f.txt"
    f.write_text("# header\n\nMA_M1   # MA 1m\n# S4  (switched back on)\nGB4_C\n", encoding="utf-8")
    assert frozen_names(f) == {"MA_M1", "GB4_C"}
    assert frozen("MA_M1", f) and not frozen("S4", f) and not frozen("MA_M", f)


def test_a_frozen_bot_skips_its_trailing_and_others_still_trail(tmp_path, monkeypatch):
    from gold_unified.demo import executor as ex
    f = tmp_path / "f.txt"
    f.write_text("S4\n", encoding="utf-8")
    monkeypatch.setattr(freeze, "FREEZE_FILE", f)
    calls = []
    monkeypatch.setattr(ex, "h4_after_r", lambda *a, **k: calls.append(a[4]["strategy"]) or 1)

    class Led:
        def open_trades(self):
            return [dict(strategy="S4", ticket=1, direction=1), dict(strategy="S4_BTC", ticket=2, direction=1)]

    class Cfg:
        strategies = {"S4": type("S", (), {"trailing": "h4_after_r"})(), "S4_BTC": type("S", (), {"trailing": "h4_after_r"})()}

    class Mt5:
        def positions_get(self, ticket):
            return [object()]

    assert ex.manage_trailing(Mt5(), Cfg(), Led(), None) == 1 and calls == ["S4_BTC"]


def test_no_file_means_nothing_is_frozen(tmp_path):
    assert frozen_names(tmp_path / "missing.txt") == set()


@pytest.mark.real_freeze_file
def test_the_real_file_names_every_live_bot():
    want = {"MA_M1", "MA_S1", "MA_M5", "SR_M15", "S4", "P6", "P9b", "forward_h4b_native", "forward_h4pb_native", "GB4_C", "S4_BTC", "H4B_BTC"}
    assert freeze.FREEZE_FILE == Path(__file__).resolve().parents[1] / "config" / "TRAILING_FREEZE.txt"
    assert frozen_names() == want


def test_every_stop_moving_path_checks_the_switch():
    root = Path(__file__).resolve().parents[1]
    ex = (root / "gold_unified" / "demo" / "executor.py").read_text(encoding="utf-8")
    assert 'if frozen(t["strategy"]):' in ex.split("def manage_trailing")[1].split("def ")[0]
    assert "frozen(t[\"strategy\"])" in (root / "gb4_demo" / "tick.py").read_text(encoding="utf-8").split("def manage_rule_c")[1].split("\ndef ")[0]
    ma = (root / "ma_demo" / "tick.py").read_text(encoding="utf-8").split("def manage_lock")[1].split("\ndef ")[0]
    for check in ('frozen("MA_M5")', "frozen(bounce.NAME)", 'frozen(t["strategy"])'):
        assert check in ma
