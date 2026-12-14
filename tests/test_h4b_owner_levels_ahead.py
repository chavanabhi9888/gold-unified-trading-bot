"""h4b owner-levels-ahead rule (owner, 11 Dec 2026): skip a breakout with one of the owner's levels within 1.5 x the stop ahead, unless the breakout candle is strong."""
import json
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from gold_unified.demo.executor import owner_level_near_check
from ma_demo import sr

NOW = datetime(2026, 12, 11, 8, 0, tzinfo=timezone.utc)


@pytest.fixture
def levels(tmp_path, monkeypatch):
    def put(vals):
        f = tmp_path / "manual_levels.json"
        f.write_text(json.dumps({"saved_utc": "2026-12-10T10:50:22+00:00", "levels": vals}), encoding="utf-8")
        monkeypatch.setattr(sr, "MANUAL_LEVELS", f)
    return put


def sig(direction, close, open_, atr=5.0):
    return SimpleNamespace(direction=direction, sl_dist=2 * atr, sl=close - direction * 2 * atr, payload={"candidate": {"open": open_, "close": close, "atr": atr}})


def test_yesterdays_sell_just_above_the_owners_support_is_skipped(levels):
    levels([3736.0, 3753.0, 3800.0])
    r = owner_level_near_check(sig(-1, 3759.4, 3762.0), 3759.4, NOW, 1.5, 1.5)
    assert not r["ok"] and "support 3753.00" in r["detail"]


def test_yesterdays_buy_under_the_owners_resistance_is_skipped(levels):
    levels([3754.0, 3800.0, 3816.0])
    r = owner_level_near_check(sig(1, 3786.3, 3783.0, atr=5.2), 3786.3, NOW, 1.5, 1.5)
    assert not r["ok"] and "resistance 3800.00" in r["detail"]


def test_a_strong_breakout_candle_is_taken_even_near_a_level(levels):
    levels([3737.0, 3750.0, 3785.0])
    r = owner_level_near_check(sig(-1, 3751.0, 3786.0, atr=6.3), 3751.0, NOW, 1.5, 1.5)      # a $35 crash candle = 5.5 x ATR
    assert r["ok"] and "strong" in r["detail"]


def test_a_level_further_away_or_behind_does_not_block(levels):
    levels([3700.0, 3770.0])                                                               # SELL at 3759: 3770 is behind, 3700 is 59 away (limit 15)
    assert owner_level_near_check(sig(-1, 3759.0, 3760.0), 3759.0, NOW, 1.5, 1.5)["ok"]


def test_no_saved_levels_means_the_rule_is_not_applied(levels, monkeypatch, tmp_path):
    monkeypatch.setattr(sr, "MANUAL_LEVELS", tmp_path / "missing.json")
    r = owner_level_near_check(sig(1, 3786.0, 3785.0), 3786.0, NOW, 1.5, 1.5)
    assert r["ok"] and "not applied" in r["detail"]


def test_the_rule_is_off_unless_the_config_turns_it_on():
    from gold_unified.demo.config import StrategyCfg
    assert StrategyCfg.__dataclass_fields__["owner_levels_near_r"].default == 0.0
