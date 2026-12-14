"""Cheap, standard-library-only decision of whether anything needs doing right now. This is what lets the demo bot SLEEP:
when no demo position is open and no strategy bar has just closed, a tick only reads a few lines of config and the ledger and exits in well under a second,
without importing pandas, MetaTrader5 or matplotlib."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

ATHENS = ZoneInfo("Europe/Athens")                       # XM server time
DELAY_S = {"M5": 4, "M15": 20, "H4": 60, "D1": 120}     # wait this long after a bar closes before reading data
# forward_h4b only trades a breakout within 3 hours after the London range (07:00-08:00 UTC) and the New York range (13:30-14:30 UTC); M5 candles are checked only then (plus a 5-minute margin).
M5_WINDOWS_UTC = ((8 * 60, 11 * 60 + 5), (14 * 60 + 30, 17 * 60 + 35))
NEW_YORK = ZoneInfo("America/New_York")


def m5_windows(now_utc: datetime, long: bool = False) -> tuple:
    """The minutes of the UTC day in which M5 candles are checked. long (owner, 3 Dec 2026): London until the New York range starts, New York until 16:00 New York time (plus 5 minutes)."""
    if not long:
        return M5_WINDOWS_UTC
    end = now_utc.astimezone(timezone.utc).replace(hour=18, minute=0, second=0, microsecond=0).astimezone(NEW_YORK).replace(hour=16, minute=0).astimezone(timezone.utc)
    return ((8 * 60, 13 * 60 + 35), (14 * 60 + 30, end.hour * 60 + end.minute + 5))


def in_m5_window(now_utc: datetime, long: bool = False) -> bool:
    n = now_utc.astimezone(timezone.utc)
    m = n.hour * 60 + n.minute
    return any(a <= m <= b for a, b in m5_windows(now_utc, long))


def market_open(now_utc: datetime) -> bool:
    """FX / gold / index CFDs: closed from Friday 22:00 UTC to Sunday 22:00 UTC (crypto is not traded by the demo list)."""
    n = now_utc.astimezone(timezone.utc)
    d, h = n.weekday(), n.hour
    return not (d == 5 or (d == 4 and h >= 22) or (d == 6 and h < 22))


def last_close(now_utc: datetime, tf: str) -> datetime:
    """Most recent bar close for the timeframe, as a server-time (naive-free, tz-aware) datetime."""
    s = now_utc.astimezone(ATHENS)
    if tf == "M5":
        return s.replace(minute=s.minute - s.minute % 5, second=0, microsecond=0)
    if tf == "M15":
        return s.replace(minute=s.minute - s.minute % 15, second=0, microsecond=0)
    if tf == "H4":
        return s.replace(hour=s.hour - s.hour % 4, minute=0, second=0, microsecond=0)
    return s.replace(hour=0, minute=0, second=0, microsecond=0)


def due_timeframes(enabled_tfs: set, now_utc: datetime, last_processed: dict, m5_long: bool = False) -> list[str]:
    """Timeframes whose latest bar has closed (plus a short delay) and has not been processed yet. last_processed: tf -> ISO of the bar close handled."""
    if not market_open(now_utc):
        return []
    due = []
    for tf in sorted(enabled_tfs):
        if tf == "M5" and not in_m5_window(now_utc, m5_long):
            continue
        close = last_close(now_utc, tf)
        if now_utc >= close + timedelta(seconds=DELAY_S[tf]) and last_processed.get(tf) != close.isoformat():
            due.append(tf)
    return due
