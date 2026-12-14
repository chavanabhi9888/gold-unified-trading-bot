"""MA 15m / 30m protect-once, record only: entry, stop, the single move of the stop, exits and what the dashboard shows. No terminal."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dashboard_web"))
import once_shadow as P  # noqa: E402
import server as D  # noqa: E402
from ma_demo import rules  # noqa: E402


def candles(closes):
    c = np.asarray(closes, float)
    o = np.r_[c[0], c[:-1]]
    return pd.DataFrame(dict(time=pd.date_range("2026-11-02 01:00", periods=len(c), freq="30min"), open=o, high=np.maximum(o, c) + 0.5, low=np.minimum(o, c) - 0.5, close=c))


def wave():
    return candles(np.r_[np.linspace(3700, 3600, 700), np.linspace(3600, 3700, 200), np.linspace(3700, 3600, 200)])


def run(d):
    return P.trades(d, d.time.iat[-1] + pd.Timedelta("30min"), d.time.iat[650], 30, 1.5)


def first_buy(d):
    t = next(t for t in run(d) if t["direction"] == 1)
    return t, int(np.flatnonzero((d.time.astype(str) == t["bar_time"]).to_numpy())[0])


def test_the_stop_moves_once_to_a_tenth_and_the_trade_is_carried_to_the_opposite_cross():
    d = wave()
    buy, i = first_buy(d)
    risk = 1.5 * rules.atr14(d).iat[i]
    assert buy["entry"] == pytest.approx(d.open.iat[i + 1] + 0.26, abs=0.01) and buy["entry"] - buy["stop"] == pytest.approx(risk, abs=0.02)
    assert buy["sl_now"] - buy["entry"] == pytest.approx(0.1 * risk, abs=0.02)            # not trailed further although the price ran far
    assert buy["status"] == "closed" and buy["rule"] == "opposite crossover" and buy["pnl"] > 0.1 * risk


def test_the_first_stop_and_the_moved_stop_close_the_trade():
    d = wave()
    buy, i = first_buy(d)
    low = d.copy()
    low.loc[i + 1, "low"] = buy["stop"] - 5
    hit = next(t for t in run(low) if t["bar_time"] == buy["bar_time"])
    assert hit["rule"].startswith("first stop") and hit["r"] == pytest.approx(-1.0, abs=0.01)
    back = d.copy()
    back.loc[i + 60, "low"] = buy["entry"] - 1
    moved = next(t for t in run(back) if t["bar_time"] == buy["bar_time"])
    assert moved["rule"] == "moved stop (small profit)" and moved["exit"] == pytest.approx(buy["sl_now"], abs=0.01) and moved["r"] == pytest.approx(0.1, abs=0.01)


def test_the_dashboard_shows_the_records_as_shadow_only(tmp_path, monkeypatch):
    db = P.open_db(tmp_path / "p.db")
    row = dict(bar_time="2026-12-04 10:00:00", direction=1, open_utc="2026-12-04T08:30:00+00:00", entry=3600.0, stop=3582.0, sl_now=3601.8, status="open", exit=None, close_utc=None, pnl=None, r=None, rule=None)
    P.C.save(db, [row])
    db.close()
    monkeypatch.setattr(D, "ONCE_DBS", {"MA30_ONCE": ("M30ONCE", tmp_path / "p.db", "P30", 30)})
    monkeypatch.setattr(D, "CARRY_DB", tmp_path / "none.db")
    monkeypatch.setattr(D, "SHADOW_DB", tmp_path / "none2.db")
    t = D.shadow_trades("M30ONCE")
    assert len(t) == 1 and t[0]["src"] == "shadow" and t[0]["sl_now"] == 3601.8 and t[0]["status"] == "open" and t[0]["bot"] == "M30ONCE"
    assert all(next(b for b in D.BOTS if b["id"] == x)["shadow_only"] and not D.demo_trades(x) for x in ("M15ONCE", "M30ONCE"))
