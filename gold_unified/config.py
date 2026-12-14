"""Configuration. The data window is MANDATORY: no default, no silent bar-count limits.

Root cause fixed here: the P6/P9b results used to depend on a hidden "last 200,000 M15 bars" cap.
Every backtest/strategy in this project receives a DataWindow from config and prints it in its report.
"""
from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

import pandas as pd


class ConfigError(ValueError):
    pass


@dataclass(frozen=True)
class DataWindow:
    start: pd.Timestamp  # inclusive, UTC
    end: pd.Timestamp    # exclusive, UTC
    label: str = ""

    def __post_init__(self):
        if self.start.tzinfo is None or self.end.tzinfo is None:
            raise ConfigError("DataWindow start/end must be timezone-aware (UTC)")
        if self.end <= self.start:
            raise ConfigError(f"DataWindow end {self.end} must be after start {self.start}")

    @staticmethod
    def parse(start: str, end: str, label: str = "") -> "DataWindow":
        return DataWindow(pd.Timestamp(start, tz="UTC"), pd.Timestamp(end, tz="UTC"), label)

    def describe(self) -> str:
        return f"DATA WINDOW [{self.label or 'unnamed'}]: start={self.start:%Y-%m-%d %H:%M} UTC, end={self.end:%Y-%m-%d %H:%M} UTC (explicit, from config)"


def window_from_dict(d: dict, section: str = "data") -> DataWindow:
    sec = d.get(section)
    if not isinstance(sec, dict) or "start" not in sec or "end" not in sec:
        raise ConfigError(f"config section [{section}] must define both 'start' and 'end' (no defaults allowed)")
    return DataWindow.parse(str(sec["start"]), str(sec["end"]), str(sec.get("label", section)))


def load_config(path: str | Path) -> dict:
    with open(path, "rb") as f:
        cfg = tomllib.load(f)
    window_from_dict(cfg)  # validates
    return cfg
