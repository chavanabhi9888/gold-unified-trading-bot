"""SR_M15 "Level bounce 15m": the owner's levels, entry candle, stop past the sweep area and the 50 / 70 / 90 % trail."""
import numpy as np
import pandas as pd
import pytest

import ma_demo
from ma_demo import bounce
from gold_unified.demo.config import load_config
from tests.test_ma_scalp import env  # noqa: F401  (fixture: temporary config, approval, ledger, fake broker)

LV = [3753.0, 3766.0, 3786.0, 3795.0]


def candles(last, n=40, base=3774.0):
    rows = [[base, base + 2, base - 2, base]] * (n - 1) + [list(last)]
    d = pd.DataFrame(rows, columns=["open", "high", "low", "close"])
    d.insert(0, "time", pd.date_range("2026-12-08 00:00", periods=n, freq="15min"))
    return d


def test_green_candle_at_support_buys_with_the_stop_past_the_sweep():
    x = bounce.setup(candles((3767.0, 3770.5, 3763.5, 3769.0)), LV, 0.26)
    assert x["signal"] and x["side"] == 1 and (x["support"], x["resistance"]) == (3766.0, 3786.0)
    assert x["kind"] == "bounce" and x["sl"] <= 3766.0 - 5.0 and x["entry"] - x["sl"] <= bounce.MAX_STOP + 0.01
    assert 3793.0 < x["tp"] < 3795.0 and x["trail"] == "bounce2:3785.0"                          # second level; first one remembered


def test_red_candle_at_resistance_sells():
    x = bounce.setup(candles((3784.5, 3787.5, 3779.0, 3780.0), base=3778.0), LV, 0.26)
    assert x["signal"] and x["side"] == -1 and x["sl"] == pytest.approx(x["entry"] + bounce.MAX_STOP, abs=0.01) and x["trail"] == "bounce2:3767.26" and 3753.0 < x["tp"] < 3755.0


@pytest.mark.parametrize("last, why", [
    ((3772.0, 3776.0, 3770.0, 3775.0), "did not reach"),                    # green, far from the support
    ((3770.0, 3771.0, 3765.0, 3767.0), "red candle did not reach"),         # red at the support is not a BUY
    ((3774.0, 3778.0, 3765.0, 3777.0), "too near"),                         # closed so high that the target is nearer than the stop
])
def test_no_trade(last, why):
    x = bounce.setup(candles(last), LV, 0.26)
    assert not x["signal"] and why in x["why"], x["why"]


def test_waits_without_levels_or_without_a_target():
    c = candles((3767.0, 3770.5, 3763.5, 3769.0))
    assert "no levels typed" in bounce.setup(c, [], 0.26)["why"]
    assert "no resistance to aim at" in bounce.setup(c, [3766.0], 0.26)["why"]


def test_trail_steps():
    f = bounce.lock_part
    assert f(0.49) is None and f(0.5) == 0.0 and f(0.69) == 0.0
    assert f(0.7) == pytest.approx(0.5) and f(0.8) == pytest.approx(0.6) and f(0.9) == pytest.approx(0.7) and f(1.5) == pytest.approx(0.7)


def test_m15_candles_are_only_closed_ones():
    m5 = pd.DataFrame(dict(time=pd.date_range("2026-12-08 10:00", periods=5, freq="5min"), open=1.0, high=2.0, low=0.5, close=1.5))
    d = bounce.m15_of(m5, pd.Timestamp("2026-12-08 10:25"))
    assert list(d.time) == [pd.Timestamp("2026-12-08 10:00")]


def test_configured_and_locked():
    c = load_config(ma_demo.CONFIG)
    assert c.strategies["SR_M15"].enabled and c.strategies["SR_M15"].magic == 27110404
    assert c.raw["rule"]["max_trades_per_day"]["SR_M15"] == 4 and "ma_demo/bounce.py" in ma_demo.LOCKED_FILES


def three(before, brk, conf, n=40, base=3774.0):
    d = candles(conf, n=n, base=base)
    d.loc[n - 3, ["open", "high", "low", "close"]] = before
    d.loc[n - 2, ["open", "high", "low", "close"]] = brk
    return d


def test_breakout_needs_a_confirmation_candle():
    d = three((3782.0, 3785.0, 3781.0, 3784.0), (3784.0, 3789.0, 3783.0, 3788.0), (3788.0, 3791.0, 3786.5, 3790.0), base=3780.0)
    x = bounce.setup(d, LV, 0.26)
    assert x["signal"] and x["kind"] == "breakout" and x["side"] == 1 and x["level"] == 3786.0 and x["sl"] <= 3781.0
    assert x["tp"] - x["entry"] == pytest.approx(10 * (x["entry"] - x["sl"]), abs=0.05)
    assert not bounce.setup(d.iloc[:-1], LV, 0.26)["signal"] or bounce.setup(d.iloc[:-1], LV, 0.26)["kind"] != "breakout"       # the break candle alone is not enough
    weak = three((3782.0, 3785.0, 3781.0, 3784.0), (3784.0, 3789.0, 3783.0, 3788.0), (3786.5, 3788.0, 3786.0, 3787.0), base=3780.0)   # green but closes under the break candle
    assert bounce.setup(weak, LV, 0.26).get("kind") != "breakout"


def test_breakout_down_through_support_sells():
    d = three((3770.0, 3771.0, 3767.0, 3768.0), (3768.0, 3769.0, 3762.0, 3763.0), (3763.0, 3764.0, 3760.0, 3761.0), base=3772.0)
    x = bounce.setup(d, LV, 0.26)
    assert x["signal"] and x["kind"] == "breakout" and x["side"] == -1 and x["level"] == 3766.0 and x["sl"] >= 3771.0


def test_the_stop_goes_past_the_false_breaks():
    d = candles((3767.0, 3770.5, 3765.5, 3769.0), n=60, base=3772.0)
    d.loc[20, ["open", "high", "low", "close"]] = [3770.0, 3771.0, 3757.0, 3764.0]        # broke the 3766 support to 3757 ...
    d.loc[21, ["open", "high", "low", "close"]] = [3764.0, 3772.0, 3761.0, 3771.0]        # ... and came back
    assert bounce.sweep_depth(d, 3766.0, 1) == pytest.approx(9.0)
    x = bounce.setup(d, LV, 0.26)
    assert x["signal"] and x["entry"] - x["sl"] == pytest.approx(bounce.MAX_STOP, abs=0.01)           # the owner's cap wins over the deep sweep
    d.loc[21, ["close", "low"]] = [3740.0, 3738.0]                                          # a real break (stays under): not counted
    for k in range(22, 27):
        d.loc[k, ["open", "high", "low", "close"]] = [3741.0, 3743.0, 3739.0, 3741.0]
    assert bounce.sweep_depth(d.iloc[:27], 3766.0, 1) == 0.0


def test_a_failed_breakout_trades_back_to_the_next_level():
    d = candles((3793.9, 3794.8, 3773.4, 3777.3), base=3780.0)
    for k in (37, 38):
        d.loc[k, ["open", "high", "low", "close"]] = [3788.0, 3795.0, 3787.0, 3793.0]
    x = bounce.setup(d, LV, 0.26)
    assert x["signal"] and x["kind"] == "failed" and x["side"] == -1 and 3766.0 < x["tp"] < 3768.0 and x["sl"] - x["entry"] <= bounce.MAX_STOP + 0.01


def test_bounce_with_two_targets_moves_to_entry_at_the_first():
    c = lambda rows: pd.DataFrame(rows, columns=["high", "low", "close"])
    assert bounce.new_stop("bounce2:112.0", 1, 100.0, 90.0, 132.0, c([[111, 99, 105]])) is None
    assert bounce.new_stop("bounce2:112.0", 1, 100.0, 90.0, 132.0, c([[130, 99, 105]])) == 100.0
    assert bounce.new_stop("bounce2:88.0", -1, 100.0, 110.0, 68.0, c([[101, 87, 95]])) == 100.0


def test_no_trade_at_a_level_that_is_going_sideways():
    d = candles((3767.0, 3770.5, 3763.5, 3769.0))
    assert bounce.setup(d, LV, 0.26)["signal"]
    for k in range(30, 35):
        d.loc[k, ["open", "high", "low", "close"]] = [3768.0, 3770.0, 3764.0, 3767.0]
    x = bounce.setup(d, LV, 0.26)
    assert not x["signal"] and "sideways at 3766.00" in x["why"]


def test_new_stop_on_closed_candles():
    c = lambda rows: pd.DataFrame(rows, columns=["high", "low", "close"])
    f = bounce.new_stop
    assert f("bounce", 1, 100.0, 90.0, 120.0, c([[109, 99, 105]])) is None
    assert f("bounce", 1, 100.0, 90.0, 120.0, c([[111, 99, 105]])) == pytest.approx(100.0)
    assert f("bounce", 1, 100.0, 90.0, 120.0, c([[114.4, 99, 105]])) == pytest.approx(110.4)
    assert f("bounce", -1, 100.0, 110.0, 80.0, c([[101, 86, 95]])) == pytest.approx(90.0)
    assert f("breakout", 1, 100.0, 90.0, 200.0, c([[115, 99, 108]])) is None                       # no candle CLOSED 1R in profit
    assert f("breakout", 1, 100.0, 90.0, 200.0, c([[112, 99, 111], [118, 108, 117], [121, 114, 119], [125, 117, 124]])) == pytest.approx(107.0)
    assert f("breakout", -1, 100.0, 110.0, 0.0, c([[101, 88, 89], [92, 84, 85]])) == pytest.approx(100.0)


@pytest.mark.parametrize("side", [1, -1])
def test_manage_uses_closed_15m_candles_only(env, side):
    import calendar
    from datetime import datetime
    import numpy as np
    from tests import test_ma_scalp as T
    m = env["mt5"]
    from gold_unified.demo.executor import process_signal
    from gold_unified.demo.model import DemoSignal
    bid, ask = m.quotes[T.GOLD]
    entry = ask if side > 0 else bid
    s = DemoSignal(signal_id=f"b{side}", strategy="SR_M15", version="SR-M15-v1.0", market="GOLD", symbol=T.GOLD, direction=side, bar_time="2026-12-02 13:45:00", timeframe="M15",
                   signal_time_utc=T.NOW.isoformat(), entry_ref=entry, sl=round(entry - side * 8, 2), tp=round(entry + side * 20, 2), news_class="VALID", group="GOLD", reason="t",
                   source="test", payload=dict(atr=3.0), ref_close=None)
    r = process_signal(m, env["cfg"], env["led"], s, now_utc=T.NOW, approval_path=env["appr"])
    assert r["order_ok"], r
    pos = m.positions_get()[0]
    way = side * (pos.tp - pos.price_open)
    sl = lambda: side * (m.positions_get()[0].sl - pos.price_open) / way
    quote = lambda part: (pos.price_open + part * way, pos.price_open + part * way + 0.26) if side > 0 else (pos.price_open - part * way - 0.26, pos.price_open - part * way)
    first = sl()
    m.quotes[T.GOLD] = quote(0.8)                                                       # the price alone moves nothing
    T.g.manage_lock(m, env["cfg"], env["led"], env["appr"])
    assert sl() == pytest.approx(first)
    bar = np.zeros(1, dtype=[("time", "i8"), ("open", "f8"), ("high", "f8"), ("low", "f8"), ("close", "f8"), ("tick_volume", "i8")])
    far = pos.price_open + side * 0.8 * way
    bar[0] = (int(pos.time) // 900 * 900, pos.price_open, max(far, pos.price_open), min(far, pos.price_open), far, 1)
    m.bars[(T.GOLD, m.TIMEFRAME_M15)] = bar
    T.g.manage_lock(m, env["cfg"], env["led"], env["appr"])
    assert sl() == pytest.approx(0.6, abs=0.02)


def test_the_tick_makes_one_signal_from_a_bounce(env, tmp_path, monkeypatch):
    import json
    from datetime import datetime, timezone
    from ma_demo import sr, tick as g
    f = tmp_path / "lv.json"
    f.write_text(json.dumps(dict(saved_utc="2026-12-08T00:00:00+00:00", levels=LV)))
    monkeypatch.setattr(sr, "MANUAL_LEVELS", f)
    d = candles((3767.0, 3770.5, 3763.5, 3769.0), n=40)
    m5 = pd.concat([pd.DataFrame(dict(time=d.time + pd.Timedelta(minutes=5 * k), open=d.open if k == 0 else d.close, high=d.high, low=d.low, close=d.close)) for k in range(3)]).sort_values("time").reset_index(drop=True)
    m5["volume"] = 1
    last_open = d.time.iat[-1].to_pydatetime()
    now = g.to_utc(last_open + pd.Timedelta(minutes=15, seconds=20).to_pytimedelta())
    scfg = env["cfg"].strategies["SR_M15"]
    signals, mark, decisions, judged = g._evaluate_one("SR_M15", scfg, dict(M5=m5, M1=m5), env["cfg"], env["led"], now)
    assert judged and len(signals) == 1 and signals[0].direction == 1 and signals[0].timeframe == "M15" and signals[0].sl <= 3761.0 and mark["SR_M15"] == str(last_open)
    env["led"].set_state("last_bar:SR_M15", mark["SR_M15"])
    assert g._evaluate_one("SR_M15", scfg, dict(M5=m5, M1=m5), env["cfg"], env["led"], now)[0] == []


@pytest.mark.parametrize("side", [1, -1])
def test_weak_candle_beyond_a_passed_level_pulls_the_stop_behind_it(side):
    p = lambda v: 3766.0 + side * (v - 3766.0)
    rows = [[p(3760), p(3764), p(3756), p(3760)]] * 20 + [[p(3760), p(3770), p(3759), p(3769)], [p(3768.8), p(3770.7), p(3767.5), p(3768.7)]]
    d = pd.DataFrame(rows, columns=["open", "high", "low", "close"])
    if side < 0:
        d[["high", "low"]] = d[["low", "high"]].to_numpy()
    d.insert(0, "time", [900 * k for k in range(len(d))])
    entry, opened = p(3755.8), 900 * 20 + 5
    assert bounce.weak_stop(side, entry, LV, d, opened) == pytest.approx(3766.0 - side * 2.0)
    assert bounce.weak_stop(side, entry, LV, d.iloc[:-1], opened) is None              # the strong candle alone changes nothing
    assert bounce.weak_stop(side, p(3767.0), LV, d, opened) is None                    # the level is not beyond the entry


def test_half_lock_function():
    f = bounce.half_lock
    assert f(1, 100.0, None, 90.0) is None and f(1, 100.0, 109.9, 90.0) is None                     # under +10: nothing
    assert f(1, 100.0, 110.0, 90.0) == pytest.approx(105.0) and f(1, 100.0, 132.6, 100.0) == pytest.approx(116.3)
    assert f(1, 100.0, 120.0, 112.0) is None                                                         # never loosens
    assert f(-1, 100.0, 78.1, 110.0) == pytest.approx(89.05) and f(-1, 100.0, 95.0, 110.0) is None


def test_a_failed_breakout_far_from_its_level_is_still_traded():
    d = candles((3793.9, 3794.8, 3773.4, 3777.3), base=3780.0)                                       # back below 3786 by 8.7: traded (owner, 11 Dec 2026: no distance limit)
    for k in (37, 38):
        d.loc[k, ["open", "high", "low", "close"]] = [3788.0, 3795.0, 3787.0, 3793.0]
    assert bounce.failed(d, LV, 0.26, 3.0)["kind"] == "failed"
    far = d.copy()
    far.loc[39, ["open", "high", "low", "close"]] = [3793.9, 3794.8, 3772.0, 3774.5]                   # 11.5 below 3786: traded too
    assert bounce.failed(far, LV, 0.26, 3.0)["kind"] == "failed"


@pytest.mark.parametrize("side", [1, -1])
def test_manage_half_lock_uses_the_best_live_price(env, side):
    import numpy as np
    from tests import test_ma_scalp as T
    from gold_unified.demo.executor import process_signal
    from gold_unified.demo.model import DemoSignal
    m = env["mt5"]
    bid, ask = m.quotes[T.GOLD]
    entry = ask if side > 0 else bid
    s = DemoSignal(signal_id=f"h{side}", strategy="SR_M15", version="SR-M15-v1.0", market="GOLD", symbol=T.GOLD, direction=side, bar_time="2026-12-02 13:45:00", timeframe="M15",
                   signal_time_utc=T.NOW.isoformat(), entry_ref=entry, sl=round(entry - side * 8, 2), tp=round(entry + side * 60, 2), news_class="VALID", group="GOLD", reason="t",
                   source="test", payload=dict(atr=3.0), ref_close=None)
    env["led"].set_state("sr_kind:h%d" % side, "bounce2:%.2f" % (entry + side * 40))
    assert process_signal(m, env["cfg"], env["led"], s, now_utc=T.NOW, approval_path=env["appr"])["order_ok"]
    pos = m.positions_get()[0]
    gain = lambda: side * (m.positions_get()[0].sl - pos.price_open)
    bar = np.zeros(1, dtype=[("time", "i8"), ("open", "f8"), ("high", "f8"), ("low", "f8"), ("close", "f8"), ("tick_volume", "i8")])
    bar[0] = (int(pos.time) // 900 * 900, pos.price_open, pos.price_open + 1, pos.price_open - 1, pos.price_open, 1)
    m.bars[(T.GOLD, m.TIMEFRAME_M15)] = bar
    at = lambda g: (pos.price_open + side * g - (0.26 if side < 0 else 0), pos.price_open + side * g + (0.26 if side > 0 else 0))
    m.quotes[T.GOLD] = at(9.0)
    T.g.manage_lock(m, env["cfg"], env["led"], env["appr"])
    assert gain() == pytest.approx(-8.0, abs=0.3)                                                     # under +10: unchanged
    m.quotes[T.GOLD] = at(16.0)
    T.g.manage_lock(m, env["cfg"], env["led"], env["appr"])
    assert gain() == pytest.approx(8.0, abs=0.3)                                                      # best +16: stop +8
    m.quotes[T.GOLD] = at(11.0)
    T.g.manage_lock(m, env["cfg"], env["led"], env["appr"])
    assert gain() == pytest.approx(8.0, abs=0.3) and m.positions_get()                                # never back
    assert env["led"].rows("SELECT COUNT(*) AS n FROM modifications WHERE reason LIKE 'SR_M15 half-profit lock%'")[0]["n"] == 1
