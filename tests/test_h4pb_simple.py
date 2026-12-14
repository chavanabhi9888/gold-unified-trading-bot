"""h4pb demo version without its two small checks (owner, 4 Dec 2026). The frozen files stay untouched."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(r"C:\GOLD_UNIFIED")
sys.path.insert(0, str(ROOT / "adapters"))
import h4pb_adapter as A  # noqa: E402
import h4pb_simple_adapter as SIMPLE  # noqa: E402

from gold_unified.demo.config import load_config  # noqa: E402


def test_the_demo_uses_the_simple_version():
    assert load_config(ROOT / "config" / "demo_execution.toml").strategies["forward_h4pb_native"].variant == "no_small_checks"


def test_the_simple_rules_keep_every_frozen_signal_and_add_more():
    data_io, S = A.load()
    rng = np.random.default_rng(3)
    t = pd.date_range("2024-01-01", periods=3000, freq="4h")
    close = 2000 + np.cumsum(rng.normal(0.4, 6, len(t)))
    h4 = pd.DataFrame(dict(time=t, open=close - rng.normal(0, 2, len(t)), high=close + abs(rng.normal(4, 2, len(t))), low=close - abs(rng.normal(4, 2, len(t))), close=close, tick_volume=100))
    d1 = h4.set_index("time").resample("1D").agg({"open": "first", "high": "max", "low": "min", "close": "last", "tick_volume": "sum"}).dropna().reset_index()
    frames = {"H4": h4, "D1": d1}
    frozen = A.candidates(S, S.Ctx("H4", frames=frames), 3000)
    saved = S.FAMILIES["ema_pullback"]
    try:
        SIMPLE.use_simple_rules(S)
        simple = A.candidates(S, S.Ctx("H4", frames=frames), 3000)
    finally:
        S.FAMILIES["ema_pullback"] = saved
    key = lambda c: (c["bar_time"], c["side"], round(c["sl_dist"], 8))
    assert frozen and {key(c) for c in frozen} < {key(c) for c in simple}
