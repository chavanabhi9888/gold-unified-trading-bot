"""Tests of the tick-compression scalp engine, on made-up quotes only."""
import importlib.util
from datetime import date, datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

spec = importlib.util.spec_from_file_location("tcs_engine", Path(__file__).resolve().parent / "engine.py")
e = importlib.util.module_from_spec(spec)
spec.loader.exec_module(e)

TH = dict(box_ratio_cut_atr_h1=0.2622, speed_ratio_cut=1.1, imbalance_cut=0.15, min_quotes_10s=10)     # looser than the frozen values so that made-up quotes give enough signals


@pytest.fixture(autouse=True)
def short_warmup(monkeypatch):
    monkeypatch.setattr(e, "WARMUP_MINUTES", 300)
DAY = int(datetime(2024, 3, 5, tzinfo=timezone.utc).timestamp() * 1000)
ALL = np.array([[0, 2**62]], np.int64)
NONE = np.empty((0, 2), np.int64)


def test_sessions_follow_local_clocks_through_daylight_saving():
    winter = e.session_intervals(date(2024, 1, 10), date(2024, 1, 10))
    hours = [((a % 86400000) / 3600000, (b % 86400000) / 3600000) for a, b in winter]
    assert hours == [(10.0, 13.0), (15.0, 19.0)]                                           # London 08-11 GMT and New York 08-12 EST in server time
    gap = e.session_intervals(date(2024, 3, 20), date(2024, 3, 20))                        # US clocks have changed, Europe's have not
    assert [(a % 86400000) / 3600000 for a, _ in gap] == [10.0, 14.0]


def test_intervals_merge_and_membership_is_half_open():
    iv = e.merge([(10, 20), (15, 30), (40, 50)])
    assert iv.tolist() == [[10, 30], [40, 50]]
    assert e.inside(iv, np.array([9, 10, 29, 30, 45, 50])).tolist() == [False, True, True, False, True, False]


class Flat:
    """A hand-built market for the exit rules: quotes every second."""

    def __init__(self, bids, spread=0.20, step_ms=1000):
        self.ms = DAY + np.arange(len(bids)) * step_ms
        self.b = np.array(bids, float)
        self.sp = spread
        minute = self.ms // 60000
        st = np.flatnonzero(np.r_[True, np.diff(minute) != 0])
        self.m_id = minute[st]
        self.m_bid_low = np.minimum.reduceat(self.b, st)
        self.m_ask_high = np.maximum.reduceat(self.b + spread, st)

    def quotes(self, k):
        return self.b[k], self.b[k] + self.sp


def exit_of(bids, side=1, fill=100.30, stop=98.30, slip=0.10, floor=-10.0):
    r = side * (fill - stop) + slip
    return e.manage(Flat(bids), 0, side, fill, stop, r, slip, floor), r


def test_a_stall_closes_after_five_minutes_not_three():
    got, _ = exit_of([100.10] * 1000)
    assert got[0] == "stall" and got[1] == 300


def test_reaching_half_r_keeps_the_trade_until_the_time_limit():
    bids = [100.10] * 1000
    bids[100] = 100.30 + 1.2                                                              # net +1.1 of R 2.1 is above 0.5R and below 1R
    got, _ = exit_of(bids)
    assert got[0] == "time limit" and got[1] == 900


def test_target_is_exactly_three_r_and_filled_at_the_level():
    bids = [100.10] * 20 + [110.0] * 1000
    got, r = exit_of(bids)
    assert got[0] == "target" and abs(got[2] - (100.30 + 3 * r)) < 1e-9


def test_breakeven_then_stop_nets_zero():
    bids = [100.10] * 10 + [102.70] + [100.40] + [100.10] * 1000                          # +1R reached, then back to entry + slippage
    got, _ = exit_of(bids)
    assert got[0] == "breakeven stop" and got[3] and got[1] == 11


def test_trail_uses_the_two_completed_minutes_and_only_after_breakeven():
    bids = [100.10] * 5 + [102.80] * 175 + [102.30] * 100 + [102.80] * 700                # high for minutes 0-2, then a dip below the two-candle low
    got, _ = exit_of(bids)
    assert got[0] == "trail stop" and got[1] == 180 and abs(got[2] - 102.30) < 1e-9
    low_only = [100.10] * 1000                                                            # never at +1R: no trail, ends by stall
    assert exit_of(low_only)[0][0] == "stall"


def test_stop_comes_before_target_and_gaps_fill_at_the_quote():
    got, _ = exit_of([100.10, 100.10, 97.0] + [110.0] * 1000)
    assert got[0] == "stop" and got[2] == 97.0


def test_sell_exits_on_the_ask_and_daily_floor_tightens_the_stop():
    got, _ = exit_of([100.00] * 5 + [101.85] + [100.0] * 1000, side=-1, fill=99.90, stop=102.0)       # ask 102.05 is through the stop although the bid is not
    assert got[0] == "stop" and abs(got[2] - 102.05) < 1e-9
    got, _ = exit_of([100.10] * 3 + [99.30] + [100.10] * 1000, floor=-1.0)                           # day floor -1.00: level 100.30 - 0.90 = 99.40
    assert got[1] == 3


def synthetic(seed=5, hours=60, start=DAY):
    """Quotes with quiet stretches and bursts, enough to arm boxes and signal."""
    rng = np.random.default_rng(seed)
    t, mids, now, mid = [], [], start, 2000.0
    while now < start + hours * 3600000:
        burst = rng.random() < 0.01
        n = int(rng.integers(150, 400)) if burst else int(rng.integers(200, 600))
        gap = rng.integers(30, 120, n) if burst else rng.integers(200, 1400, n)
        drift = rng.choice([-1, 1]) * (0.03 if burst else 0.0)
        for g in gap:
            now += int(g)
            mid += drift + rng.normal(0, 0.02 if burst else 0.012) - 0.002 * (mid - 2000) * (not burst)
            t.append(now)
            mids.append(mid)
    ms = np.array(t, np.int64)
    c = np.round(np.array(mids) * 100).astype(np.int64)
    return ms, (c - 11).astype(np.int32), (c + 11).astype(np.int32)


def market(ms, b, a, **kw):
    return e.Market(ms, b, a, TH, kw.get("sessions", ALL), kw.get("news", NONE), kw.get("model"))


def all_trades(mk, flt=True, cap=True, slip=0.10):
    return e.run(mk, flt, slip, cap, 0, 2**62)


def test_runs_keep_the_rules_and_the_baseline_signals_on_the_break_itself():
    ms, b, a = synthetic(hours=120)
    mk = market(ms, b, a)
    d, f = all_trades(mk)
    base, fb = all_trades(mk, flt=False)
    assert len(d) >= 5 and len(base) > len(d)
    for x in (d, base):
        assert (x.r <= 4.0 + 1e-9).all() and (x.day_net_after >= -10.0 - 0.8).all()
        assert (x.entry_ms - x.signal_ms >= 250).all() and (x.entry_ms - x.signal_ms <= 5000).all()
        assert np.allclose(x.net, x.gross - x.spread_cost - x.slippage)
        assert (x.box_arm_ms.to_numpy()[1:] >= x.exit_ms.to_numpy()[:-1] + e.COOLDOWN_MS).all()          # one position, one trade per box, 15 minutes after an exit
        assert x.box_arm_ms.is_unique
    assert fb["break without a tick-filter signal"] == 0 and f["break without a tick-filter signal"] > 0
    for row in d.itertuples():
        j = int(np.searchsorted(ms, row.signal_ms))
        assert any(mk.tick_signal(q, row.side) for q in range(j, j + 3) if ms[q] == row.signal_ms)


def test_cutting_the_data_never_changes_an_earlier_trade():
    ms, b, a = synthetic(seed=9, hours=120)
    full, _ = all_trades(market(ms, b, a))
    for share in (0.45, 0.8):
        z = int(len(ms) * share)
        part, _ = all_trades(market(ms[:z], b[:z], a[:z]))
        want = full[full.exit_ms < ms[z - 1] - 60000]
        assert len(part) >= len(want) > 0
        pd.testing.assert_frame_equal(part.iloc[:len(want)].reset_index(drop=True), want.reset_index(drop=True))


def test_spread_cap_news_and_model_spread():
    ms, b, a = synthetic(hours=120)
    wide_b, wide_a = b - 20, a + 20                                                       # spread 0.62, same mid
    d, f = all_trades(market(ms, wide_b, wide_a))
    assert d.empty and f["signal: spread above $0.35"] > 0
    raw, _ = all_trades(market(ms, wide_b, wide_a), cap=False)
    modelled, _ = all_trades(market(ms, wide_b, wide_a, model=0.26))
    assert len(raw) > 0 and len(modelled) > 0 and np.allclose(modelled.spread_entry, 0.26)
    d, f = all_trades(market(ms, b, a, news=ALL))
    assert d.empty and f["signal: news block"] > 0


def test_daily_rules_block_new_risk(monkeypatch):
    ms, b, a = synthetic(hours=120)
    mk = market(ms, b, a)
    monkeypatch.setattr(e, "manage", lambda mk_, i, side, fill, stop, r, slip, floor: ("stop", i + 1, fill - side * 3.9, False))     # every trade loses 4.00
    d, f = all_trades(mk, flt=False)
    per_day = d.groupby(d.entry_ms // 86400000)
    assert (per_day.net.sum() >= -12.0).all() and per_day.size().max() <= 2
    assert f["signal: daily stop (-$7.50) reached"] + f["signal: would not fit the -$10 day limit"] > 0
    assert (d.day_net_after - d.net - d.r >= -10.0 - 1e-6).all()
