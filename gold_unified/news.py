"""USD news blackout for ENTRIES (plan MB-v1.0): T1 events 30 min before to 90 min after, T2 30/30.
T1 = NFP, CPI, FOMC statement, FOMC press conference; T2 = ISM manufacturing / services (the calendar's event types)."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

T1 = {"NFP", "CPI", "FOMC_STATEMENT", "FOMC_PRESS_CONFERENCE"}
T2 = {"ISM_MANUFACTURING", "ISM_SERVICES"}
WINDOWS = {"T1": (30, 90), "T2": (30, 30)}      # (minutes before, minutes after)


class NewsBlackout:
    def __init__(self, calendar_csv: str | Path):
        d = pd.read_csv(calendar_csv)
        d = d[d["usable_for_backtest"].astype(str).str.lower() == "true"]
        starts, ends = [], []
        for _, r in d.iterrows():
            tier = "T1" if r["event_type"] in T1 else "T2" if r["event_type"] in T2 else None
            if tier is None:
                continue
            t = pd.Timestamp(r["datetime_utc"]).tz_convert("UTC").tz_localize(None)
            pre, post = WINDOWS[tier]
            starts.append(t - pd.Timedelta(minutes=pre))
            ends.append(t + pd.Timedelta(minutes=post))
        order = np.argsort(np.array(starts, dtype="datetime64[ns]"))
        self.starts = np.array(starts, dtype="datetime64[ns]")[order]
        self.ends = np.array(ends, dtype="datetime64[ns]")[order]
        self.first = self.starts[0] if len(self.starts) else None
        self.last = self.ends.max() if len(self.ends) else None

    def blocked(self, ts_utc_naive: np.datetime64) -> bool:
        """True if the instant falls inside any blackout window (windows may overlap)."""
        i = np.searchsorted(self.starts, ts_utc_naive, side="right")
        if i == 0:
            return False
        return bool((self.ends[:i] >= ts_utc_naive).any())

    def covers(self, ts_utc_naive: np.datetime64) -> bool:
        return self.first is not None and self.first <= ts_utc_naive <= self.last
