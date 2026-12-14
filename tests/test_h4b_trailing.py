"""h4b trailing breakout (owner, 3 Dec 2026): signals, the order and the trailing stop / target, on a fake broker. No terminal, no real ledger."""
import calendar
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(r"C:\GOLD_UNIFIED")
sys.path.insert(0, str(ROOT / "adapters"))
import h4b_trail_live_adapter as T  # noqa: E402

from gold_unified.demo import executor as ex  # noqa: E402
from gold_unified.demo.config import config_hash, load_config  # noqa: E402
from gold_unified.demo.ledger import DemoLedger  # noqa: E402
from gold_unified.demo.signals import from_native  # noqa: E402
from gold_unified.newscal import NewsCalendar  # noqa: E402
from tests.fake_broker import FakeMT5  # noqa: E402
from tests.test_demo_exec import NOW  # noqa: E402
from tests.test_native_demo import TOML_N, h4b_sig  # noqa: E402


def candles(breaks: dict):
    """2 Dec 2026 server time (UTC+2). London range candles are 09:00-10:00 server = 07:00-08:00 UTC."""
    t = pd.date_range("2026-12-02 02:00", "2026-12-02 12:00", freq="5min")
    d = pd.DataFrame(dict(time=t, open=100.0, high=101.0, low=99.0, close=100.0, tick_volume=100, spread=26))
    for at, close in breaks.items():
        i = d.index[d.time == pd.Timestamp(at)][0]
        d.loc[i, ["close", "high", "low"]] = [close, max(close, 101.0), min(close, 99.0)]
    return d


def test_the_first_close_outside_the_range_is_a_signal_once_per_direction_without_other_filters():
    d = candles({"2026-12-02 10:30": 102.0, "2026-12-02 10:40": 103.0, "2026-12-02 11:00": 97.0})
    all_of_them = T.candidates(d, len(d))
    assert [(c["bar_time"][11:16], c["side"], c["session"]) for c in all_of_them] == [("10:30", 1, "london"), ("11:00", -1, "london")]
    assert all(c["sl_dist"] == pytest.approx(2 * c["atr"]) and c["variant"] == "trail" and c["range_high"] == 101.0 for c in all_of_them)
    upto = d[d.time <= pd.Timestamp("2026-12-02 10:40")]
    assert T.candidates(upto, 2) == []                                       # 10:40 is not the first break: nothing new
    assert len(T.candidates(d[d.time <= pd.Timestamp("2026-12-02 10:30")], 1)) == 1


def test_a_trail_candidate_becomes_a_signal_with_its_own_version():
    cfg = load_config(ROOT / "config" / "demo_execution.toml")
    s = cfg.strategies["forward_h4b_native"]
    assert s.variant == "trailing_breakout" and s.trailing == "breakout_trail" and s.cost_ratio_max == 0 and s.time_stop_bars == 0 and s.max_hold_bars == 96
    c = T.candidates(candles({"2026-12-02 10:30": 102.0}), 20)[0] if False else T.candidates(candles({"2026-12-02 10:30": 102.0}), 200)[0]
    sig = from_native(cfg, "forward_h4b_native", c, NewsCalendar(ROOT / "data" / "calendar"))
    assert sig.version == "H4b-trail" and sig.sl == pytest.approx(102.0 - c["sl_dist"]) and sig.sl_dist == pytest.approx(c["sl_dist"]) and "no other filter" in sig.reason


@pytest.fixture
def env(tmp_path):
    cfgp = tmp_path / "demo.toml"
    text = TOML_N.format(kill=(tmp_path / "KILL").as_posix()).replace('trailing = "none"\nmax_signal_age_min = 10\nallow_concurrent = true\nsource = "native_h4b"',
                                                                      'trailing = "breakout_trail"\ntrail_value = 1.0\nsl_from_fill = true\nvariant = "trailing_breakout"\nmax_signal_age_min = 10\nallow_concurrent = true\nsource = "native_h4b"')
    cfgp.write_text(text, encoding="utf-8")
    appr = tmp_path / "A.txt"
    appr.write_text(f"I APPROVE DEMO ORDER TRADING\nCONFIG SHA256: {config_hash(cfgp)}\nACCOUNT: 100000001\nNO LIVE TRADING\n", encoding="utf-8")
    return dict(cfg=load_config(cfgp), appr=appr, led=DemoLedger(tmp_path / "d.db"), mt5=FakeMT5())


@pytest.mark.parametrize("side", [1, -1])
def test_stop_and_target_trail_after_one_r_and_never_move_back(env, side):
    m = env["mt5"]
    s = h4b_sig("t1", side, entry=3600.30 if side > 0 else 3600.00, dist=5.0)
    s = type(s)(**{**s.__dict__, "sl_dist": 5.0})
    r = ex.process_signal(m, env["cfg"], env["led"], s, now_utc=NOW, approval_path=env["appr"])
    assert r["order_ok"], r
    pos = m.positions_get()[0]
    entry, first_tp = pos.price_open, pos.tp
    assert side * (entry - pos.sl) == pytest.approx(5.0) and side * (first_tp - entry) == pytest.approx(15.0)
    start = int(pos.time) // 300 * 300

    def bars(gain):          # one closed candle whose best price is `gain` in the trade's favour
        hi, lo = (entry + gain, entry) if side > 0 else (entry, entry - gain - 0.30)
        m.bars[("GOLD.i#", m.TIMEFRAME_M5)] = [dict(time=start, high=hi, low=lo, close=entry + side * gain)]
        m.quotes["GOLD.i#"] = (entry + side * gain - 0.30, entry + side * gain)

    run = lambda: ex.manage_trailing(m, env["cfg"], env["led"], None, env["appr"])
    bars(4.9)
    assert run() == 0 and side * (entry - m.positions_get()[0].sl) == pytest.approx(5.0)      # under +1R nothing moves
    bars(8.0)
    m.quotes["GOLD.i#"] = (entry + side * 7.0 - 0.15, entry + side * 7.0 + 0.15)
    assert run() == 1
    p = m.positions_get()[0]
    assert side * (p.sl - entry) == pytest.approx(3.0, abs=0.31) and side * (p.tp - entry) == pytest.approx(18.0, abs=0.31)
    sl_now = p.sl
    bars(6.0)
    assert run() == 0 and m.positions_get()[0].sl == sl_now                                    # never back
