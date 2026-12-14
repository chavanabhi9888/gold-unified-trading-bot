"""Downloads the USD events of the ForexFactory calendar (this week and next week) for the dashboard: actual, forecast and previous, as the site shows them.
A SEPARATE step from the web server (which only reads the saved file). Sends plain GET requests that name themselves honestly; writes ONLY reports\\trade_charts\\ff_calendar.json.
Source: the event data embedded in the calendar page. If the page cannot be read (layout change, refusal), no attempt is made to get around it: the last good copy is kept, and when that is
more than a day old the public weekly export is used instead (no actual values, current week only).
live_prices.py calls refresh() every minute. It downloads once an hour, or every 5 minutes while a just-released USD figure is still missing.
Usage: python ff_calendar.py [--force]"""
from __future__ import annotations

import json
import re
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from gold_unified import atomic  # noqa: E402

PAGE = "https://www.forexfactory.com/calendar?week="
FEED = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
WEEKS = ("this", "next")
OUT = ROOT / "reports" / "trade_charts" / "ff_calendar.json"
EVERY_S = 3600          # refresh a good copy once an hour
WAITING_S = 300         # ... every 5 minutes while a released figure has no actual yet
RETRY_S = 600           # after a failure wait 10 minutes
KEEP_PAGE_S = 86400     # a page copy (with actuals) is preferred to the export for this long


def _load(f: Path) -> dict:
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _get(url: str) -> str:
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "calendar-reader/1.0"}), timeout=25) as r:
        return r.read().decode("utf-8", "replace")


def parse_page(html: str) -> list[dict]:
    """The USD events embedded in a calendar page."""
    decoder, out = json.JSONDecoder(), {}
    for m in re.finditer(r'\{"id":\d+,"ebaseId":', html):
        e, _ = decoder.raw_decode(html, m.start())
        if e.get("currency") != "USD":
            continue
        out[e["id"]] = dict(title=str(e.get("name") or ""), country="USD", date=datetime.fromtimestamp(int(e["dateline"]), timezone.utc).isoformat(timespec="seconds"),
                            impact=str(e.get("impactName") or "").title(), actual=str(e.get("actual") or ""), forecast=str(e.get("forecast") or ""), previous=str(e.get("previous") or ""),
                            better=int(e.get("actualBetterWorse") or 0), timed=not e.get("timeMasked"), label=str(e.get("timeLabel") or ""))
    return list(out.values())


def download_page() -> list[dict]:
    rows = []
    for week in WEEKS:
        found = parse_page(_get(PAGE + week))
        if not found:
            raise ValueError(f"no USD events found for week={week}")
        rows += found
    return sorted(rows, key=lambda x: x["date"])


def download_export() -> list[dict]:
    rows = json.loads(_get(FEED))
    out = [{k: str(x.get(k) or "") for k in ("title", "country", "date", "impact", "forecast", "previous")} for x in rows if x.get("country") == "USD"]
    if not out:
        raise ValueError("empty or unexpected calendar")
    return out


def waiting_for_actual(events: list, now: datetime) -> bool:
    """A High or Medium figure released in the last 3 hours whose actual is not saved yet."""
    for e in events:
        if "actual" not in e or e["actual"] or not (e.get("forecast") or e.get("previous")) or e.get("impact") not in ("High", "Medium"):
            continue
        try:
            if 0 <= (now - datetime.fromisoformat(e["date"])).total_seconds() <= 10800:
                return True
        except (KeyError, ValueError):
            pass
    return False


def refresh(force: bool = False, out: Path | None = None, now: datetime | None = None) -> str:
    """'fresh' (nothing to do), 'updated' or 'failed'. A failed download keeps the last good events."""
    out, now = out or OUT, now or datetime.now(timezone.utc)
    old = _load(out)

    def age(key: str) -> float:
        try:
            return (now - datetime.fromisoformat(old[key])).total_seconds()
        except (KeyError, TypeError, ValueError):
            return float("inf")

    every = WAITING_S if waiting_for_actual(old.get("events") or [], now) else EVERY_S
    if not force and (age("updated") < every or age("tried") < min(every, RETRY_S)):
        return "fresh"
    stamp = now.isoformat(timespec="seconds")
    new, result = dict(old, tried=stamp), "failed"
    try:
        new, result = dict(updated=stamp, tried=stamp, source="page", events=download_page()), "updated"
    except Exception as e:
        print(f"ForexFactory calendar page not read: {type(e).__name__}: {e}")
        if old.get("source") != "page" or age("updated") > KEEP_PAGE_S:
            try:
                new, result = dict(updated=stamp, tried=stamp, source="export", events=download_export()), "updated"
            except Exception as e2:
                print(f"ForexFactory export not read: {type(e2).__name__}: {e2}")
    out.parent.mkdir(parents=True, exist_ok=True)
    atomic.write_text(out, json.dumps(new))
    return result


if __name__ == "__main__":
    print(refresh("--force" in sys.argv))
