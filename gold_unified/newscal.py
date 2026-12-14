"""US news calendar with explicit COVERAGE and an entry-time assessment. Never invents events.

Inputs (data/calendar): us_news_calendar_base.csv (frozen original), us_news_calendar_extension.csv (official schedule rows), COVERAGE.json.
Windows (plan MB-v1.0): T1 (NFP, CPI, FOMC) 30 min before to 90 min after; T2 (ISM) 30 / 30. A row whose time is unpublished blocks the whole Eastern day.

assess(entry_instant) returns one of
  BLACKOUT    the entry falls inside a window                        -> signal is NOT valid (blocked by news)
  VALID       every family is covered for that date, OR the family's dates are unknown but its verified historical release time-of-day
              window cannot contain this entry time (derived from the verified past rows, not assumed)
  PARTIAL     only a T2 family (ISM) has unknown dates and the entry time could fall in its time-of-day window
  UNVERIFIED  a T1 family (NFP, CPI, FOMC) has no coverage for that date and the entry time is not provably outside its time-of-day window
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

ET = "America/New_York"
FAMILY = {"NFP": "NFP", "CPI": "CPI", "FOMC_STATEMENT": "FOMC", "FOMC_PRESS_CONFERENCE": "FOMC", "ISM_MANUFACTURING": "ISM", "ISM_SERVICES": "ISM"}
WINDOW = {"NFP": (30, 90), "CPI": (30, 90), "FOMC": (30, 90), "ISM": (30, 30)}
TIER1 = {"NFP", "CPI", "FOMC"}


@dataclass
class Assessment:
    status: str
    reasons: list = field(default_factory=list)


class NewsCalendar:
    def __init__(self, cal_dir: str | Path):
        d = Path(cal_dir)
        self.cov = json.loads((d / "COVERAGE.json").read_text(encoding="utf-8"))
        base = pd.read_csv(d / "us_news_calendar_base.csv")
        ext = pd.read_csv(d / "us_news_calendar_extension.csv")
        base = base[~base["verification_status"].astype(str).str.startswith("UNVERIFIED_INFERRED")].copy()
        base["time_known"] = True
        self.events = []                     # (family, start_utc_naive, end_utc_naive, kind)
        self._tod = {}                       # family -> (min_minutes, max_minutes) of VERIFIED release times in ET
        verified = base[base["verification_status"].astype(str).isin(["VERIFIED", "VERIFIED_MARKET_CORROBORATED"])]
        for fam, g in verified.groupby(verified["event_type"].map(FAMILY)):
            t = pd.to_datetime(g["datetime_et"], utc=True).dt.tz_convert(ET)
            mins = t.dt.hour * 60 + t.dt.minute
            self._tod[fam] = (int(mins.min()), int(mins.max()))
        for df in (base, ext):
            for _, r in df.iterrows():
                fam = FAMILY.get(r["event_type"])
                if fam is None:
                    continue
                pre, post = WINDOW[fam]
                if bool(r["time_known"]) and isinstance(r["datetime_utc"], str) and r["datetime_utc"]:
                    t = pd.Timestamp(r["datetime_utc"]).tz_convert("UTC").tz_localize(None)
                    self.events.append((fam, t - pd.Timedelta(minutes=pre), t + pd.Timedelta(minutes=post), "timed"))
                else:
                    day = pd.Timestamp(r["date_et"]).tz_localize(ET)
                    s, e = day.tz_convert("UTC").tz_localize(None), (day + pd.Timedelta(days=1)).tz_convert("UTC").tz_localize(None)
                    self.events.append((fam, s, e, "whole ET day (time unpublished)"))
        self.first = pd.Timestamp("2014-01-02")
        fam_cov, ver_end = {}, {}
        for k, v in self.cov["families"].items():
            f = FAMILY[k]
            end = pd.Timestamp(v.get("verified_through") or "1970-01-01").tz_localize(None) if pd.Timestamp(v.get("verified_through") or "1970-01-01").tzinfo is None \
                else pd.Timestamp(v["verified_through"]).tz_convert("UTC").tz_localize(None)
            ver_end[f] = max(ver_end.get(f, pd.Timestamp("1970-01-01")), end.normalize() + pd.Timedelta(days=1))
            tent = v.get("tentative_through")
            tend = pd.Timestamp(tent).normalize() + pd.Timedelta(days=1) if tent else ver_end[f]
            fam_cov[f] = max(fam_cov.get(f, pd.Timestamp("1970-01-01")), ver_end[f], tend)
        self.ver_end = ver_end              # exclusive end of VERIFIED/confirmed coverage per family
        self.cov_end = fam_cov              # exclusive end including tentative official dates
        self.last_event_end = max(e for _, _, e, _ in self.events)

    def _tod_safe(self, fam: str, entry_utc: pd.Timestamp) -> bool:
        """True if the entry's ET time of day is outside [min_release - pre, max_release + post] of the family's verified release times."""
        if fam not in self._tod:
            return False
        et = entry_utc.tz_localize("UTC").tz_convert(ET)
        m = et.hour * 60 + et.minute
        lo, hi = self._tod[fam]
        pre, post = WINDOW[fam]
        return m < lo - pre or m > hi + post

    def assess(self, entry_utc: pd.Timestamp) -> Assessment:
        entry_utc = pd.Timestamp(entry_utc).tz_localize(None) if pd.Timestamp(entry_utc).tzinfo else pd.Timestamp(entry_utc)
        hits = [(f, k) for f, s, e, k in self.events if s <= entry_utc < e]
        if hits:
            return Assessment("BLACKOUT", [f"inside {f} window ({k})" for f, k in hits])
        reasons, t1_gap, t2_gap = [], False, False
        if entry_utc < self.first:
            return Assessment("UNVERIFIED", ["before calendar start 2014-01-02"])
        for fam, end in self.cov_end.items():
            if entry_utc < end:
                if entry_utc >= self.ver_end[fam]:
                    reasons.append(f"{fam}: official dates for this period are TENTATIVE (not yet confirmed)")
                continue
            if self._tod_safe(fam, entry_utc):
                reasons.append(f"{fam}: dates not verified after {(end - pd.Timedelta(days=1)).date()}, but this entry time is outside the family's verified release-time window")
            elif fam in TIER1:
                t1_gap = True
                reasons.append(f"{fam}: no verified dates after {(end - pd.Timedelta(days=1)).date()} and entry time could fall in its window")
            else:
                t2_gap = True
                reasons.append(f"{fam}: no verified dates after {(end - pd.Timedelta(days=1)).date()} and entry time could fall in its window")
        if t1_gap:
            return Assessment("UNVERIFIED", reasons)
        if t2_gap:
            return Assessment("PARTIAL", reasons)
        return Assessment("VALID", reasons or ["all families covered"])

    def days_left(self, today: pd.Timestamp) -> dict:
        """Days of verified coverage left per T1 family (alert when below 30)."""
        return {f: int((end - pd.Timestamp(today).normalize()).days) for f, end in self.cov_end.items() if f in TIER1}
