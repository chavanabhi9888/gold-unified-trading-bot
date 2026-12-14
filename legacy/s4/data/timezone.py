"""Broker server-time <-> UTC <-> IST conversion.

MT5 returns bar/tick times as *server wall-clock time encoded as a UTC epoch*.
Verified empirically for XM (XMGlobal-MT5 9): server = Europe/Athens, i.e. UTC+2 in EU winter
and UTC+3 in EU summer time (EU DST dates, NOT US dates). Evidence (2015-2026 M15 data):
  * gold's weekly open is Mon 01:00 server in normal weeks but Mon 00:00 server in the ~3
    weeks/yr where US DST is on and EU DST is off (41 of 41 such weeks);
  * the US 08:30 data volume peak sits at 15:30 server normally and at 14:30 in those weeks.
See RESEARCH_REPORT.md section 1 / ledger E000.

The rule is a parameter ("us", "eu", or a fixed offset) so it can be re-verified.
"""
from __future__ import annotations

from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

IST = ZoneInfo("Asia/Kolkata")
UTC = ZoneInfo("UTC")
NY = ZoneInfo("America/New_York")
ATHENS = ZoneInfo("Europe/Athens")

DEFAULT_RULE = "eu"


def server_offset_hours(utc_index: pd.DatetimeIndex, rule: str = DEFAULT_RULE) -> np.ndarray:
    """Server offset from UTC (hours) at each UTC instant."""
    idx = pd.DatetimeIndex(utc_index)
    if idx.tz is None:
        idx = idx.tz_localize("UTC")
    if rule == "us":
        off = idx.tz_convert(NY).map(lambda t: t.utcoffset().total_seconds() / 3600).to_numpy()
        return off + 7.0
    if rule == "eu":
        return idx.tz_convert(ATHENS).map(lambda t: t.utcoffset().total_seconds() / 3600).to_numpy()
    if rule.startswith("fixed:"):
        return np.full(len(idx), float(rule.split(":")[1]))
    raise ValueError(rule)


def server_to_utc(server_naive: pd.DatetimeIndex | pd.Series, rule: str = DEFAULT_RULE) -> pd.DatetimeIndex:
    """Convert naive server wall-clock timestamps to tz-aware UTC.

    Tries the standard offset (UTC+2) first and the DST offset (UTC+3) second, keeping the
    candidate whose own offset rule is self-consistent. Ambiguity only exists in the one
    hour around a DST change, which never falls inside gold's trading week (Sat/Sun 03:00-04:00).
    """
    s = pd.DatetimeIndex(server_naive)
    if s.tz is not None:
        s = s.tz_localize(None)
    s = s.as_unit("ns")  # pandas>=2 may hand us datetime64[s]; asi8 below assumes ns
    cand_std = (s - pd.Timedelta(hours=2)).tz_localize("UTC")
    cand_dst = (s - pd.Timedelta(hours=3)).tz_localize("UTC")
    ok_std = server_offset_hours(cand_std, rule) == 2.0
    out = np.where(ok_std, cand_std.asi8, cand_dst.asi8)
    return pd.DatetimeIndex(out.astype("datetime64[ns]")).tz_localize("UTC")


def utc_to_server(utc: pd.DatetimeIndex, rule: str = DEFAULT_RULE) -> pd.DatetimeIndex:
    idx = pd.DatetimeIndex(utc)
    if idx.tz is None:
        idx = idx.tz_localize("UTC")
    off = server_offset_hours(idx, rule)
    return (idx.tz_convert("UTC").tz_localize(None).as_unit("ns") + pd.to_timedelta(off, unit="h"))


def to_ist(utc: pd.DatetimeIndex | pd.Timestamp):
    if isinstance(utc, pd.Timestamp):
        t = utc if utc.tzinfo else utc.tz_localize("UTC")
        return t.tz_convert(IST)
    idx = pd.DatetimeIndex(utc)
    if idx.tz is None:
        idx = idx.tz_localize("UTC")
    return idx.tz_convert(IST)


def fmt_ist(ts: pd.Timestamp) -> str:
    t = to_ist(ts)
    hour12 = t.hour % 12 or 12
    return f"{t.day} {t.strftime('%b %Y')}, {hour12}:{t.minute:02d} {'AM' if t.hour < 12 else 'PM'} IST"


def epoch_to_server_ts(epoch: int | float) -> pd.Timestamp:
    """MT5 epoch -> naive server wall-clock Timestamp."""
    return pd.Timestamp(epoch, unit="s")


def epoch_to_utc(epoch: int | float, rule: str = DEFAULT_RULE) -> pd.Timestamp:
    return server_to_utc(pd.DatetimeIndex([epoch_to_server_ts(epoch)]), rule)[0]
