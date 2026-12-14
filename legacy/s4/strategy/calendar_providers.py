"""Economic-calendar provider abstraction.

Compliance note: forexfactory.com's terms prohibit scraping the website, so this project NEVER scrapes its HTML.
`FairEconomyProvider` reads the published machine-readable weekly JSON export that mirrors that calendar
(nfs.faireconomy.media). Its licence terms are the operator's responsibility to confirm; to swap in any licensed source
implement `CalendarProvider.fetch()` (see `CsvProvider`) - nothing else in the system depends on the vendor.

Every event carries: name, currency, impact, scheduled time (UTC + original timezone offset), data source, last update.
"""
from __future__ import annotations

import json
import logging
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from data.timezone import IST, utc_to_server

log = logging.getLogger(__name__)
CACHE_DIR = Path(__file__).resolve().parents[1] / "runtime"


@dataclass(frozen=True)
class CalendarEvent:
    name: str
    currency: str
    impact: str                 # High | Medium | Low
    time_utc: pd.Timestamp
    source: str
    last_update: pd.Timestamp   # when the provider last refreshed this data (UTC)
    source_tz: str = "UTC"      # timezone/offset the provider published the time in
    tier: str = ""              # filled by classify()

    @property
    def time_ist(self) -> pd.Timestamp:
        return self.time_utc.tz_convert(IST)

    @property
    def time_server(self) -> pd.Timestamp:
        """Broker server wall-clock time (Europe/Athens), naive."""
        return utc_to_server(pd.DatetimeIndex([self.time_utc]))[0]

    @property
    def key(self) -> str:
        return f"{self.currency}|{self.name}|{self.time_utc.isoformat()}"


@dataclass
class CalendarSnapshot:
    events: list[CalendarEvent]
    source: str
    last_update: pd.Timestamp
    total_rows: int = 0
    invalid_rows: int = 0
    error: str = ""

    @property
    def invalid_fraction(self) -> float:
        return self.invalid_rows / self.total_rows if self.total_rows else 1.0

    @property
    def span(self) -> tuple[pd.Timestamp, pd.Timestamp] | None:
        if not self.events:
            return None
        t = [e.time_utc for e in self.events]
        return min(t), max(t)


class CalendarProvider(ABC):
    name = "abstract"

    @abstractmethod
    def fetch(self) -> CalendarSnapshot:
        """Return a snapshot; MUST NOT raise - report problems via `error`/`invalid_rows`."""


def _parse_row(x: dict, source: str, updated: pd.Timestamp):
    """Returns CalendarEvent or None (invalid / missing information)."""
    try:
        title, cur, imp, date = x.get("title"), x.get("country") or x.get("currency"), x.get("impact"), x.get("date")
        if not title or not cur or not imp or not date:
            return None
        ts = pd.Timestamp(date)
        if ts.tzinfo is None:                       # a calendar time without timezone is ambiguous -> invalid, never guess
            return None
        tz = str(ts.tzinfo)
        return CalendarEvent(str(title).strip(), str(cur).strip().upper(), str(imp).strip().title(), ts.tz_convert("UTC"), source, updated, tz)
    except Exception:
        return None


class FairEconomyProvider(CalendarProvider):
    """Weekly calendar JSON (this week + next week). Refresh at most hourly (server cache-control is 60 s)."""
    name = "faireconomy-ff-json"
    URLS = ["https://nfs.faireconomy.media/ff_calendar_thisweek.json", "https://nfs.faireconomy.media/ff_calendar_nextweek.json"]

    def __init__(self, http=None, cache_path: Path | None = None, min_interval_s: int = 3600):
        self.http, self.min_interval, self._last = http, min_interval_s, 0.0
        self.cache_path = cache_path or CACHE_DIR / "calendar_cache.json"
        self._cached: CalendarSnapshot | None = None

    def _session(self):
        if self.http is not None:
            return self.http
        import requests
        return requests

    def fetch(self) -> CalendarSnapshot:
        if self._cached is not None and time.time() - self._last < self.min_interval:
            return self._cached
        rows, errs, hdr_updates = [], [], []
        sess = self._session()
        for i, url in enumerate(self.URLS):
            try:
                r = sess.get(url, timeout=15, headers={"User-Agent": "xauusd-research-client/1.0"})
                if r.status_code == 200:
                    rows += r.json()
                    lm = getattr(r, "headers", {}).get("last-modified") if hasattr(r, "headers") else None
                    if lm:
                        hdr_updates.append(pd.Timestamp(lm).tz_convert("UTC") if pd.Timestamp(lm).tzinfo else pd.Timestamp(lm, tz="UTC"))
                elif i == 0:                          # next-week file may legitimately not exist yet
                    errs.append(f"HTTP {r.status_code}")
            except Exception as e:
                if i == 0:
                    errs.append(type(e).__name__)
        now = pd.Timestamp.now(tz="UTC")
        if rows:
            upd = max(hdr_updates) if hdr_updates else now
            events = [e for e in (_parse_row(x, self.name, upd) for x in rows) if e is not None]
            snap = CalendarSnapshot(events, self.name, upd, total_rows=len(rows), invalid_rows=len(rows) - len(events))
            try:
                self.cache_path.parent.mkdir(parents=True, exist_ok=True)
                self.cache_path.write_text(json.dumps(dict(updated=str(upd), rows=rows)), encoding="utf-8")
            except Exception:
                pass
        else:
            snap = self._from_cache(";".join(errs) or "no data")
        self._cached, self._last = snap, time.time()
        return snap

    def _from_cache(self, err: str) -> CalendarSnapshot:
        try:
            d = json.loads(self.cache_path.read_text(encoding="utf-8"))
            upd = pd.Timestamp(d["updated"])
            events = [e for e in (_parse_row(x, self.name + "(cache)", upd) for x in d["rows"]) if e is not None]
            return CalendarSnapshot(events, self.name + "(cache)", upd, len(d["rows"]), len(d["rows"]) - len(events), error=f"live fetch failed: {err}")
        except Exception:
            return CalendarSnapshot([], self.name, pd.Timestamp("1970-01-01", tz="UTC"), 0, 0, error=f"live fetch failed: {err}; no cache")


class CsvProvider(CalendarProvider):
    """Any licensed calendar exported to CSV: columns name,currency,impact,time (ISO with offset). File mtime = last update."""
    name = "csv"

    def __init__(self, path: str | Path):
        self.path = Path(path)

    def fetch(self) -> CalendarSnapshot:
        try:
            df = pd.read_csv(self.path)
            upd = pd.Timestamp(self.path.stat().st_mtime, unit="s", tz="UTC")
            rows = [dict(title=r.get("name"), country=r.get("currency"), impact=r.get("impact"), date=r.get("time")) for r in df.to_dict("records")]
            ev = [e for e in (_parse_row(x, f"csv:{self.path.name}", upd) for x in rows) if e is not None]
            return CalendarSnapshot(ev, self.name, upd, len(rows), len(rows) - len(ev))
        except Exception as e:
            return CalendarSnapshot([], self.name, pd.Timestamp("1970-01-01", tz="UTC"), 0, 0, error=f"{type(e).__name__}: {e}")


class RuleProvider(CalendarProvider):
    """Historical PROXY calendar for backtests (see hypothesis_registry A5): NFP+unemployment (first Friday 08:30 ET),
    ISM manufacturing (first business day 10:00 ET), ISM services (third business day 10:00 ET), weekly claims (Thursday 08:30 ET).
    Cannot reconstruct CPI/FOMC/PCE/GDP/retail sales/Fed speeches."""
    name = "rule-proxy"

    def __init__(self, start, end, include_claims: bool = False):
        self.start, self.end, self.claims = pd.Timestamp(start), pd.Timestamp(end), include_claims

    def fetch(self) -> CalendarSnapshot:
        from zoneinfo import ZoneInfo
        NY = ZoneInfo("America/New_York")
        upd = pd.Timestamp.now(tz="UTC")
        ev = []
        def add(d, h, m, name, imp):
            t = pd.Timestamp(d.year, d.month, d.day, h, m, tz=NY)
            ev.append(CalendarEvent(name, "USD", imp, t.tz_convert("UTC"), self.name, upd, "America/New_York"))
        for month in pd.period_range(self.start, self.end, freq="M"):
            bdays = pd.bdate_range(month.start_time, month.end_time)
            if len(bdays) >= 3:
                add(bdays[0], 10, 0, "ISM Manufacturing PMI (rule)", "High")
                add(bdays[2], 10, 0, "ISM Services PMI (rule)", "High")
            fr = [d for d in bdays if d.day_of_week == 4 and d.day <= 7]
            if fr:
                add(fr[0], 8, 30, "Non-Farm Employment Change (rule)", "High")
                add(fr[0], 8, 30, "Unemployment Rate (rule)", "High")
        if self.claims:
            for d in pd.date_range(self.start, self.end, freq="W-THU"):
                add(d, 8, 30, "Unemployment Claims (rule)", "Medium")
        ev = [e for e in ev if self.start <= e.time_utc.tz_localize(None) <= self.end]
        return CalendarSnapshot(sorted(ev, key=lambda e: e.time_utc), self.name, upd, len(ev), 0)


# ----------------------------------------------------------------------------------------- classification
T1_KEYS = ("federal funds rate", "fomc statement", "fomc press conference", "cpi", "non-farm", "nonfarm")
T2_KEYS = ("pce", "unemployment rate", "gdp", "retail sales", "ism ", "speaks", "fomc", "ppi", "jolts", "adp", "consumer confidence", "durable goods")
T3_KEYS = ("unemployment claims", "jobless claims")


def classify(e: CalendarEvent) -> str:
    """'T1' (rate decision/statement/presser, CPI, Core CPI, NFP) | 'T2' (other high-impact USD) | 'T3' (claims) | ''."""
    n = e.name.lower()
    if e.currency != "USD":
        return ""
    if any(k in n for k in T3_KEYS):
        return "T3"
    if "fomc" in n and ("minutes" in n or "member" in n):
        return "T2" if e.impact == "High" else ""
    if any(k in n for k in T1_KEYS):
        return "T1"
    if e.impact == "High":
        return "T2"
    return ""
