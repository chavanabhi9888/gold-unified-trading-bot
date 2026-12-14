"""Automatic extra level when the owner's outermost level breaks (owner, 14 Dec 2026): dashboard_web/auto_levels.py. No terminal, no Telegram."""
import json
from datetime import datetime, timezone

import pandas as pd
import pytest

from dashboard_web import auto_levels as A

SAVED = "2026-12-11T06:00:00+00:00"
NOW = datetime(2026, 12, 14, 8, 0, tzinfo=timezone.utc)
OWNER = [3641.0, 3697.0, 3754.0, 3797.0]


def m15(last_close, swing_high=None, swing_low=None):
    n = 40
    d = pd.DataFrame(dict(time=pd.date_range("2026-12-14 01:00", periods=n, freq="15min"), open=3700.0, high=3701.0, low=3699.0, close=3700.0))
    if swing_high:
        d.loc[10, "high"] = swing_high
    if swing_low:
        d.loc[20, "low"] = swing_low
    d.loc[n - 1, "close"] = last_close
    return d


def d1(high=3700.0, low=3600.0, close=3650.0):
    return pd.DataFrame(dict(time=[pd.Timestamp("2026-12-11")], high=[high], low=[low], close=[close]))


@pytest.fixture
def files(tmp_path, monkeypatch):
    for name, value in (("FILE", tmp_path / "manual_levels.json"), ("FOLDER", tmp_path), ("STATE", tmp_path / "auto_state.json")):
        monkeypatch.setattr(A, name, value)
    A.FILE.write_text(json.dumps(dict(saved_utc=SAVED, levels=OWNER, image="x.jpg", price_when_saved=3653.89)), encoding="utf-8")
    return tmp_path


def go(candles, sent, **kw):
    return A.run(candles, kw.get("daily", d1()), kw.get("closed", NOW), NOW, sent.append, kw.get("dry", False))


def saved():
    return json.loads(A.FILE.read_text(encoding="utf-8"))


def test_a_middle_level_break_changes_nothing(files):
    sent = []
    go(m15(3760.0, swing_high=3830.0), sent)
    assert saved()["levels"] == OWNER and not sent


def test_above_the_highest_adds_the_nearest_swing_at_least_20_beyond(files):
    sent = []
    go(m15(3800.0, swing_high=3830.0), sent)
    s = saved()
    assert s["levels"] == OWNER + [3830.0] and s["saved_utc"] == SAVED and s["image"] == "x.jpg"
    assert s["auto"][0]["level"] == 3830.0 and not sent                  # the message goes out with the chart, from announce()
    go(m15(3800.0, swing_high=3830.0), sent)                            # the next run: 3830 is now the highest, nothing more
    assert saved()["levels"] == OWNER + [3830.0]


def test_below_the_lowest_mirrors(files):
    go(m15(3630.0, swing_low=3605.0), [])
    assert saved()["levels"] == [3605.0] + OWNER


def test_a_swing_nearer_than_20_is_skipped_for_a_daily_pivot(files):
    go(m15(3800.0, swing_high=3810.0), [], daily=d1(high=3800.0, low=3700.0, close=3790.0))     # R1 = 3827
    assert saved()["auto"][0]["source"] == "daily pivot" and saved()["auto"][0]["level"] >= 3820.0


def test_nothing_found_tells_the_owner_once(files):
    sent = []
    go(m15(3900.0), sent)
    go(m15(3900.0), sent)
    assert saved()["levels"] == OWNER and len(sent) == 1


def test_a_candle_closed_before_the_save_and_a_dry_run_change_nothing(files):
    sent = []
    go(m15(3800.0, swing_high=3830.0), sent, closed=datetime(2026, 12, 11, 5, 0, tzinfo=timezone.utc))
    go(m15(3800.0, swing_high=3830.0), sent, dry=True)
    assert saved()["levels"] == OWNER and not sent


def test_a_full_list_of_the_owners_own_levels_is_left_alone():
    record = dict(saved_utc=SAVED, levels=[3600.0 + 10 * i for i in range(12)])
    assert A.updated_record(record, 1, 3830.0, "swing", 3800.0, NOW) is None


def test_each_change_is_sent_once_with_a_chart(files, monkeypatch):
    monkeypatch.setattr(A, "SENT", files / "sent_state.json")
    got, candles = [], m15(3800.0, swing_high=3830.0)
    send = lambda text, png, chat: got.append((text, png, chat)) or True
    A.announce(candles, send, ["1"])
    A.announce(candles, send, ["1"])
    assert len(got) == 1 and got[0][1].startswith(b"\x89PNG") and "3,797.00" in got[0][0]
    go(candles, [])                                                      # 3830 is added: a new message that says so
    A.announce(candles, send, ["1"])
    assert len(got) == 2 and "3,830.00 added automatically" in got[1][0] and len(got[1][0]) < 1000
    A.FILE.unlink()
    A.announce(candles, send, ["1"])
    A.announce(candles, send, ["1"])
    assert len(got) == 3 and "removed" in got[2][0] and got[2][1] is None


def test_a_failed_send_is_tried_again_only_for_that_chat(files, monkeypatch):
    monkeypatch.setattr(A, "SENT", files / "sent_state.json")
    got = []
    A.announce(m15(3700.0), lambda t, p, c: got.append(c) or c == "1", ["1", "2"])
    A.announce(m15(3700.0), lambda t, p, c: got.append(c) or True, ["1", "2"])
    assert got == ["1", "2", "2"]
