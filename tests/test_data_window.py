import re
from pathlib import Path

import pandas as pd
import pytest

from gold_unified.config import ConfigError, DataWindow, window_from_dict
from gold_unified.data import DataCoverageError, select_window

ROOT = Path(__file__).resolve().parents[1]


def _bars(start, end, freq="15min"):
    t = pd.date_range(start, end, freq=freq, tz="UTC")
    return pd.DataFrame({"time": t, "open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0})


def test_window_is_mandatory_in_config():
    with pytest.raises(ConfigError):
        window_from_dict({})
    with pytest.raises(ConfigError):
        window_from_dict({"data": {"start": "2014-01-01"}})  # no end


def test_window_requires_utc_and_order():
    with pytest.raises(ConfigError):
        DataWindow(pd.Timestamp("2020-01-01"), pd.Timestamp("2021-01-01", tz="UTC"))
    with pytest.raises(ConfigError):
        DataWindow.parse("2021-01-01", "2020-01-01")


def test_select_window_filters_exactly_and_prints_window():
    w = DataWindow.parse("2020-01-01", "2020-03-01", "test")
    lb = select_window(_bars("2019-06-01", "2020-06-01"), w, 15)
    assert lb.bars["time"].min() >= w.start
    assert (lb.bars["time"] + pd.Timedelta(minutes=15)).max() <= w.end
    header = lb.report_header()
    assert "2020-01-01" in header and "2020-03-01" in header and "explicit, from config" in header


def test_hidden_bar_cap_is_refused():
    """The P6/P9b root cause: data silently truncated to the last N bars must NOT run."""
    full = _bars("2014-01-01", "2026-11-01")
    capped = full.tail(200_000)  # starts well after 2014
    w = DataWindow.parse("2014-01-01", "2026-11-01", "cap")
    assert select_window(full, w, 15).bars.shape[0] > 0
    with pytest.raises(DataCoverageError):
        select_window(capped, w, 15)


def test_data_ending_before_window_is_refused():
    w = DataWindow.parse("2020-01-01", "2021-01-01")
    with pytest.raises(DataCoverageError):
        select_window(_bars("2019-01-01", "2020-06-01"), w, 15)


def test_no_silent_bar_count_limits_in_source():
    """Static test: library/strategy code may not truncate history by count."""
    banned = re.compile(r"\.tail\(|\.head\(|copy_rates_from_pos|iloc\[\s*-\s*\d{3,}|max_bars|BACKTEST_BARS")
    offenders = []
    for p in (ROOT / "gold_unified").rglob("*.py"):
        for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if banned.search(line) and "noqa: bar-limit" not in line:
                offenders.append(f"{p.relative_to(ROOT)}:{n}: {line.strip()}")
    assert not offenders, "silent bar limits found:\n" + "\n".join(offenders)
