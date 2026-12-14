"""Tests of the M15/M5/M1 research engine."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine as e  # noqa: E402

T0 = np.datetime64("2024-03-04T10:00")


def five(rows, start=T0):
    return pd.DataFrame(dict(time=[start + i * e.M5 for i in range(len(rows))], open=[r[0] for r in rows], high=[r[1] for r in rows], low=[r[2] for r in rows], close=[r[3] for r in rows]))


def one(rows, start=T0, spread=0.20):
    return pd.DataFrame(dict(time=[start + i * e.M1 for i in range(len(rows))], open=[r[0] for r in rows], high=[r[1] for r in rows], low=[r[2] for r in rows], close=[r[3] for r in rows], spread=spread))


BASE = [(99, 99.5, 98.5, 99), (99, 99.8, 98.8, 99.2), (99.2, 101.0, 99, 99.5), (99.5, 100.0, 99, 99.4), (99.4, 99.9, 99.1, 99.5)]       # candle 2 is a swing high at 101


def test_a_swing_is_used_only_after_its_two_right_candles_and_then_breakout_and_retest_follow():
    hi, _ = e.pivots(np.array([99.5, 99.8, 101.0, 100.0, 99.9]), np.zeros(5))
    assert list(hi) == [False, False, True, False, False]
    rows = BASE + [(99.5, 102.0, 99.4, 101.5), (101.5, 101.8, 100.9, 101.2), (101.2, 101.4, 100.0, 100.5)]
    got = [s for s in e.setups(five(rows)) if s["side"] == 1]
    assert len(got) == 1
    s = got[0]
    assert s["level"] == 101.0 and s["breakout"] == 5 and s["retest"] == 6 and s["end"] == T0 + 8 * e.M5 and s["end_reason"] == "M5 closed back through the level"


def test_a_close_above_before_the_swing_is_confirmed_is_not_a_breakout():
    rows = BASE[:4] + [(99.4, 102.0, 99.1, 101.5), (101.5, 101.8, 101.1, 101.4)]          # candle 4 itself breaks: candle 2 never becomes a swing high
    assert not [s for s in e.setups(five(rows)) if s["side"] == 1 and s["level"] == 101.0]


def test_cutting_the_data_never_changes_an_earlier_setup():
    rng = np.random.default_rng(1)
    c = 2000 + rng.normal(0, 0.8, 3000).cumsum()
    o = np.append(c[0], c[:-1])
    m5 = five(list(zip(o, np.maximum(o, c) + rng.random(3000), np.minimum(o, c) - rng.random(3000), c)))
    full = e.setups(m5)
    for cut in (700, 1900):
        part = e.setups(m5.iloc[:cut])
        limit = m5.time.iloc[cut - 1] + e.M5
        want = [(s["side"], s["level"], s["breakout"], s["retest"] if s["retest"] is not None and s["retest"] < cut else None) for s in full if s["breakout"] < cut]
        assert [(s["side"], s["level"], s["breakout"], s["retest"]) for s in part] == want
        assert all(s["end"] is None or s["end"] <= limit for s in part)
    assert (e.trend(m5.iloc[:1500]) == e.trend(m5)[:1500]).all()


def test_candle_execution_takes_the_stop_first_and_fills_a_gap_at_the_open():
    both = e.Candles(one([(100, 104, 98, 101)] + [(101, 101, 101, 101)] * 6))
    assert both.exit(0, 1, 99.0, 102.8)[0] == "stop" and both.exit(0, 1, 99.0, 102.8)[2] == 99.0
    gap = e.Candles(one([(100, 100.5, 99.5, 100), (97, 97.5, 96.5, 97)] + [(97, 97, 97, 97)] * 5))
    assert gap.exit(0, 1, 99.0, 102.8)[2] == 97.0
    sell = e.Candles(one([(100, 100.9, 99.9, 100)] + [(100, 100, 100, 100)] * 6, spread=0.30))
    assert sell.exit(0, -1, 101.0, 97.0)[0] == "stop"                                     # the Ask (bid high + spread) reaches 101.2


def test_time_exit_is_the_close_of_the_fifth_candle():
    m = e.Candles(one([(100, 100.4, 99.8, 100.1 + k / 100) for k in range(8)]))
    rule, when, price, bid, spread = m.exit(0, 1, 99.0, 105.0)
    assert rule == "time" and when == T0 + 5 * e.M1 and abs(price - 100.14) < 1e-9


def test_tick_execution_uses_bid_for_buy_ask_for_sell_and_the_first_tick_after_five_minutes():
    t = (T0 + np.arange(0, 400, 20).astype("timedelta64[s]")).astype("datetime64[ms]")
    bid = np.full(len(t), 100.0)
    bid[3] = 98.7                                                                          # gap through a stop at 99
    m = e.Ticks(t, bid, bid + 0.25)
    rule, when, price, _, _ = m.exit(0, 1, 99.0, 103.0)
    assert rule == "stop" and price == 98.7 and when == t[3]
    assert m.exit(0, -1, 101.0, 99.0)[0] == "target"                                       # SELL target on the Ask: 98.95
    flat = e.Ticks(t, np.full(len(t), 100.0), np.full(len(t), 100.25))
    rule, when, price, _, _ = flat.exit(0, -1, 101.0, 97.0)
    assert rule == "time" and when == t[0] + np.timedelta64(300, "s") and price == 100.25


class Fixed:
    def __init__(self, bid, ask, out):
        self.q, self.out = (bid, ask), out

    def quote(self, when):
        return 0, when, *self.q

    def exit(self, i, side, stop, target):
        rule, price, bid, spread = self.out
        return rule, T0 + 3 * e.M1, target if price is None else price, bid if bid is not None else target - (0 if side > 0 else spread), spread


def go(side, stop, market, monkeypatch):
    monkeypatch.setattr(e, "trend", lambda m15: np.full(len(m15), side))
    m15 = pd.DataFrame(dict(time=[T0 - e.M15], close=[100.0]))
    funnel = {}
    return e.simulate([dict(side=side, level=100.0, time=T0, stop=stop)], market, m15, funnel), funnel


def test_net_target_is_exactly_250_and_spread_is_charged_once(monkeypatch):
    for side, stop in ((1, 98.5), (-1, 101.5)):
        d, _ = go(side, stop, Fixed(100.0, 100.26, ("target", None, None, 0.26)), monkeypatch)
        r = d.iloc[0]
        assert abs(r.net - 2.50) < 1e-9 and abs(r.spread_cost - 0.26) < 1e-9 and abs(r.slippage - 0.10) < 1e-9 and abs(r.gross - 2.86) < 1e-9


def test_trade_is_skipped_when_the_structural_stop_loses_more_than_three_dollars_or_the_spread_is_wide(monkeypatch):
    # BUY: fill = 100.26 + 0.10; loss at the stop = fill - stop + 0.10, so the lowest allowed stop is 97.46
    d, f = go(1, 97.45, Fixed(100.0, 100.26, ("target", None, None, 0.26)), monkeypatch)
    assert d.empty and f["rejected: structural stop would lose more than $3"] == 1
    d, _ = go(1, 97.46, Fixed(100.0, 100.26, ("stop", 97.46, 97.46, 0.26)), monkeypatch)
    assert len(d) == 1 and abs(d.net.iloc[0] + 3.00) < 1e-9
    d, f = go(1, 99.0, Fixed(100.0, 100.41, ("target", None, None, 0.41)), monkeypatch)
    assert d.empty and f["rejected: spread above $0.40"] == 1
    d, f = go(1, 100.0, Fixed(100.0, 100.2, ("target", None, None, 0.2)), monkeypatch)
    assert d.empty and f["rejected: stop already reached at entry"] == 1
