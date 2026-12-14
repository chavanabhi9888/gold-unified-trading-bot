import pandas as pd
import pytest

from gold_unified.newscal import NewsCalendar

CAL = r"C:\GOLD_UNIFIED\data\calendar"


@pytest.fixture(scope="module")
def cal():
    return NewsCalendar(CAL)


def utc(et_str):
    return pd.Timestamp(et_str, tz="America/New_York").tz_convert("UTC").tz_localize(None)


def test_cpi_window_blocks_and_outside_does_not(cal):
    assert cal.assess(utc("2026-12-10 08:45")).status == "BLACKOUT"          # 15 min after CPI 08:30
    # 10:15 ET is outside CPI's 90-minute window but inside the ISM time-of-day window; ISM dates are unknown -> PARTIAL, never VALID
    assert cal.assess(utc("2026-12-10 10:15")).status == "PARTIAL"
    assert cal.assess(utc("2026-12-10 17:00")).status == "VALID"


def test_nfp_after_old_calendar_end_is_covered(cal):
    assert cal.assess(utc("2026-12-04 08:00")).status == "BLACKOUT"          # 30 min before NFP 08:30
    assert cal.assess(utc("2027-06-04 08:31")).status == "BLACKOUT"


def test_fomc_unpublished_time_blocks_whole_day(cal):
    assert cal.assess(utc("2026-12-09 03:00")).status == "BLACKOUT"
    assert cal.assess(utc("2026-12-09 20:00")).status == "BLACKOUT"
    assert "whole ET day" in cal.assess(utc("2026-12-09 12:00")).reasons[0]


def test_daily_open_entry_is_valid_even_though_ism_dates_are_unpublished(cal):
    a = cal.assess(utc("2026-12-01 17:00"))      # D1 bar open (server 00:00) = 17:00 ET; ISM releases are 10:00 ET
    assert a.status == "VALID" and any("ISM" in r for r in a.reasons)


def test_morning_entry_on_unknown_ism_date_is_partial_not_valid(cal):
    a = cal.assess(utc("2026-12-01 10:00"))
    assert a.status == "PARTIAL"


def test_beyond_all_t1_coverage_is_unverified_when_time_could_matter(cal):
    assert cal.assess(utc("2028-03-01 08:45")).status == "UNVERIFIED"
    # FOMC history contains emergency meetings at 10:00 and 17:00 ET, so no time of day can be excluded once FOMC dates run out
    a = cal.assess(utc("2028-03-01 17:00"))
    assert a.status == "UNVERIFIED" and any("FOMC" in r for r in a.reasons)


def test_tentative_fomc_period_is_covered_but_flagged(cal):
    a = cal.assess(utc("2027-05-10 17:00"))
    assert a.status == "VALID" and any("TENTATIVE" in r for r in a.reasons)
    assert cal.assess(utc("2027-01-27 15:00")).status == "BLACKOUT"         # tentative FOMC statement day blocks the whole ET day


def test_history_still_works(cal):
    assert cal.assess(utc("2025-01-10 08:35")).status == "BLACKOUT"         # an NFP day in the verified base calendar
    assert cal.assess(utc("2013-06-01 12:00")).status == "UNVERIFIED"


def test_days_left_reports_t1_families(cal):
    left = cal.days_left(pd.Timestamp("2026-11-24"))
    assert left["NFP"] > 300 and left["CPI"] > 300 and left["FOMC"] > 10
