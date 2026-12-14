"""MA 15m carry, record only: entry, stop, exit at the opposite cross, start point, and what the dashboard shows. No terminal."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dashboard_web"))
import m15_carry as C  # noqa: E402
import server as D  # noqa: E402
from ma_demo import rules  # noqa: E402


def candles(closes):
    n = len(closes)
    c = np.asarray(closes, float)
    o = np.r_[c[0], c[:-1]]
    return pd.DataFrame(dict(time=pd.date_range("2026-11-02 01:00", periods=n, freq="15min"), open=o, high=np.maximum(o, c) + 0.5, low=np.minimum(o, c) - 0.5, close=c))


def wave():
    """Down, a long rise (BUY cross), a long fall (SELL cross)."""
    return candles(np.r_[np.linspace(3700, 3600, 700), np.linspace(3600, 3700, 200), np.linspace(3700, 3600, 200)])


def run(d, start=None):
    return C.trades(d, d.time.iat[-1] + C.STEP, start if start is not None else d.time.iat[0])


def test_enters_after_the_cross_and_closes_at_the_opposite_cross():
    d = wave()
    cross = rules.averages(d, 20, 50)[2]
    rows = run(d, d.time.iat[650])
    buy = next(t for t in rows if t["direction"] == 1)
    i = int(np.flatnonzero((d.time.astype(str) == buy["bar_time"]).to_numpy())[0])
    j = next(k for k in range(i + 1, len(d)) if cross[k] == -1)
    assert cross[i] == 1 and buy["entry"] == pytest.approx(d.open.iat[i + 1] + 0.26, abs=0.01)
    assert buy["entry"] - buy["stop"] == pytest.approx(3 * rules.atr14(d).iat[i], abs=0.02)
    assert buy["status"] == "closed" and buy["rule"] == "opposite crossover" and buy["exit"] == pytest.approx(d.close.iat[j], abs=0.01) and buy["pnl"] > 0
    assert rows[-1]["direction"] == -1 and rows[-1]["status"] == "open" and rows[-1]["pnl"] is None


def test_the_stop_closes_the_trade_and_nothing_before_the_start_is_recorded():
    d = wave()
    buy = next(t for t in run(d, d.time.iat[650]) if t["direction"] == 1)
    i = int(np.flatnonzero((d.time.astype(str) == buy["bar_time"]).to_numpy())[0])
    d.loc[i + 3, "low"] = buy["stop"] - 5
    hit = next(t for t in run(d, d.time.iat[650]) if t["bar_time"] == buy["bar_time"])
    assert hit["status"] == "closed" and hit["rule"].startswith("stop") and hit["exit"] == pytest.approx(buy["stop"], abs=0.01) and hit["r"] == pytest.approx(-1.0, abs=0.01)
    assert run(d, d.time.iat[-1]) == []


def test_a_closed_record_is_never_rewritten_and_the_dashboard_shows_it_as_shadow_only(tmp_path, monkeypatch):
    db = C.open_db(tmp_path / "c.db")
    row = dict(bar_time="2026-12-04 10:00:00", direction=1, open_utc="2026-12-04T08:15:00+00:00", entry=3600.0, stop=3580.0, status="closed", exit=3650.0, close_utc="2026-12-04T12:00:00+00:00", pnl=50.0, r=2.5, rule="opposite crossover")
    C.save(db, [row])
    C.save(db, [dict(row, status="open", exit=None, pnl=None)])
    assert db.execute("SELECT status, pnl FROM trades").fetchone() == ("closed", 50.0)
    db.close()
    monkeypatch.setattr(D, "CARRY_DB", tmp_path / "c.db")
    monkeypatch.setattr(D, "SHADOW_DB", tmp_path / "none.db")
    t = D.shadow_trades("CARRY15")
    assert len(t) == 1 and t[0]["src"] == "shadow" and t[0]["pnl"] == 50.0 and t[0]["status"] == "closed" and t[0]["bot"] == "CARRY15"
    assert next(b for b in D.BOTS if b["id"] == "CARRY15")["shadow_only"] and not D.demo_trades("CARRY15")
