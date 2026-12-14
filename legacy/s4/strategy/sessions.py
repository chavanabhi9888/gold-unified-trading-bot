"""DST-correct trading-session labelling for gold.

Sessions are defined in the *local* time of the relevant financial centre so they stay aligned
with real market behaviour through daylight-saving changes:

  ASIA     00:00-07:00 London local   (Tokyo/Sydney/Shanghai liquidity, typically the quiet range)
  LONDON   07:00-NY 08:00             (London open until New York open)
  OVERLAP  08:00-11:30 New York local (London + NY both active; highest gold volume)
  NY_PM    11:30-17:00 New York local (US afternoon; London closed)
  OFF      17:00 NY - 00:00 London    (rollover / thin liquidity)
"""
from __future__ import annotations

import numpy as np
import pandas as pd

LONDON = "Europe/London"
NEWYORK = "America/New_York"
SESSIONS = ["ASIA", "LONDON", "OVERLAP", "NY_PM", "OFF"]
SESSION_PRETTY = {"ASIA": "Asian", "LONDON": "London", "OVERLAP": "London / New York Overlap",
                  "NY_PM": "New York (PM)", "OFF": "Off-hours / Rollover"}


def label_sessions(utc_times: pd.DatetimeIndex) -> pd.Series:
    t = pd.DatetimeIndex(utc_times)
    if t.tz is None:
        t = t.tz_localize("UTC")
    ldn = t.tz_convert(LONDON)
    ny = t.tz_convert(NEWYORK)
    ldn_min = ldn.hour * 60 + ldn.minute
    ny_min = ny.hour * 60 + ny.minute
    out = np.full(len(t), "OFF", dtype=object)
    out[(ldn_min >= 0) & (ldn_min < 7 * 60)] = "ASIA"
    out[(ldn_min >= 7 * 60) & (ny_min < 8 * 60) & (ny_min >= 0) & (ldn_min < 16 * 60)] = "LONDON"
    out[(ny_min >= 8 * 60) & (ny_min < 11 * 60 + 30)] = "OVERLAP"
    out[(ny_min >= 11 * 60 + 30) & (ny_min < 17 * 60)] = "NY_PM"
    return pd.Series(out)


def session_of(ts: pd.Timestamp) -> str:
    return label_sessions(pd.DatetimeIndex([ts])).iloc[0]


def london_date(utc_times: pd.DatetimeIndex) -> pd.Series:
    """Calendar date in London local time (the 'Asian day' anchor)."""
    t = pd.DatetimeIndex(utc_times)
    if t.tz is None:
        t = t.tz_localize("UTC")
    return pd.Series(t.tz_convert(LONDON).normalize().tz_localize(None))
