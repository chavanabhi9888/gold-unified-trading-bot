"""Dashboard extras (owner, 4 Dec 2026): highest profit per trade, S4N removed."""
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(r"C:\GOLD_UNIFIED\dashboard_web")))
import extras as E  # noqa: E402
import server as S  # noqa: E402


def test_highest_profit_for_buy_and_sell_includes_the_spread_for_sell():
    c = pd.DataFrame(dict(high=[101.0, 104.0], low=[99.0, 97.0], spread=[26, 26]))
    assert E.best_move(1, 100.0, 102.0, c, 0.01) == pytest.approx(4.0)
    assert E.best_move(-1, 100.0, 99.0, c, 0.01) == pytest.approx(100.0 - 97.26)
    assert E.best_move(1, 100.0, None, c.iloc[:0], 0.01) == 0.0


def test_s4n_is_gone_from_the_dashboard():
    assert "S4N" not in [b["id"] for b in S.BOTS] and not S._wanted("ALL", "S4N") and S._wanted("ALL", "S4")
    assert E.safe_name("MA_M5|2026-12-01 10:00:00|1") == "MA_M5_2026-12-01_10_00_00_1"
