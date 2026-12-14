"""Spike alerts and headlines (dashboard_web/news_watch.py): the spike rule, forming candles, headline filtering, and that it can only alert."""
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(r"C:\GOLD_UNIFIED")
sys.path.insert(0, str(ROOT / "dashboard_web"))
import news_watch as N  # noqa: E402

T = datetime(2026, 12, 2, 6, 0, tzinfo=timezone.utc)


def bars(*last):
    """20 quiet candles with a range of 2, then the given (open, high, low, close) candles."""
    rows = [(100, 101, 99, 100)] * 20 + list(last)
    return [(T + timedelta(minutes=5 * i), *r) for i, r in enumerate(rows)]


def test_a_spike_is_more_than_three_times_the_average_of_the_previous_twenty():
    later = T + timedelta(hours=5)
    assert N.SPIKE_X == 3.0
    assert N.detect("GOLD", bars((100, 105.9, 100, 104)), later) == []                                   # 2.95x
    assert N.detect("GOLD", bars((100, 106, 100, 104)), later) == []                                     # exactly 3x is not MORE than 3x
    got = N.detect("GOLD", bars((100, 106.1, 100, 104.5)), later)[0]
    assert (got["ratio"], got["move"], got["direction"], got["forming"]) == (3.05, 4.5, "UP", False)
    old = [dict(got, ratio=2.6, at=(T + timedelta(minutes=5)).isoformat())]                              # saved under the earlier lower limit
    assert N.merge_spikes(old, [got], later) == [got]
    assert got["at"] == (T + timedelta(minutes=105)).isoformat(timespec="seconds")                      # dated by the candle close
    assert N.detect("GOLD", bars((100, 100.5, 92, 93)), later)[0]["direction"] == "DOWN"


def test_a_forming_candle_alerts_early_and_is_replaced_or_dropped_when_it_closes():
    now = T + timedelta(minutes=102)
    early = N.detect("GOLD", bars((100, 107, 100, 106.5)), now)
    assert early[0]["forming"]
    final = N.detect("GOLD", bars((100, 108, 100, 107)), now + timedelta(minutes=10))
    merged = N.merge_spikes(early, final, now)
    assert len(merged) == 1 and merged[0]["move"] == 7 and not merged[0]["forming"]
    assert N.merge_spikes(early, [], now) == [] and N.merge_spikes(final, [], now + timedelta(days=8)) == []


FEED = b"""<rss><channel>
<item><title>Gold steady ahead of Fed signals</title><link>https://economictimes.indiatimes.com/a</link><pubDate>Fri, 27 Nov 2026 07:35:41 +0530</pubDate></item>
<item><title>Goldman likes these 5 stocks</title><link>https://economictimes.indiatimes.com/b</link><pubDate>Fri, 27 Nov 2026 07:40:00 +0530</pubDate></item>
<item><title>Gold offer</title><link>javascript:alert(1)</link><pubDate>Fri, 27 Nov 2026 07:41:00 +0530</pubDate></item>
</channel></rss>"""


def test_headlines_keep_only_relevant_titles_with_safe_links():
    got = N.parse_feed(FEED)
    assert [h["title"] for h in got] == ["Gold steady ahead of Fed signals"] and got[0]["at"] == "2026-11-27T02:05:41+00:00"


class Term:
    TIMEFRAME_M5 = 5

    def __init__(self):
        self.calls = []

    def initialize(self, **kw):
        return True

    def shutdown(self):
        pass

    def symbol_select(self, *a):
        return True

    def copy_rates_from_pos(self, symbol, tf, start, n):
        self.calls.append(n)
        shift = 7200                                                                                       # server time is UTC+2 in December
        return [dict(time=int(b[0].timestamp()) + shift, open=b[1], high=b[2], low=b[3], close=b[4]) for b in bars((100, 108, 100, 107))]


def test_run_saves_alerts_into_live_json_without_losing_prices_and_survives_a_dead_feed(tmp_path, monkeypatch):
    class NoLock:
        def __init__(self, *a, **k):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False
    monkeypatch.setattr("gold_unified.lock.FileLock", NoLock)
    (tmp_path / "live.json").write_text(json.dumps(dict(updated="x", prices=dict(GOLD=dict(bid=1.0)), watch=dict(a=1))))
    term, now = Term(), T + timedelta(hours=3)
    feed = lambda url: FEED
    got = N.run(now=datetime(2026, 12, 2, 9, 0, tzinfo=timezone.utc), folder=tmp_path, mt5=term, get=feed)
    live = json.loads((tmp_path / "live.json").read_text())
    assert got["spike_count"] == 2 and live["prices"] == {"GOLD": {"bid": 1.0}} and live["watch"] == {"a": 1} and live["updated"] == "x"
    assert live["news_panel"]["spikes"][0]["at"] == "2026-12-02T07:45:00+00:00" and term.calls == [N.FIRST_BARS] * 2

    def dead(url):
        raise OSError("down")
    N.run(now=now + timedelta(minutes=20), folder=tmp_path, mt5=term, get=dead)
    assert term.calls[-1] == N.BARS and "spikes" in N.load(tmp_path)


def test_alerts_only_it_cannot_touch_a_trade():
    code = (ROOT / "dashboard_web" / "news_watch.py").read_text(encoding="utf-8")
    for banned in ("order_send", "order_check", "positions_get", "TRADE_ACTION", "gold_unified.demo", "INSERT INTO", "UPDATE ", ".env"):
        assert banned not in code, banned
