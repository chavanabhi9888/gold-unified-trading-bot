"""Time-zone / DST tests: XM server time = Europe/Athens (EU DST, not US DST), verified empirically on XM data."""
import pandas as pd

from gold_unified.timezone import IST, server_to_utc


def S(*xs):
    return pd.DatetimeIndex(pd.to_datetime(list(xs))).as_unit("s")


def test_winter_offset_is_utc_plus_2():
    assert server_to_utc(S("2026-01-15 12:00"))[0] == pd.Timestamp("2026-01-15 10:00", tz="UTC")


def test_summer_offset_is_utc_plus_3():
    assert server_to_utc(S("2026-07-15 12:00"))[0] == pd.Timestamp("2026-07-15 09:00", tz="UTC")


def test_eu_dst_not_us_dst_in_mismatch_window():
    assert server_to_utc(S("2026-03-15 12:00"))[0] == pd.Timestamp("2026-03-15 10:00", tz="UTC")   # US DST on, EU off -> still UTC+2
    assert server_to_utc(S("2026-03-30 12:00"))[0] == pd.Timestamp("2026-03-30 09:00", tz="UTC")   # EU DST on -> UTC+3


def test_ist_is_utc_plus_5_30_all_year():
    for ts in ("2026-01-15 10:00", "2026-07-15 10:00"):
        assert pd.Timestamp(ts, tz="UTC").tz_convert(IST).strftime("%H:%M") == "15:30"
