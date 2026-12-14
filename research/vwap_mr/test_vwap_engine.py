"""Tests of the VWAP mean-reversion research engine."""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

spec = importlib.util.spec_from_file_location("vwap_engine", Path(__file__).resolve().parent / "engine.py")
e = importlib.util.module_from_spec(spec)
spec.loader.exec_module(e)

T0 = np.datetime64("2024-03-04T10:00")
P = dict(K=2.0, E=0.6, R=2.5)


def random_m1(days=6, seed=3):
    rng = np.random.default_rng(seed)
    times = np.concatenate([np.datetime64(f"2024-03-{4 + d:02d}T01:00") + np.arange(1300) * e.M1 for d in range(days)])
    c = 2000 + rng.normal(0, 0.35, len(times)).cumsum()
    o = np.append(c[0], c[:-1])
    return pd.DataFrame(dict(time=times.astype("datetime64[ns]"), open=o, high=np.maximum(o, c) + rng.random(len(c)) * 0.3, low=np.minimum(o, c) - rng.random(len(c)) * 0.3, close=c,
                             volume=rng.integers(20, 200, len(c)), spread=0.3))


def test_vwap_restarts_every_session():
    m5 = e.five(random_m1(2))
    first = m5.groupby("day").head(1)
    assert np.allclose(first.vwap, (first.high + first.low + first.close) / 3)


def test_cutting_the_data_never_changes_an_earlier_value_or_trigger():
    m1 = random_m1()
    m5 = e.five(m1)
    full, _ = e.triggers(m1, m5, P)
    assert len(full) > 10
    for cut in (2000, 5233):
        part_m1 = m1.iloc[:cut].reset_index(drop=True)
        limit = part_m1.time.iloc[-1].to_datetime64() + e.M1
        part, _ = e.triggers(part_m1, e.five(part_m1), P)
        want = [(x["time"], x["side"], x["extreme"], x["vwap"]) for x in full if x["time"] <= limit - e.M5]
        got = [(x["time"], x["side"], x["extreme"], x["vwap"]) for x in part if x["time"] <= limit - e.M5]
        assert got == want


def test_every_trigger_is_stretched_and_one_per_excursion():
    m1 = random_m1()
    found, funnel = e.triggers(m1, e.five(m1), P)
    assert funnel["M1 reversals (triggers)"] == len(found) <= funnel["excursions (|z| reached K)"]
    assert all(-x["side"] * x["z"] >= P["K"] / 2 - 1e-9 for x in found)


class Fixed:
    """Every trade enters at bid 100.00 / ask 100.30 and ends the way the list says."""

    def __init__(self, outcomes):
        self.outcomes = list(outcomes)

    def quote(self, when):
        return 0, when, 100.0, 100.30

    def exit(self, where, side, stop, target):
        rule, price = self.outcomes.pop(0)
        if price is None:
            price = stop if rule == "stop" else target
        return rule, self.now + e.M1, price, price - (0 if side > 0 else 0.30), 0.30


def run(prices, extremes, monkey=None, gap=60):
    market = Fixed(prices)
    found = [dict(time=T0 + i * gap * e.M1, side=1, extreme=x, vwap=105.0, atr=1.0, z=-3.0) for i, x in enumerate(extremes)]
    market.now = T0
    real_exit = market.exit

    def exit(where, side, stop, target):
        market.now = found[0]["time"]
        return real_exit(where, side, stop, target)
    market.exit = exit
    funnel = {}
    return e.simulate(found, market, funnel), funnel


def test_the_stop_must_fit_what_is_left_of_the_ten_dollar_day():
    # fill 100.40; extreme 94.41 -> stop 94.40 -> planned 6.10
    d, f = run([("stop", None), ("stop", None)], [94.41, 94.41])
    assert len(d) == 1 and abs(d.net.iloc[0] + 6.10) < 1e-9
    assert f["rejected: structural stop does not fit the daily risk budget"] == 1          # only 3.90 left
    d, _ = run([("stop", None), ("stop", None)], [94.41, 96.71])                           # planned 3.80 fits
    assert len(d) == 2 and d.day_net_after.iloc[-1] >= -10.0


def test_at_most_five_trades_a_day_and_none_after_the_budget_is_gone():
    d, f = run([("target", None)] * 7, [99.0] * 7)
    assert len(d) == 5 and f["rejected: 5 trades already today"] == 2
    d, f = run([("stop", 89.0)], [99.0, 99.0])                                            # a gap far through the stop
    assert len(d) == 1 and d.day_net_after.iloc[0] < -10 and f["rejected: daily risk budget already used up"] == 1


def test_spread_is_charged_once():
    d, _ = run([("target", None)], [99.0])
    r = d.iloc[0]
    assert abs(r.net - (105.0 - 100.40)) < 1e-9 and abs(r.gross - r.spread_cost - r.slippage - r.net) < 1e-9 and r.spread_cost == r.entry_spread


def test_candle_execution_stop_first_gap_at_open_and_time_limit():
    t = (T0 + np.arange(90) * e.M1).astype("datetime64[ns]")
    flat = pd.DataFrame(dict(time=t, open=100.0, high=100.2, low=99.8, close=100.0, spread=0.3))
    rule, when, price, _, _ = e.Candles(flat).exit(0, 1, 99.0, 103.0)
    assert rule == "time" and when == T0 + 60 * e.M1
    both = flat.copy()
    both.loc[0, ["high", "low"]] = [104.0, 98.0]
    assert e.Candles(both).exit(0, 1, 99.0, 103.0)[0] == "stop"
    gap = flat.copy()
    gap.loc[1, ["open", "high", "low", "close"]] = [97.0, 97.1, 96.9, 97.0]
    assert e.Candles(gap).exit(0, 1, 99.0, 103.0)[2] == 97.0


def test_tick_execution_bid_ask_time_limit_and_flat_before_rollover():
    t = (T0 + np.arange(0, 4000, 10).astype("timedelta64[s]")).astype("datetime64[ms]")
    bid = np.full(len(t), 100.0)
    m = e.Ticks(lambda key: (t, bid, bid + 0.3))
    where, when, b, a = m.quote(T0)
    rule, end, price, _, _ = m.exit(where, -1, 101.0, 99.0)
    assert rule == "time" and end == T0 + e.HOLD and price == 100.3                       # a SELL leaves on the Ask
    spike = bid.copy()
    spike[5] = 98.9
    m = e.Ticks(lambda key: (t, spike, spike + 0.3))
    assert m.exit(m.quote(T0)[0], 1, 99.0, 103.0)[0] == "stop" and m.exit(m.quote(T0)[0], 1, 99.0, 103.0)[2] == 98.9
    assert e.deadline(np.datetime64("2024-03-04T23:20", "ms")) == np.datetime64("2024-03-04T23:55", "ms")
