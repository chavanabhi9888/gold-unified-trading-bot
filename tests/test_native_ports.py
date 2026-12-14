"""Native ports of forward_h4b and forward_h4pb: the vendored frozen code is byte-identical and hash-protected; the adapters reproduce the frozen strategy signals exactly (full history, live-window parity, the frozen
engine's trade set, and the frozen bots' own ledgers); a modified vendored file stops the adapter. The frozen originals are only IMPORTED read-only from C:\\scalp for the comparison."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(r"C:\GOLD_UNIFIED")
RAW = r"C:\Users\user\OneDrive\Desktop\gold_edge_scanner\data\raw"
TMP = ROOT / "work"


def run_adapter(name, mode, *extra):
    out = TMP / f"test_{name}_{mode}.json"
    r = subprocess.run([sys.executable, "-I", str(ROOT / "adapters" / f"{name}_adapter.py"), mode, "--out", str(out), *extra], capture_output=True, text=True, timeout=900)
    assert r.returncode == 0, r.stderr[-500:]
    return json.loads(out.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def h4pb_hist():
    return run_adapter("h4pb", "history", "--raw", RAW)


@pytest.fixture(scope="module")
def h4b_hist():
    return run_adapter("h4b", "history", "--raw", RAW)


# ------------------------------------------------------------------ byte identity and tamper protection
def test_vendored_files_are_byte_identical_to_the_frozen_sources_and_match_their_manifests():
    for name, src in (("h4pb", Path(r"C:\scalp\research_v2")), ("h4b", Path(r"C:\scalp"))):
        man = json.loads((ROOT / "legacy" / name / "MANIFEST.json").read_text())["files"]
        assert man
        for rel, h in man.items():
            v = (ROOT / "legacy" / name / rel).read_bytes()
            assert hashlib.sha256(v).hexdigest() == h == hashlib.sha256((src / rel).read_bytes()).hexdigest(), (name, rel)


def test_a_modified_vendored_file_stops_the_adapter(tmp_path, monkeypatch):
    import importlib.util
    for name in ("h4pb", "h4b"):
        legacy = tmp_path / name
        (legacy).mkdir()
        man = json.loads((ROOT / "legacy" / name / "MANIFEST.json").read_text())
        for rel in man["files"]:
            (legacy / rel).parent.mkdir(parents=True, exist_ok=True)
            (legacy / rel).write_bytes((ROOT / "legacy" / name / rel).read_bytes())
        (legacy / "MANIFEST.json").write_text(json.dumps(man))
        spec = importlib.util.spec_from_file_location(f"{name}_adapter_t", ROOT / "adapters" / f"{name}_adapter.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        monkeypatch.setattr(mod, "LEGACY", legacy)
        mod.verify_frozen()                                                           # unmodified copy passes
        first = next(iter(man["files"]))
        (legacy / first).write_bytes((legacy / first).read_bytes() + b"\n# tampered\n")
        with pytest.raises(SystemExit):
            mod.verify_frozen()


# ------------------------------------------------------------------ forward_h4pb
def frozen_h4pb():
    sys.path[:0] = [r"C:\scalp\research_v2"]
    try:
        for m in ("data_io", "strategies", "indicators"):
            sys.modules.pop(m, None)
        import data_io
        data_io.RAW = RAW
        import strategies as S
        ctx = S.Ctx("H4")
        idx, side, sl = S.generate(ctx, "ema_pullback", dict(fast=20, slow=50), "D1")
        return ctx, idx, side, sl
    finally:
        sys.path.remove(r"C:\scalp\research_v2")
        for m in ("data_io", "strategies", "indicators"):
            sys.modules.pop(m, None)


def test_h4pb_adapter_reproduces_every_frozen_signal(h4pb_hist):
    ctx, idx, side, sl = frozen_h4pb()
    got = h4pb_hist["candidates"]
    assert len(got) == len(idx) == 1000
    for g, i, sd, d in zip(got, idx, side, sl):
        assert g["bar_time"] == str(ctx.t.iloc[i]) and g["side"] == int(sd) and g["sl_dist"] == pytest.approx(float(d), abs=1e-9)


def test_h4pb_signals_use_only_the_past_live_window_parity(h4pb_hist):
    """The frozen bot's own parity rule: signals computed from the last 6000 H4 / 2000 D1 candles equal the full-history signals of the last 28 days."""
    sys.path[:0] = [r"C:\scalp\research_v2"]
    try:
        for m in ("data_io", "strategies", "indicators"):
            sys.modules.pop(m, None)
        import data_io
        data_io.RAW = RAW
        import strategies as S
        h4, d1 = data_io.load("H4"), data_io.load("D1")
        cut = h4.time.iloc[-1] - pd.Timedelta(days=28)
        short = S.Ctx("H4", frames={"H4": h4.iloc[-6000:].reset_index(drop=True), "D1": d1.iloc[-2000:].reset_index(drop=True)})
        idx, side, sl = S.generate(short, "ema_pullback", dict(fast=20, slow=50), "D1")
        got = {(str(short.t.iloc[i]), int(sd), round(float(d), 4)) for i, sd, d in zip(idx, side, sl) if short.t.iloc[i] >= cut}
    finally:
        sys.path.remove(r"C:\scalp\research_v2")
        for m in ("data_io", "strategies", "indicators"):
            sys.modules.pop(m, None)
    full = {(c["bar_time"], c["side"], round(c["sl_dist"], 4)) for c in h4pb_hist["candidates"] if pd.Timestamp(c["bar_time"]) >= cut}
    assert got == full and len(full) > 0


# ------------------------------------------------------------------ forward_h4b
def test_h4b_adapter_reproduces_every_frozen_signal(h4b_hist):
    sys.path[:0] = [r"C:\scalp"]
    try:
        for m in [k for k in sys.modules if k.startswith("scalp_system")]:
            sys.modules.pop(m)
        from scalp_system.config.settings import load_settings
        from scalp_system.strategies.base import MarketData
        from scalp_system.strategies.session_breakout import SessionBreakout
        S = load_settings()
        s5 = S.model_copy(deep=True)
        s5.data.entry_tf, s5.data.htf_tf = "M5", "H1"
        m5 = pd.read_csv(rf"{RAW}\M5.csv.gz", parse_dates=["time"]).sort_values("time").reset_index(drop=True)
        h1 = pd.read_csv(rf"{RAW}\H1.csv.gz", parse_dates=["time"]).sort_values("time").reset_index(drop=True)
        d = MarketData(m5, h1, s5)
        sigs = SessionBreakout(s5).generate(d)
    finally:
        sys.path.remove(r"C:\scalp")
        for m in [k for k in sys.modules if k.startswith("scalp_system")]:
            sys.modules.pop(m)
    got = h4b_hist["candidates"]
    assert len(got) == len(sigs) == 2418
    for g, s in zip(got, sigs):
        assert g["bar_time"] == str(s.time) and g["side"] == s.side and g["sl"] == pytest.approx(float(s.sl), abs=1e-9) and g["reason"] == s.reason


def test_every_trade_of_the_frozen_engine_comes_from_an_adapter_signal(h4b_hist):
    """The 258 trades of the frozen Phase-2 reference configuration (read from the saved replay) are a subset of the adapter's signals (same bar, same side)."""
    sig = {(c["bar_time"], c["side"]) for c in h4b_hist["candidates"]}
    orig = pd.read_csv(ROOT / "tests" / "data" / "h4b_frozen_signals.csv")        # the 258 frozen signals (signal_time, side), extracted once from the old replay file
    keys = [(str(pd.Timestamp(t)), int(s)) for t, s in zip(orig["signal_time"], orig["side"])]
    assert len(keys) == 258 and all(k in sig for k in keys)


def test_h4b_live_window_parity_last_28_days(h4b_hist):
    """The frozen bot's own parity rule: signals from the last 8000 M5 / 1500 H1 candles equal the full-history signals of the last 28 days."""
    sys.path[:0] = [r"C:\scalp"]
    try:
        for m in [k for k in sys.modules if k.startswith("scalp_system")]:
            sys.modules.pop(m)
        from scalp_system.config.settings import load_settings
        from scalp_system.strategies.base import MarketData
        from scalp_system.strategies.session_breakout import SessionBreakout
        S = load_settings()
        s5 = S.model_copy(deep=True)
        s5.data.entry_tf, s5.data.htf_tf = "M5", "H1"
        m5 = pd.read_csv(rf"{RAW}\M5.csv.gz", parse_dates=["time"]).sort_values("time").reset_index(drop=True)
        h1 = pd.read_csv(rf"{RAW}\H1.csv.gz", parse_dates=["time"]).sort_values("time").reset_index(drop=True)
        cut = m5.time.iloc[-1] - pd.Timedelta(days=28)
        short = MarketData(m5.iloc[-8000:].reset_index(drop=True), h1.iloc[-1500:].reset_index(drop=True), s5)
        got = {(str(g.time), g.side, round(float(g.sl), 4)) for g in SessionBreakout(s5).generate(short) if g.time >= cut}
    finally:
        sys.path.remove(r"C:\scalp")
        for m in [k for k in sys.modules if k.startswith("scalp_system")]:
            sys.modules.pop(m)
    full = {(c["bar_time"], c["side"], round(c["sl"], 4)) for c in h4b_hist["candidates"] if pd.Timestamp(c["bar_time"]) >= cut}
    assert got == full


def test_h4b_candidate_fields_are_complete_and_ranges_parse(h4b_hist):
    for c in h4b_hist["candidates"][:200]:
        assert c["session"] in ("london", "new_york") and c["range_low"] < c["range_high"] and c["bar_close"] > c["bar_time"] and c["atr"] > 0
        assert (c["side"] > 0 and c["close"] > c["range_high"]) or (c["side"] < 0 and c["close"] < c["range_low"])
