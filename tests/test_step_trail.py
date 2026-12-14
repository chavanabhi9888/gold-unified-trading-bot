"""Step trailing with support / resistance for P6, P9b and h4pb (owner, 4 Dec 2026). Pure rule and the order manager on a fake broker."""
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

from gold_unified.demo import executor as ex
from gold_unified.demo.config import load_config

ROOT = Path(r"C:\GOLD_UNIFIED")


def test_the_three_strategies_use_it():
    cfg = load_config(ROOT / "config" / "demo_execution.toml")
    assert [(cfg.strategies[n].trailing, cfg.strategies[n].trail_value) for n in ("P6", "P9b", "forward_h4pb_native")] == [("step_sr", 1.0), ("step_sr", 1.0), ("step_sr", 0.9)]
    assert cfg.strategies["forward_h4pb_native"].tp_rr == 3.0                      # 0.9R is 30% of the way to the 3R target


@pytest.mark.parametrize("d", [1, -1])
def test_steps_to_the_entry_then_one_step_behind_and_never_back(d):
    e, risk = 3600.0, 10.0
    p = lambda gain, sl, tp: ex.step_sr_plan(d, e, risk, 0.9, e + d * gain, e + d * gain, e + d * sl, e + d * tp, [], [])
    off = lambda r: (round(d * (r[0] - e), 6), round(d * (r[1] - e), 6))
    assert off(p(8.9, -10, 30)) == (-10, 30)                      # under 30%: nothing
    assert off(p(9.0, -10, 30)) == (0, 30)                        # 30%: stop to the order price
    assert off(p(18.0, 0, 30)) == (9, 30)                         # 60%
    assert off(p(27.0, 9, 30)) == (18, 30)                        # 90%, target not yet within 0.25R
    assert off(p(28.0, 18, 30)) == (18, 40)                       # near the target: it moves ahead (+1R, no level)
    assert off(p(10.0, 18, 40)) == (18, 40)                       # never back


def test_support_and_resistance_shape_the_stop_and_the_next_target():
    e, risk = 3600.0, 10.0
    sl, tp = ex.step_sr_plan(1, e, risk, 1.0, 3612.0, 3612.0, 3590.0, 3630.0, [3604.0, 3609.0], [])
    assert sl == pytest.approx(3603.0)                           # 3609 is too close to the price; 3604 - 0.1R beats the entry
    sl, tp = ex.step_sr_plan(1, e, risk, 1.0, 3628.0, 3628.0, 3610.0, 3630.0, [], [3631.0, 3645.0])
    assert sl == pytest.approx(3610.0) and tp == pytest.approx(3644.0)
    assert ex.step_sr_plan(1, e, risk, 1.0, 3604.0, 3604.0, 3590.0, 3606.0, [], []) == (3590.0, 3606.0)      # a near target never moves before the stop is at the entry


def test_turning_points_need_three_later_candles():
    rows = [dict(time=i, low=100 - (i == 5) * 5, high=110 + (i == 8) * 5) for i in range(12)]
    lows, highs = ex.step_sr_levels(rows)
    assert 95 in lows and 115 in highs
    assert 95 not in ex.step_sr_levels(rows[:8])[0]


def test_the_manager_moves_the_broker_stop(monkeypatch):
    from tests.fake_broker import FakeMT5
    m = FakeMT5()
    m.bars[("GOLD.i#", m.TIMEFRAME_H4)] = []
    pos = NS(ticket=7, sl=3590.0, tp=3630.0, symbol="GOLD.i#")
    state, done = {}, []
    led = NS(get_state=state.get, set_state=state.__setitem__)
    monkeypatch.setattr(ex, "modify_sltp", lambda mt5, cfg, led, p, sl, tp, why, ap=None: (done.append((sl, tp)), True)[1])
    t = dict(direction=1, open_price=3600.0, sl_initial=3590.0, symbol="GOLD.i#", ticket=7)
    scfg = NS(trail_value=0.9, timeframe="H4")
    m.quotes["GOLD.i#"] = (3608.0, 3608.3)
    assert ex.step_sr_trail(m, None, led, scfg, t, pos) == 0 and not done
    m.quotes["GOLD.i#"] = (3609.5, 3609.8)
    assert ex.step_sr_trail(m, None, led, scfg, t, pos) == 1 and done == [(3600.0, 3630.0)]
