"""Shadow-ledger support for the native forward_h4b / forward_h4pb: replay of the frozen order rules on synthetic candles, signal intake and settlement through a real (temporary) ledger."""
from pathlib import Path

import pandas as pd

from gold_unified.native_shadow import AllowConcurrent, candidates_from_result, replay, settle
from gold_unified.newscal import NewsCalendar
from gold_unified.shadow_engine import process_candidates
from gold_unified.store import Ledger

ROOT = Path(r"C:\GOLD_UNIFIED")
H4B, H4PB = "forward_h4b_native", "forward_h4pb_native"


def frame(start, step_min, rows, spread=20):
    t = pd.Timestamp(start)
    return pd.DataFrame([dict(time=t + pd.Timedelta(minutes=step_min * i), open=o, high=h, low=lo, close=c, spread=spread) for i, (o, h, lo, c) in enumerate(rows)])


def flat(px, n=1, rng=0.2):
    return [(px, px + rng, px - rng, px)] * n


SIG = "2026-11-25 09:00:00"        # M5 signal candle; the entry candle opens 09:05
# forward_h4b_native fills at open + spread + 0.10 (BUY): spread 20 points = 0.20, so a BUY at open 100.00 fills at 100.30 and a stop at 98.00 is 2.30 away (R = 1)


def test_h4b_buy_hits_the_3r_target_in_the_frozen_price_model():
    c = frame("2026-11-25 09:05", 5, [(100, 100.5, 99.5, 100.2), (100.2, 103, 100, 102.5), (102.5, 107.3, 102, 107)])
    r = replay(H4B, 1, SIG, 98.0, None, c)
    assert r.state == "closed" and r.rule == "target" and abs(r.entry_fill - 100.30) < 1e-9 and abs(r.exit_fill - (100.30 + 3 * 2.30)) < 1e-9
    assert abs(r.r_net - 3.0) < 1e-9 and r.bars_held == 3                      # costs are inside the fill and the risk, the target is a clean 3R


def test_h4b_sell_fills_below_the_open_and_the_stop_is_one_spread_closer():
    c = frame("2026-11-25 09:05", 5, [(100, 100.5, 99.5, 100), (100, 100.2, 91.0, 92)])
    r = replay(H4B, -1, SIG, 102.0, None, c)
    assert abs(r.entry_fill - 99.70) < 1e-9                                      # open - 0.20 - 0.10
    risk = (102.0 - 0.20) - 99.70                                                 # stop - spread - fill = 2.10
    assert r.rule == "target" and abs(r.exit_fill - (99.70 - 3 * risk)) < 1e-9 and abs(r.r_net - 3.0) < 1e-9


def test_stop_exit_pays_the_stop_slippage_and_wins_over_a_target_in_the_same_candle():
    r = replay(H4B, 1, SIG, 98.0, None, frame("2026-11-25 09:05", 5, [(100, 109, 97, 100)]))
    assert r.rule == "stop" and abs(r.exit_fill - 97.90) < 1e-9 and abs(r.r_net - (-(2.30 + 0.10) / 2.30)) < 1e-9


def test_h4b_time_stop_uses_one_r_from_the_effective_fill():
    # risk 2.30: +1R is a high of 102.60. A high of 102.5 never reaches it, 102.7 does.
    never = replay(H4B, 1, SIG, 98.0, None, frame("2026-11-25 09:05", 5, [(100, 102.5, 99.8, 100)] + flat(100, 13, 0.5)))
    assert never.rule == "TIME" and never.bars_held == 12 and abs(never.r_net - (100 - 100.30) / 2.30) < 1e-9
    reached = replay(H4B, 1, SIG, 98.0, None, frame("2026-11-25 09:05", 5, [(100, 102.7, 99.8, 100)] + flat(100, 13, 0.5)))
    assert reached.state == "open" and reached.bars_held == 14
    long = replay(H4B, 1, SIG, 98.0, None, frame("2026-11-25 09:05", 5, [(100, 102.7, 99.8, 100)] + flat(100, 95, 0.5)))
    assert long.rule == "MAXHOLD" and long.bars_held == 96


def test_h4b_rollover_and_the_entry_block():
    r = replay(H4B, 1, "2026-11-25 23:00:00", 98.0, None, frame("2026-11-25 23:05", 5, flat(100, 12, 0.5)))
    assert r.rule == "ROLLOVER" and r.bars_held == 10                             # the candle opening 23:50 closes 23:55
    blocked = replay(H4B, 1, "2026-11-25 23:25:00", 98.0, None, frame("2026-11-25 23:30", 5, flat(100, 3, 0.5)))
    assert blocked.state == "rejected" and "rollover" in blocked.rule              # the entry candle closes 23:35: inside the last 30 minutes
    gap = frame("2026-11-25 10:05", 5, flat(100, 2, 0.5))
    gap = pd.concat([gap, frame("2026-11-25 12:00", 5, flat(100, 2, 0.5))], ignore_index=True)       # a 1h45 hole after the second candle: a market break
    assert replay(H4B, 1, "2026-11-25 10:00:00", 98.0, None, gap).rule == "ROLLOVER"


def test_h4b_cost_filter_uses_the_entry_candle_spread():
    ok = replay(H4B, 1, SIG, 98.0, None, frame("2026-11-25 09:05", 5, flat(100, 2), spread=20), signal_close=100.0)        # (0.20 + 0.20) / 2.0 = 20%: above 15%
    assert ok.state == "rejected" and "cost filter" in ok.rule
    fine = replay(H4B, 1, SIG, 90.0, None, frame("2026-11-25 09:05", 5, flat(100, 2), spread=20), signal_close=100.0)       # 0.40 / 10 = 4%
    assert fine.state != "rejected"


def test_h4pb_follows_the_frozen_research_engine():
    sig_bar = "2026-11-24 12:00:00"
    # BUY fills at open + spread (0.20): 100.20; R = 3.0 from the fill; the target is 3R above the fill
    c = frame("2026-11-24 16:00", 240, [(100, 101, 99, 100)] + [(100, 101, 99.5, 100.5)] * 29)
    r = replay(H4PB, 1, sig_bar, None, 3.0, c)
    assert r.rule == "TIME30" and r.bars_held == 30 and abs(r.entry_fill - 100.20) < 1e-9 and abs(r.r_net - (100.5 - 100.20) / 3.0) < 1e-9
    r2 = replay(H4PB, 1, sig_bar, None, 3.0, frame("2026-11-24 16:00", 240, [(100, 100.5, 99.5, 100), (100, 109.5, 100, 109)]))
    assert r2.rule == "target" and abs(r2.r_net - 3.0) < 1e-9 and abs(r2.exit_fill - (100.20 + 9)) < 1e-9
    r3 = replay(H4PB, 1, sig_bar, None, 3.0, frame("2026-11-24 16:00", 240, [(100, 110, 96, 100)]))
    assert r3.rule == "stop" and abs(r3.r_net + 1.0) < 1e-9                             # no stop slippage in this engine


def test_pending_missing_and_open_states():
    assert replay(H4B, 1, SIG, 98.0, None, frame("2026-11-25 08:00", 5, flat(100, 3))).state == "pending"
    assert replay(H4B, 1, SIG, 98.0, None, frame("2026-11-25 10:00", 5, flat(100, 3))).state == "missing"
    r = replay(H4B, 1, SIG, 98.0, None, frame("2026-11-25 09:05", 5, [(100, 100.3, 99.9, 100.2), (100.2, 101.2, 100.1, 101.0)]))
    assert r.state == "open" and abs(r.unrealised_r - (101.0 - 100.30) / 2.30) < 1e-9


RAW = Path(r"C:\Users\user\OneDrive\Desktop\gold_edge_scanner\data\raw")


def test_h4b_replay_reproduces_every_trade_of_the_frozen_engine():
    """tests/data/h4b_frozen_trades.csv: the 258 trades scalp_system.backtest.engine takes (mode B, 15% cost filter) with its R and exit reason."""
    ref = pd.read_csv(ROOT / "tests" / "data" / "h4b_frozen_trades.csv")
    m5 = pd.read_csv(RAW / "M5.csv.gz", parse_dates=["time"]).sort_values("time").reset_index(drop=True)
    pos = {t: i for i, t in enumerate(m5["time"])}
    names = {"SL": "stop", "TP": "target", "TIME": "TIME", "ROLLOVER": "ROLLOVER", "MAXHOLD": "MAXHOLD"}
    for r in ref.itertuples():
        i = pos[pd.Timestamp(r.signal_time)]
        x = replay(H4B, int(r.side), r.signal_time, r.sl, None, m5.iloc[max(0, i - 50): i + 200].reset_index(drop=True), 0.01, r.close, r.atr)
        assert x.state == "closed" and abs(x.r_net - r.R) < 1e-9 and x.rule == names[r.exit_reason] and x.bars_held == r.bars_held, (r.signal_time, x, r.R)
    assert len(ref) == 258 and abs(ref["R"].mean() - 0.0543) < 5e-4          # the frozen reference: dev +0.045R, lockbox +0.058R


def test_h4pb_replay_reproduces_the_frozen_research_engine():
    ref = pd.read_csv(ROOT / "tests" / "data" / "h4pb_frozen_outcomes.csv")
    h4 = pd.read_csv(RAW / "H4.csv.gz", parse_dates=["time"]).sort_values("time").reset_index(drop=True)
    pos = {t: i for i, t in enumerate(h4["time"])}
    n = 0
    for r in ref.itertuples():
        i = pos[pd.Timestamp(r.bar_time)]
        x = replay(H4PB, int(r.side), r.bar_time, None, r.sl_dist, h4.iloc[: i + 40])
        if x.state == "closed":
            assert abs(x.r_net - r.R) < 1e-9, (r.bar_time, x, r.R)
            n += 1
    assert n >= 970


def _res(strategy, **kw):
    if strategy == H4B:
        c = dict(bar_time=SIG, bar_close="2026-11-25 09:05:00", side=1, sl=95.0, close=100.0, atr=1.0, bar_spread=20.0, session="London", range_low=98.0, range_high=99.5, reason="x")
    else:
        c = dict(bar_time="2026-11-24 12:00:00", bar_close="2026-11-24 16:00:00", side=1, sl_dist=3.0, close=100.0, atr=2.0)
    c.update(kw)
    return dict(candidates=[c])


def test_candidates_map_to_engine_candidates():
    (b, _), = candidates_from_result(H4B, _res(H4B))
    assert (b.strategy, b.version, b.direction, b.stop, b.entry_ref) == (H4B, "H4b-native", 1, 95.0, 100.0) and str(b.entry_server) == "2026-11-25 09:05:00"
    (p, _), = candidates_from_result(H4PB, _res(H4PB))
    assert (p.strategy, p.stop, p.version) == (H4PB, 97.0, "H4PB-native") and str(p.entry_server) == "2026-11-24 16:00:00"


def test_end_to_end_signal_intake_and_settlement(tmp_path):
    led = Ledger(tmp_path / "l.db")
    cal = NewsCalendar(r"C:\GOLD_UNIFIED\data\calendar")
    cands = [c for c, _ in candidates_from_result(H4B, _res(H4B))] + [c for c, _ in candidates_from_result(H4B, _res(H4B, bar_time="2026-11-25 09:10:00", bar_close="2026-11-25 09:15:00"))]
    o = process_candidates(AllowConcurrent(led), cands, 10_000.0, 0.5, cal)
    assert len(o.new) == 2 and not o.in_position                                  # concurrent signals are both tracked
    assert {r["strategy"] for r in led.all_signals()} == {H4B}
    candles = frame("2026-11-25 09:05", 5, [(100, 100.5, 99.5, 100.2), (100.2, 117.0, 100, 116)])
    res = settle(led, fetch=lambda tf, n: (candles, 0.01))
    assert res["closed"] >= 1
    rows = led.shadow_results()
    assert len(rows) == 1 and res["pending"] == 1                                    # the 09:10 signal's entry candle (09:15) is not in the data yet
    first = rows[0]
    assert abs(first["r_net"] - 3.0) < 1e-9 and abs(first["entry_fill"] - 100.30) < 1e-9
    assert led.get_signal(first["signal_id"])["status"] == "closed"


def test_a_signal_that_can_never_be_settled_is_marked_once_and_not_warned_about_forever(tmp_path):
    led = Ledger(tmp_path / "l.db")
    cal = NewsCalendar(r"C:\GOLD_UNIFIED\data\calendar")
    cands = [c for c, _ in candidates_from_result(H4B, _res(H4B))]
    process_candidates(AllowConcurrent(led), cands, 10_000.0, 0.5, cal)
    late = frame("2026-12-01 09:05", 5, flat(100, 3))                        # the data starts long after the signal's entry candle
    assert settle(led, fetch=lambda tf, n: (late, 0.01))["missing"] == 1
    assert settle(led, fetch=lambda tf, n: (late, 0.01))["missing"] == 0     # the second run finds nothing to warn about
    row = led.all_signals()[0]
    assert row["status"] == "blocked" and row["signal_class"] == "UNSETTLED" and "could not be settled" in row["block_reason"]
    assert len([e for e in led.db.execute("SELECT 1 FROM run_events WHERE step='settle_native' AND level='WARN'").fetchall()]) == 1
