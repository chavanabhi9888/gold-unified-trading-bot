"""P6 / P9b demo version without the minimum ATR stop (owner, 3 Dec 2026): only that setting changes, the demo uses its own run, and the records are marked."""
import sys
from pathlib import Path

ROOT = Path(r"C:\GOLD_UNIFIED")
sys.path.insert(0, str(ROOT / "adapters"))
import p6_simple_adapter as S  # noqa: E402

from gold_unified import adapters_runner as ar  # noqa: E402
from gold_unified.demo import pipeline  # noqa: E402
from gold_unified.demo.config import load_config  # noqa: E402


def test_only_the_minimum_atr_stop_is_removed():
    class CV:
        VERSIONS = {"P6": dict(MIN_SL_ATR=1.5, MAX_TARGET_R=3.0, TREND_FILTER=True), "P9b": dict(MIN_SL_ATR=2.5, MIN_CLOSE_POS=0.5)}

    S.remove_min_atr_stop({"compare_versions": CV})
    assert CV.VERSIONS == {"P6": dict(MIN_SL_ATR=0, MAX_TARGET_R=3.0, TREND_FILTER=True), "P9b": dict(MIN_SL_ATR=0, MIN_CLOSE_POS=0.5)}


def test_the_demo_collects_p6_from_the_simple_run_and_marks_it(monkeypatch, tmp_path):
    cfg = load_config(ROOT / "config" / "demo_execution.toml")
    p6, p9 = cfg.strategies["P6"], cfg.strategies["P9b"]
    assert p6.variant == p9.variant == "no_min_atr_stop" and p6.level_in_way_block and not p6.weak_volume_bounce and not p9.level_in_way_block and not p9.weak_volume_bounce
    ran = []

    def fake_run(script, mode, **kw):
        ran.append(script)
        sig = dict(side="BUY", entry=3600.0, sl=3594.0, tp=3612.0, risk=6.0, mode="BOUNCE", tf="M15", level=3595, touches=2, vol_x=1.4, rr=2.0, target_tf="H1")
        return dict(candidates=[dict(version_key=k, bar_time="2026-12-02 10:00:00", sig=sig) for k in ("P6", "P9b")])

    monkeypatch.setattr(ar, "run_adapter", fake_run)
    monkeypatch.setattr(pipeline, "_sub", lambda *a, **k: "")
    monkeypatch.setattr(pipeline, "ROOT", tmp_path)
    monkeypatch.setattr(pipeline, "_collect_native", lambda *a, **k: [])
    (tmp_path / "work").mkdir()
    out = pipeline._collect("M15", cfg, __import__("gold_unified.newscal", fromlist=["x"]).NewsCalendar(ROOT / "data" / "calendar"), None)
    assert ran == ["p6_simple_adapter.py"] and [s.strategy for s in out] == ["P6", "P9b"]
    assert [s.version for s in out] == ["legacy-no-min-atr-sr", "legacy-no-min-atr"] and "between entry and target" in out[0].reason and "weak volume" not in out[0].reason and "between entry and target" not in out[1].reason
    assert all( "WITHOUT the minimum ATR stop" in s.reason and s.sl == 3594.0 and s.tp == 3612.0 for s in out)


def test_only_p6_loses_the_minimum_reward():
    class CV:
        VERSIONS = {"P6": dict(MIN_SL_ATR=0), "P9b": dict(MIN_SL_ATR=0, MIN_CLOSE_POS=0.5)}

    S.remove_min_reward({"compare_versions": CV}, ["P6"])
    assert CV.VERSIONS == {"P6": dict(MIN_SL_ATR=0, MIN_RR=0.0), "P9b": dict(MIN_SL_ATR=0, MIN_CLOSE_POS=0.5)}


def test_a_support_between_entry_and_target_blocks_the_sell():
    import pandas as pd
    low = [3650.0] * 30
    low[10] = 3631.0                                                                   # a confirmed swing low
    df = pd.DataFrame(dict(low=low, high=[x + 5 for x in low]))
    sell = dict(side="SELL", index=29, entry=3636.0, tp=3620.0)
    assert S.level_in_way(df, sell) and not S.level_in_way(df, dict(sell, tp=3633.0)) and not S.level_in_way(df, dict(sell, side="BUY", tp=3650.0))


def test_the_weak_volume_bounce_changes_one_line_of_the_frozen_setup_in_memory_only():
    import subprocess
    code = ("import sys, inspect; sys.path.insert(0, r'%s'); import p6_simple_adapter as S; m = S.P.setup(); s = m['strategy']; frozen = s._setup; "
            "new = S.weak_bounce_setup(s); assert s._setup is frozen and new is not frozen; S.add_owner_rules(m, ['P6'], ['P6']); S.P.verify_frozen(); print('ok')") % (ROOT / "adapters")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=120)
    assert out.stdout.strip() == "ok", out.stderr[-800:]
