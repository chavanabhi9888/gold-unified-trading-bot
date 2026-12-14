"""The live wrapper for forward_h4b (adapters/h4b_live_adapter.py) must give, for the candle that just closed, exactly the signal the frozen strategy gives for it in the full history,
and must never invent one. The window is the frozen bot's own: last 8000 M5 + 1500 H1 closed candles."""
import random
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(r"C:\GOLD_UNIFIED")
RAW = Path(r"C:\Users\user\OneDrive\Desktop\gold_edge_scanner\data\raw")
sys.path.insert(0, str(ROOT / "adapters"))
import h4b_adapter as A  # noqa: E402
import h4b_live_adapter as L  # noqa: E402


@pytest.fixture(scope="module")
def world():
    S, MD, SB = A.load()
    m5 = pd.read_csv(RAW / "M5.csv.gz", parse_dates=["time"]).sort_values("time").reset_index(drop=True)
    h1 = pd.read_csv(RAW / "H1.csv.gz", parse_dates=["time"]).sort_values("time").reset_index(drop=True)
    s5 = S.model_copy(deep=True)
    s5.data.entry_tf, s5.data.htf_tf = "M5", "H1"
    d = MD(m5, h1, s5)
    full = {int(g.idx): g for g in SB(s5).generate(d)}
    return s5, MD, SB, m5, h1, full


def window(m5, h1, i):
    """What the bot sees right after candle i closed: the last 8000 M5 and 1500 H1 closed candles."""
    w5 = m5.iloc[max(0, i - 7999): i + 1].reset_index(drop=True)
    close = w5["time"].iloc[-1] + pd.Timedelta(minutes=5)
    w1 = h1[h1["time"] + pd.Timedelta(minutes=60) <= close].iloc[-1500:].reset_index(drop=True)
    return w5, w1


def test_placeholder_candle_is_inert():
    m5 = pd.DataFrame(dict(time=pd.to_datetime(["2026-01-01 10:00", "2026-01-01 10:05"]), open=[1.0, 2.0], high=[1.5, 2.5], low=[0.5, 1.5], close=[1.2, 2.2], tick_volume=[10, 20], spread=[30, 31]))
    e = L.extend(m5)
    assert len(e) == 3 and e["time"].iloc[-1] == pd.Timestamp("2026-01-01 10:10") and e["tick_volume"].iloc[-1] == 0
    assert (e.iloc[-1][["open", "high", "low", "close"]] == 2.2).all() and e["spread"].iloc[-1] == 31


def test_live_wrapper_matches_the_frozen_strategy_on_history(world):
    s5, MD, SB, m5, h1, full = world
    rng = random.Random(7)
    sig_idx = sorted(i for i in full if i > 9000)
    hit = rng.sample(sig_idx, 40)                                                     # candles where the frozen strategy signals
    utc_min = (m5["time"].dt.hour * 60 + m5["time"].dt.minute).to_numpy()            # server hour is close to UTC + 2/3; use windows that surely contain the breakout hours
    quiet = [i for i in rng.sample(range(9000, len(m5) - 1), 4000) if i not in full and 9 * 60 <= utc_min[i] <= 19 * 60][:40]      # in-session candles without a signal
    assert len(hit) == 40 and len(quiet) >= 30
    for i in hit + quiet:
        w5, w1 = window(m5, h1, i)
        cands, d = L.live_signals(s5, MD, SB, w5, w1, lookback=1)
        got = [c for c in cands if c["bar_time"] == str(m5["time"].iloc[i])]
        if i in full:
            g = full[i]
            assert len(got) == 1, f"signal at {m5['time'].iloc[i]} not reproduced"
            assert got[0]["side"] == int(g.side) and abs(got[0]["sl"] - float(g.sl)) < 1e-9 and got[0]["reason"] == g.reason
        else:
            assert got == [], f"invented a signal at {m5['time'].iloc[i]}"
        assert all(c["bar_time"] == str(m5["time"].iloc[i]) for c in cands)         # lookback 1: only the newest real candle


def test_frozen_strategy_alone_cannot_see_the_newest_candle(world):
    s5, MD, SB, m5, h1, full = world
    i = [k for k in sorted(full) if k > 9000][5]
    w5, w1 = window(m5, h1, i)
    plain = SB(s5).generate(MD(w5, w1, s5))
    assert all(int(g.idx) != len(w5) - 1 for g in plain)                              # the reason for the wrapper
