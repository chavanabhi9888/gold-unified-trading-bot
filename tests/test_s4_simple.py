"""Simple S4 (owner, 3 Dec 2026): the first-close-only rule is gone, and the trailing stop / target after +1R. Fake broker; the frozen files stay untouched."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(r"C:\GOLD_UNIFIED")
sys.path.insert(0, str(ROOT / "adapters"))

from gold_unified import adapters_runner as ar  # noqa: E402
from gold_unified.demo import executor as ex  # noqa: E402
from gold_unified.demo.config import load_config  # noqa: E402


def test_both_demo_settings_use_the_simple_version():
    for f, n in (("demo_execution.toml", "S4"), ("btc_demo_execution.toml", "S4_BTC")):
        s = load_config(ROOT / "config" / f).strategies[n]
        assert (s.variant, s.trailing, s.trail_value, s.tp_rr, s.has_native_tp) == ("simple_breakout", "h4_after_r", 1.0, 3.0, True)


def test_the_simple_run_gives_every_close_beyond_the_range_and_keeps_the_frozen_signals(tmp_path):
    store = ROOT / "data" / "s4store" / "GOLD_H4.parquet"
    from btc_demo import STORE
    if not Path(STORE).exists():
        pytest.skip("needs the local BTC H4 data (data/btc_live), which git does not keep")
    from gold_unified.lock import run_child
    import json
    rows = {}
    for name, extra in (("frozen", []), ("simple", ["--simple"])):
        out = tmp_path / f"{name}.json"
        r = run_child([sys.executable, "-I", str(ROOT / "btc_demo" / "s4_btc_adapter.py"), "signals", "--store", str(STORE), "--lookback", "600", "--out", str(out), *extra], timeout=600)
        assert r.returncode == 0, r.stderr[-400:]
        rows[name] = {(c["bar_open_server"], c["sig"]["dir"]): round(c["sig"]["sl"], 6) for c in json.loads(out.read_text(encoding="utf-8"))["candidates"]}
    assert rows["frozen"] and set(rows["frozen"]) < set(rows["simple"]) and all(rows["simple"][k] == v for k, v in rows["frozen"].items())
    assert store.exists()


class T:
    def __init__(self, entry, sl, d):
        self.row = dict(direction=d, open_price=entry, sl_initial=sl, symbol="GOLD.i#")


@pytest.mark.parametrize("d", [1, -1])
def test_stop_and_target_move_only_after_one_r_and_never_back(monkeypatch, d):
    from tests.fake_broker import FakeMT5
    from types import SimpleNamespace as NS
    m = FakeMT5()
    m.TIMEFRAME_H4 = 240
    entry, risk = 3600.0, 100.0
    pos = NS(ticket=1, time=1_800_000_000, sl=entry - d * risk, tp=entry + d * 3 * risk, symbol="GOLD.i#")
    done = []
    monkeypatch.setattr(ex, "modify_sltp", lambda mt5, cfg, led, p, sl, tp, why, ap=None: (done.append((sl, tp)), setattr(p, "sl", sl), setattr(p, "tp", tp), True)[-1])
    scfg = NS(trail_value=1.0)
    start = pos.time // 14400 * 14400

    def run(gain):
        hi, lo = (entry + gain, entry) if d > 0 else (entry, entry - gain - 0.30)
        m.bars[("GOLD.i#", 240)] = [dict(time=start, high=hi, low=lo)]
        m.quotes["GOLD.i#"] = (entry + d * gain * 0.9 - 0.15, entry + d * gain * 0.9 + 0.15)
        return ex.h4_after_r(m, None, None, scfg, T(entry, entry - d * risk, d).row, pos)

    assert run(90) == 0 and not done
    assert run(150) == 1 and d * (pos.sl - entry) == pytest.approx(50, abs=0.4) and d * (pos.tp - entry) == pytest.approx(350, abs=0.4)
    assert run(120) == 0 and len(done) == 1
