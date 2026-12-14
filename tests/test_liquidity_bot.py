"""LIQ_M5 "Liquidity break 5m" (owner, 11 Dec 2026): ma_demo/liquidity.py."""
import pandas as pd

from ma_demo import liquidity as L


def m5_days(today):
    rows = []
    t = pd.Timestamp("2026-12-09 00:00")
    for i in range(200):                                            # yesterday: between 90 and 110
        rows.append(dict(time=t + pd.Timedelta(minutes=5 * i), open=100.0, high=110.0 if i == 50 else 101.0, low=90.0 if i == 60 else 99.0, close=100.0))
    t = pd.Timestamp("2026-12-10 00:00")
    for i, c in enumerate(today):
        rows.append(dict(time=t + pd.Timedelta(minutes=5 * i), open=c, high=c + 0.5, low=c - 0.5, close=c))
    return pd.DataFrame(rows)


def d1(atr=8.0):
    t = pd.date_range("2026-11-01", "2026-12-09", freq="D")
    return pd.DataFrame(dict(time=t, open=100.0, high=100.0 + atr / 2, low=100.0 - atr / 2, close=100.0))


def day(*tail):
    """Today: 12 flat 5m candles (00:00-00:55), then the given (open, close) pairs from 01:00."""
    m5 = m5_days([100.0] * 12)
    t = pd.Timestamp("2026-12-10 01:00")
    add = [dict(time=t + pd.Timedelta(minutes=5 * i), open=o, high=max(o, c) + 0.5, low=min(o, c) - 0.5, close=c) for i, (o, c) in enumerate(tail)]
    return pd.concat([m5, pd.DataFrame(add)], ignore_index=True)


def at(m5):
    return L.setup(m5, d1(), m5.time.iat[-1] + pd.Timedelta(minutes=5), 0.26)


FLAT, BREAK = (100.0, 100.0), (100.0, 111.0)


def test_buy_after_15m_close_and_two_green_candles():
    x = at(day(FLAT, FLAT, BREAK, (111.0, 111.5), (111.5, 112.0)))     # 15m closes at 01:15; signal after the 01:20 candle
    assert x["signal"] and x["side"] == 1
    assert abs(x["sl"] - (110.0 - 0.25 * x["atr"])) < 0.01
    assert abs(x["tp"] - (x["entry"] + 1.5 * (x["entry"] - x["sl"]))) < 0.01
    assert abs(x["entry"] - 112.26) < 0.01


def test_no_signal_on_the_5m_break_the_15m_close_or_the_first_follow_candle():
    for tail in ((BREAK,), (FLAT, FLAT, BREAK), (FLAT, FLAT, BREAK, (111.0, 111.5))):
        assert not at(day(*tail))["signal"]


def test_a_candle_that_does_not_agree_ends_that_side_for_the_day():
    for second in ((111.5, 111.2), (109.0, 109.5)):                    # red above the level; green but back below it
        m5 = day(FLAT, FLAT, BREAK, (111.0, 111.5), second, (112.0, 112.5), (112.5, 113.0), (113.0, 113.5))
        assert not at(m5)["signal"]
        assert L.day_state(m5, m5.time.iat[-1] + pd.Timedelta(minutes=5))["breaks"][1]["state"] == "failed"


def test_sell_mirror_and_only_one_signal():
    tail = (FLAT, FLAT, (100.0, 89.0), (89.0, 88.5), (88.5, 88.0))
    x = at(day(*tail))
    assert x["signal"] and x["side"] == -1 and x["sl"] > 90.0
    assert not at(day(*tail, (88.0, 87.5)))["signal"]


def test_no_trade_when_day_opened_beyond_or_before_01_00_or_stop_too_far():
    assert not at(m5_days([111.0] * 20))["signal"]
    assert not at(m5_days([100.0] * 3 + [111.0, 111.0, 111.0]))["signal"]
    far = at(day(FLAT, FLAT, (100.0, 125.0), (125.0, 125.5), (125.5, 126.0)))   # far beyond with daily ATR ~8
    assert not far["signal"] and "no trade" in far["why"]


def test_day_end_close():
    assert not L.day_end_due(pd.Timestamp("2026-12-10 23:49"), pd.Timestamp("2026-12-10 10:00"))
    assert L.day_end_due(pd.Timestamp("2026-12-10 23:50"), pd.Timestamp("2026-12-10 10:00"))
    assert L.day_end_due(pd.Timestamp("2026-12-11 01:05"), pd.Timestamp("2026-12-10 22:00"))
