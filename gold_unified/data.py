"""Bar loading with an explicit window. Never truncates by bar count."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from .config import ConfigError, DataWindow

COVERAGE_TOLERANCE = pd.Timedelta(days=10)  # weekends/holidays at the window edges


class DataCoverageError(ConfigError):
    pass


@dataclass(frozen=True)
class LoadedBars:
    bars: pd.DataFrame
    window: DataWindow
    source: str

    def report_header(self) -> str:
        b = self.bars
        return (f"{self.window.describe()}\n"
                f"SOURCE: {self.source} | bars loaded: {len(b)} | first bar: {b['time'].iloc[0]} | last bar: {b['time'].iloc[-1]}")


def select_window(df: pd.DataFrame, window: DataWindow, bar_minutes: int, source: str = "") -> LoadedBars:
    """Return the bars whose open time lies in [start, end) AND that were fully closed by `end`.
    Raises DataCoverageError if the data does not reach the window edges (this is what catches a hidden cap)."""
    if "time" not in df:
        raise ConfigError("bars need a 'time' column")
    t = pd.to_datetime(df["time"], utc=True)
    d = df.assign(time=t).sort_values("time")
    if d.empty:
        raise DataCoverageError("no bars supplied")
    if d["time"].iloc[0] > window.start + COVERAGE_TOLERANCE:
        raise DataCoverageError(
            f"data starts {d['time'].iloc[0]} but config window starts {window.start}: "
            "history is truncated (silent bar-count limit?) - refusing to run")
    if d["time"].iloc[-1] + pd.Timedelta(minutes=bar_minutes) < window.end - COVERAGE_TOLERANCE:
        raise DataCoverageError(
            f"data ends {d['time'].iloc[-1]} but config window ends {window.end}: refusing to run")
    keep = (d["time"] >= window.start) & (d["time"] + pd.Timedelta(minutes=bar_minutes) <= window.end)
    return LoadedBars(d[keep].reset_index(drop=True), window, source)


def load_csv_bars(path: str | Path, window: DataWindow, bar_minutes: int) -> LoadedBars:
    df = pd.read_csv(path)
    return select_window(df, window, bar_minutes, source=str(path))
