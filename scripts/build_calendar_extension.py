"""Builds data/calendar/us_news_calendar_extension.csv and COVERAGE.json from OFFICIAL schedule pages read on 2026-11-24.
Nothing here is inferred: every row is a date printed by BLS (NFP, CPI, with 08:30 AM Eastern as printed) or the Federal Reserve
(FOMC meeting dates; statement time and press conference are NOT published on that page, so the time is left blank).
ISM release dates for 2026-11-11 onward are NOT published on any readable official page, so NO ISM rows are created.
The original calendar (frozen, in the old project) is copied unchanged to us_news_calendar_base.csv."""
import hashlib
import json
import shutil
from datetime import date
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

ROOT = Path(r"C:\GOLD_UNIFIED")
CAL = ROOT / "data" / "calendar"
CAL.mkdir(parents=True, exist_ok=True)
OLD = Path(r"C:\Users\user\OneDrive\Desktop\fresh development\data\calendar\US_NEWS_CALENDAR_2014_2026.csv")
shutil.copyfile(OLD, CAL / "us_news_calendar_base.csv")
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert sha(OLD) == sha(CAL / "us_news_calendar_base.csv")

NFP = ["2026-12-04", "2027-01-08", "2027-02-05", "2027-03-05", "2027-04-02", "2027-05-07", "2027-06-04", "2027-07-02", "2027-08-06", "2027-09-03", "2027-10-08", "2027-11-05", "2027-12-03"]
CPI = ["2026-12-10", "2027-01-13", "2027-02-11", "2027-03-10", "2027-04-13", "2027-05-12", "2027-06-10", "2027-07-14", "2027-08-11", "2027-09-14", "2027-10-14", "2027-11-10", "2027-12-10"]
FOMC_LAST_DAY = ["2026-12-09", "2027-01-27", "2027-03-17", "2027-04-28", "2027-06-09", "2027-07-28", "2027-09-15", "2027-10-27", "2027-11-17"]
# weekday names as PRINTED on the BLS annual pages (the 2026 page and the 2027 page), used only to cross-check the transcription
PRINTED_WEEKDAY = {"2026-12-04": "Friday", "2026-12-10": "Thursday", "2027-01-08": "Friday", "2027-01-13": "Wednesday", "2027-02-05": "Friday", "2027-02-11": "Thursday",
                   "2027-03-05": "Friday", "2027-03-10": "Wednesday", "2027-04-02": "Friday", "2027-04-13": "Tuesday", "2027-05-07": "Friday", "2027-05-12": "Wednesday",
                   "2027-06-04": "Friday", "2027-06-10": "Thursday", "2027-07-02": "Friday", "2027-07-14": "Wednesday", "2027-08-06": "Friday", "2027-08-11": "Wednesday",
                   "2027-09-03": "Friday", "2027-09-14": "Tuesday", "2027-10-08": "Friday", "2027-10-14": "Thursday", "2027-11-05": "Friday", "2027-11-10": "Wednesday",
                   "2027-12-03": "Friday", "2027-12-10": "Friday"}
for d, w in PRINTED_WEEKDAY.items():
    assert date.fromisoformat(d).strftime("%A") == w, f"weekday mismatch for {d}: calendar says {date.fromisoformat(d).strftime('%A')}, page printed {w}"
for d in FOMC_LAST_DAY:                       # FOMC meetings end Tue/Wed; the statement is issued on the last day
    assert date.fromisoformat(d).weekday() in (1, 2), d

ET, UTC, IST = ZoneInfo("America/New_York"), ZoneInfo("UTC"), ZoneInfo("Asia/Kolkata")
rows = []
BLS = "https://www.bls.gov/schedule/news_release/{}.htm | https://www.bls.gov/schedule/{}/home.htm"
for kind, dates, page in (("NFP", NFP, "empsit"), ("CPI", CPI, "cpi")):
    for d in dates:
        t = pd.Timestamp(f"{d} 08:30", tz=ET)
        rows.append(dict(event_id=f"{kind}_{d.replace('-', '')}_0830", event_type=kind, reference="BLS schedule", date_et=d, time_et="08:30", datetime_et=t.isoformat(),
                         datetime_utc=t.tz_convert(UTC).isoformat(), datetime_ist=t.tz_convert(IST).isoformat(), time_known=True,
                         verification_status="OFFICIAL_SCHEDULE_FETCHED", usable_for_backtest=False, source_url=BLS.format(page, d[:4]),
                         notes="date and 08:30 AM printed by BLS (annual page: all times Eastern); schedule as published 2026-11-24; may change"))
for d in FOMC_LAST_DAY:
    conf = "CONFIRMED_MEETING" if d.startswith("2026") else "TENTATIVE_MEETING"
    rows.append(dict(event_id=f"FOMC_STATEMENT_{d.replace('-', '')}_NOTIME", event_type="FOMC_STATEMENT", reference=f"FOMC last meeting day {d}", date_et=d, time_et="",
                     datetime_et="", datetime_utc="", datetime_ist="", time_known=False, verification_status="OFFICIAL_DATE_TIME_UNPUBLISHED_" + conf,
                     usable_for_backtest=False, source_url="https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm",
                     notes="meeting dates printed by the Federal Reserve (page last updated 2026-11-18); statement time and press conference NOT printed; whole ET day treated as a blackout; 2027 dates tentative per the page"))
ext = pd.DataFrame(rows)
ext.to_csv(CAL / "us_news_calendar_extension.csv", index=False)

base = pd.read_csv(CAL / "us_news_calendar_base.csv")
last_verified = {k: str(pd.to_datetime(g.datetime_utc).max()) for k, g in base.groupby("event_type")}
cov = {
    "retrieved": "2026-11-24",
    "sources": ["https://www.bls.gov/schedule/news_release/empsit.htm", "https://www.bls.gov/schedule/news_release/cpi.htm", "https://www.bls.gov/schedule/2026/home.htm",
                "https://www.bls.gov/schedule/2027/home.htm", "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm (page last update 2026-11-18)",
                "https://www.prnewswire.com/news/institute-for-supply-management/ (no future ISM dates printed)", "ISM site: login-gated, not readable"],
    "families": {
        "NFP": {"verified_through": "2027-12-03", "complete": True, "basis": "BLS release schedule (date and time printed)"},
        "CPI": {"verified_through": "2027-12-10", "complete": True, "basis": "BLS release schedule (date and time printed)"},
        "FOMC_STATEMENT": {"verified_through": "2026-12-09", "tentative_through": "2027-11-17", "complete": True,
                           "basis": "Fed meeting dates; statement time unpublished, whole-day blackout; 2027 tentative"},
        "ISM_MANUFACTURING": {"verified_through": last_verified.get("ISM_MANUFACTURING"), "complete": False, "basis": "no ISM date after the last verified release is published on a readable official page"},
        "ISM_SERVICES": {"verified_through": last_verified.get("ISM_SERVICES"), "complete": False, "basis": "same"},
    },
    "base_sha256": sha(CAL / "us_news_calendar_base.csv"), "extension_sha256": sha(CAL / "us_news_calendar_extension.csv"),
    "refresh_rule": "re-read the official pages at least weekly; alert when a complete family has fewer than 30 days of coverage left",
}
(CAL / "COVERAGE.json").write_text(json.dumps(cov, indent=1), encoding="utf-8")
print("extension rows:", len(ext), "| by type:", ext.event_type.value_counts().to_dict())
print("ISM last verified:", cov["families"]["ISM_MANUFACTURING"]["verified_through"], cov["families"]["ISM_SERVICES"]["verified_through"])
