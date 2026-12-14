"""Shared strategy interface. The SAME class is used for backtest, paper and live: generate() over history, latest_signal() live."""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List, Optional

import numpy as np
import pandas as pd

from scalp_system.config.settings import Settings
from scalp_system.data import sessions
from scalp_system.indicators import library as ind, mtf


@dataclass
class Signal:
    idx: int                      # index of the CLOSED candle on which the signal was generated
    time: pd.Timestamp            # that candle's open time
    side: int                     # +1 buy / -1 sell
    entry_type: str               # "market" (next open) | "limit"
    sl: float                     # structural stop price (chart price)
    confidence: float             # 0..1
    reason: str
    limit_price: Optional[float] = None
    expiry_bars: int = 0
    strategy: str = ""
    meta: dict = field(default_factory=dict)


class MarketData:
    """Entry-timeframe candles plus everything strategies/engine need, all causal."""

    def __init__(self, df: pd.DataFrame, htf: Optional[pd.DataFrame], settings: Settings):
        self.s = settings
        self.df = df.reset_index(drop=True)
        self.t = self.df["time"]
        self.times = self.t.to_numpy()
        self.o, self.h, self.l, self.c = (self.df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
        self.v = self.df["tick_volume"].to_numpy(float)
        self.spread = self.df["spread"].to_numpy(float) * settings.instrument.point        # $/oz recorded by the broker
        self.n = len(self.df)
        self.atr = ind.atr(self.h, self.l, self.c, settings.strategy.atr_period)
        self.day = self.t.dt.floor("D").to_numpy()
        self.window = sessions.trade_window(self.t, settings)
        self.session_label = sessions.label_sessions(self.t, settings)
        self.htf = htf
        self.aux: dict = {}                                   # extra timeframes some strategies need, e.g. {'M15': df}
        self._bias: Optional[np.ndarray] = None
        self._init_costs_and_rollover()

    def bias(self) -> np.ndarray:
        """+1/-1/0 trend of the last CLOSED higher-TF candle aligned to each entry candle (0 if no HTF given)."""
        if self._bias is None:
            if self.htf is None or self.s.strategy.htf_bias == "none":
                self._bias = np.zeros(self.n)
            else:
                v = mtf.align_htf(self.t, self.htf, self.s.data.htf_tf, self.s.data.entry_tf, {"b": mtf.trend_bias(self.htf)})["b"]
                self._bias = np.nan_to_num(v)
        assert self._bias is not None
        return self._bias

    def _init_costs_and_rollover(self):
        c, ro = self.s.costs, self.s.rollover
        raw = self.spread.copy()
        if c.spread_mode == "bar":
            sp = pd.Series(np.where(raw > 0, raw, np.nan)).ffill().fillna(c.spread_floor)   # causal: a zero uses the last real spread
            self.spread_eff = sp.to_numpy()
        else:
            self.spread_eff = np.maximum(raw, c.spread_floor)
        # --- rollover: entry blocked in the last N min before a break; positions flat at the close of the last candle before it ---
        from scalp_system.data.validate import TFMIN
        tfm = TFMIN[self.s.data.entry_tf]
        t = self.t
        open_min = (t.dt.hour * 60 + t.dt.minute).to_numpy()
        h, m = ro.server_time.split(":"); roll_min = (int(h) * 60 + int(m)) % 1440 or 1440
        close_min = open_min + tfm
        to_roll = (roll_min - close_min) % 1440                  # minutes from this candle's close to the rollover
        gap_next = np.r_[(t.iloc[1:].to_numpy() - t.iloc[:-1].to_numpy()) / np.timedelta64(1, "m"), float(tfm)]
        gap_after_close = gap_next - tfm                         # idle minutes between this candle's close and the next open
        brk = gap_after_close >= ro.break_gap_minutes - 1e-9
        # last candle a position may use: its close is within `flatten_buffer` of the rollover, or a break follows it
        self.flatten = (to_roll <= ro.flatten_buffer_minutes) | brk
        self.entry_blocked = (to_roll < ro.block_entries_minutes) | self._near_break(brk, tfm, ro.block_entries_minutes)
        if not ro.enabled:                                          # Phase-1 behaviour (only for the S0 comparison)
            self.flatten = np.zeros(len(t), bool); self.entry_blocked = np.zeros(len(t), bool)

    @staticmethod
    def _near_break(brk, tfm, minutes):
        n = len(brk); k = int(np.ceil(minutes / tfm)); out = np.zeros(n, bool)
        idx = np.flatnonzero(brk)
        for d in range(k):
            j = idx - d
            out[j[j >= 0]] = True
        return out

    def spread_cost(self, i: int) -> float:
        return float(self.spread_eff[i])


class Strategy(ABC):
    name = "base"

    def __init__(self, settings: Settings):
        self.s = settings
        self.cfg = settings.strategy

    @abstractmethod
    def generate(self, data: MarketData) -> List[Signal]:
        """All signals over `data`, each decided at a closed candle (uses bars <= idx only)."""

    def latest_signal(self, data: MarketData) -> Optional[Signal]:
        """Live/paper use: the signal (if any) that fires on the most recent CLOSED candle."""
        sigs = self.generate(data)
        return sigs[-1] if sigs and sigs[-1].idx == data.n - 1 else None
