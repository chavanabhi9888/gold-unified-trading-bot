"""Priority 2 and 4: news classes are separated; caps count every ACCEPTED shadow position from the ledger across reruns and restarts."""
import pandas as pd
import pytest

from gold_unified.newscal import NewsCalendar
from gold_unified.shadow_engine import Candidate, process_candidates, stats_table
from gold_unified.store import Ledger

CAL = NewsCalendar(r"C:\GOLD_UNIFIED\data\calendar")


def cand(strategy, market, group="G", bar="2026-12-01 00:00", entry="2026-12-02 00:00", direction=1, per_lot=100.0):
    return Candidate(strategy, "v1", market, group, direction, bar, pd.Timestamp(entry), 100.0, 98.0, per_lot, 0.01, 0.01, 50.0)


def test_news_classes_are_separated(tmp_path):
    led = Ledger(tmp_path / "a.db")
    out = process_candidates(led, [
        cand("module_b", "A", entry="2026-12-02 00:00"),                  # server 00:00 = 17:00 ET: VALID (ISM time-of-day cannot reach it)
        cand("module_b", "B", entry="2026-12-04 15:35"),                  # server 15:35 = 08:35 ET on NFP day: BLACKOUT
        cand("S4", "C", entry="2026-12-01 16:45"),                        # server 16:45 = 09:45 ET: inside ISM time-of-day window (09:30-10:30), ISM dates unpublished: PARTIAL
        cand("S4", "D", entry="2028-03-01 20:00"),                        # server 20:00 = 13:00 ET, beyond FOMC coverage: UNVERIFIED
    ], 10_000, 0.5, CAL)
    cls = {m: c for _, m, c, _ in out.new}
    assert cls == {"A": "VALID", "C": "NEWS_PARTIAL", "D": "NEWS_UNVERIFIED"}
    assert [b[1] for b in out.blocked] == ["B"]
    rows = {r["market"]: r for r in led.all_signals()}
    assert rows["B"]["status"] == "blocked" and rows["B"]["signal_class"] == "BLOCKED_NEWS" and rows["A"]["status"] == "shadow"
    assert led.open_exists("module_b", "B") is False             # blocked signals never count as positions


def test_caps_count_all_strategies_and_survive_restart(tmp_path, monkeypatch):
    monkeypatch.setattr("gold_unified.groups.ENFORCE_CAPS", True)                   # the demo phase has the caps off; this tests the live-trading behaviour
    path = tmp_path / "b.db"
    led = Ledger(path)
    first = [cand(s, "GOLD", group="METALS", bar=f"2026-12-0{i + 1} 00:00") for i, s in enumerate(["P6", "P9b", "S4"])]
    out = process_candidates(led, first, 10_000, 0.5, CAL)
    assert [o[3] for o in out.new] == ["ACCEPTED"] * 3 and len(led.held_positions()) == 3          # 3 x 0.5% = the 1.5% group cap
    led.close()
    led2 = Ledger(path)                                                                            # "restart"
    assert len(led2.held_positions()) == 3
    out2 = process_candidates(led2, [cand("S4N", "GOLD", group="METALS", bar="2026-12-04 00:00")], 10_000, 0.5, CAL)
    assert out2.new[0][3] == "CAP_BLOCKED"
    row = [r for r in led2.all_signals() if r["strategy"] == "S4N"][0]
    assert row["status"] == "shadow" and "cap" in row["block_reason"].lower()                      # still tracked standalone
    # a rerun with the same candidates changes nothing
    again = process_candidates(led2, first + [cand("S4N", "GOLD", group="METALS", bar="2026-12-04 00:00")], 10_000, 0.5, CAL)
    assert again.duplicates == 4 and led2.count("signals") == 4


def test_closed_positions_release_the_cap(tmp_path):
    led = Ledger(tmp_path / "c.db")
    process_candidates(led, [cand(s, f"M{i}", group="X", bar=f"2026-12-0{i + 1} 00:00") for i, s in enumerate(["a", "b", "c"])], 10_000, 0.5, CAL)
    assert len(led.held_positions()) == 3
    sid = [r["signal_id"] for r in led.all_signals()][0]
    led.set_status(sid, "closed")
    assert len(led.held_positions()) == 2
    out = process_candidates(led, [cand("d", "M9", group="X", bar="2026-12-09 00:00")], 10_000, 0.5, CAL)
    assert out.new[0][3] == "ACCEPTED"


def test_one_position_per_strategy_and_market_but_other_strategies_may_share_a_market(tmp_path):
    led = Ledger(tmp_path / "d.db")
    process_candidates(led, [cand("P6", "GOLD", group="METALS")], 10_000, 0.5, CAL)
    out = process_candidates(led, [cand("P6", "GOLD", group="METALS", bar="2026-12-02 00:00"), cand("S4", "GOLD", group="METALS")], 10_000, 0.5, CAL)
    assert out.in_position == [("P6", "GOLD")] and [n[0] for n in out.new] == ["S4"]


def test_not_tradable_signals_are_tracked_but_never_count_toward_caps(tmp_path):
    led = Ledger(tmp_path / "e.db")
    out = process_candidates(led, [cand("S4", "GOLD", group="METALS", per_lot=900.0)], 500, 0.5, CAL)
    r = led.all_signals()[0]
    assert r["status"] == "shadow" and r["signal_class"] == "VALID" and r["portfolio_status"] == "NOT_TRADABLE"          # tracked for evidence
    assert "not tradable on this account" in r["block_reason"] and out.new[0][3] == "NOT_TRADABLE"
    assert led.held_positions() == []                                                                                     # but never in the risk book
    assert abs(r["risk_pct"] - 0.5) < 1e-9 and r["lots"] is None


def test_stats_table_separates_valid_from_unverified(tmp_path):
    led = Ledger(tmp_path / "f.db")
    process_candidates(led, [cand("S4", "A", entry="2026-12-02 00:00"), cand("S4", "B", entry="2026-12-01 16:45", bar="2026-12-01 12:00")], 10_000, 0.5, CAL)
    sids = {r["market"]: r["signal_id"] for r in led.all_signals()}
    for m, r in (("A", 1.5), ("B", -1.0)):
        led.save_shadow_result(signal_id=sids[m], market=m, direction=1, entry_time="t", exit_time="t", r_net=r, risk_usd=50.0, pnl_usd=50 * r)
        led.set_status(sids[m], "closed")
    t = stats_table(led).set_index("slice")
    assert t.loc["VALID standalone", "avg_r"] == pytest.approx(1.5) and t.loc["not VALID (news partial/unverified)", "avg_r"] == pytest.approx(-1.0)


def test_demo_phase_caps_do_not_block_any_signal(tmp_path):
    led = Ledger(tmp_path / "d.db")
    cs = [cand(s, "GOLD", group="METALS", bar=f"2026-12-0{i + 1} 00:00") for i, s in enumerate(["P6", "P9b", "S4", "S4N"])]
    out = process_candidates(led, cs, 10_000, 0.5, CAL)
    assert [o[3] for o in out.new] == ["ACCEPTED"] * 4                                            # 4 x 0.5% exceeds the 1.5% group cap, but nothing is CAP_BLOCKED
