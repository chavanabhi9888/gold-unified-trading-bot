"""Strategy interface + shared multi-timeframe feature preparation (anti-lookahead)."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import ClassVar

import numpy as np
import pandas as pd

from research.backtest import ExitSpec
from strategy.indicators import asof_htf, atr, ema
from strategy.sessions import label_sessions, london_date


@dataclass
class MarketData:
    """Bars carry 'time' = bar OPEN time (UTC). Only COMPLETED bars may be passed in."""
    m15: pd.DataFrame
    h1: pd.DataFrame
    h4: pd.DataFrame
    d1: pd.DataFrame
    m5: pd.DataFrame | None = None

    def truncate(self, upto_close: pd.Timestamp) -> "MarketData":
        """View as of `upto_close`: drops every bar not fully closed by then (used for repaint tests & live)."""
        def cut(df, minutes):
            return df[df["time"] + pd.Timedelta(minutes=minutes) <= upto_close].reset_index(drop=True)
        return MarketData(cut(self.m15, 15), cut(self.h1, 60), cut(self.h4, 240), cut(self.d1, 1440),
                          cut(self.m5, 5) if self.m5 is not None else None)


SIGNAL_COLUMNS = ["time", "dir", "sl", "entry_type", "entry_price", "expiry_min", "strategy", "session",
                  "atr", "h4_bias", "setup", "confirmation", "reasons", "invalidation", "failure_risks",
                  "level_name", "level_price", "max_hold_min"]


def prepare_base(md: MarketData) -> pd.DataFrame:
    """M15-clocked feature frame. Row t describes information available at the CLOSE of M15 bar t."""
    m = md.m15.copy().reset_index(drop=True)
    m["T"] = m["time"] + pd.Timedelta(minutes=15)           # decision time
    m["atr"] = atr(m, 14)
    m["session"] = label_sessions(pd.DatetimeIndex(m["T"])).to_numpy()   # session AT decision time
    # ---- H4 bias from completed H4 bars only
    h4 = md.h4.copy().reset_index(drop=True)
    h4["ema50"] = ema(h4["close"], 50)
    h4["ema200"] = ema(h4["close"], 200)
    h4["atr"] = atr(h4, 14)
    h4["ema50_prev"] = h4["ema50"].shift(6)
    h4["bias"] = np.where((h4.ema50 > h4.ema200) & (h4.close > h4.ema50), 1,
                          np.where((h4.ema50 < h4.ema200) & (h4.close < h4.ema50), -1, 0))
    h4["gap_atr"] = (h4.ema50 - h4.ema200) / h4.atr
    a4 = asof_htf(m["T"], h4, 240, ["bias", "ema50", "ema200", "atr", "gap_atr"])
    m["h4_bias"] = a4["bias"].fillna(0).astype(int).to_numpy()
    m["h4_gap_atr"] = a4["gap_atr"].to_numpy()
    m["h4_atr"] = a4["atr"].to_numpy()
    # ---- H1 ATR
    h1 = md.h1.copy().reset_index(drop=True)
    h1["atr"] = atr(h1, 14)
    m["h1_atr"] = asof_htf(m["T"], h1, 60, ["atr"])["atr"].to_numpy()
    # ---- previous-day high/low from the broker's completed D1 bars
    d1 = md.d1.copy().reset_index(drop=True)
    a1 = asof_htf(m["T"], d1, 1440, ["high", "low"])
    m["pdh"] = a1["high"].to_numpy()
    m["pdl"] = a1["low"].to_numpy()
    # ---- Asian range (London-local 00:00-07:00) for the current London date
    ld = london_date(pd.DatetimeIndex(m["time"])).to_numpy()
    m["ld"] = ld
    asia_bar = (label_sessions(pd.DatetimeIndex(m["time"])).to_numpy() == "ASIA")
    m["_ah"] = np.where(asia_bar, m["high"], np.nan)
    m["_al"] = np.where(asia_bar, m["low"], np.nan)
    g = m.groupby("ld")
    m["asia_high"] = g["_ah"].cummax()
    m["asia_low"] = g["_al"].cummin()
    m["asia_high"] = m.groupby("ld")["asia_high"].ffill()
    m["asia_low"] = m.groupby("ld")["asia_low"].ffill()
    m["asia_done"] = (~asia_bar) & m["asia_high"].notna()
    return m


class Strategy(ABC):
    name: ClassVar[str]
    version: ClassVar[str] = "1.0"
    strategy_id: ClassVar[str]
    signal_tf: ClassVar[str] = "M15"      # timeframe whose bar-close triggers evaluation
    status: ClassVar[str] = "experimental"

    def __init__(self, **params):
        self.params = {**self.default_params(), **params}

    @classmethod
    @abstractmethod
    def default_params(cls) -> dict: ...

    @abstractmethod
    def generate(self, md: MarketData) -> pd.DataFrame:
        """Return signals (SIGNAL_COLUMNS). 'time' is the decision time (bar close)."""

    @abstractmethod
    def exit_spec(self) -> ExitSpec: ...

    def label(self) -> str:
        return f"{self.strategy_id}:{self.params}"


def empty_signals() -> pd.DataFrame:
    return pd.DataFrame(columns=SIGNAL_COLUMNS)


def finalize(rows: list[dict]) -> pd.DataFrame:
    if not rows:
        return empty_signals()
    df = pd.DataFrame(rows)
    for c in SIGNAL_COLUMNS:
        if c not in df:
            df[c] = None
    return df[SIGNAL_COLUMNS].sort_values("time").reset_index(drop=True)
