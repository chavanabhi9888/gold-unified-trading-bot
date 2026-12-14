"""High-impact news filter.

Live  : weekly economic calendar JSON (ForexFactory-format mirror), cached on disk, refreshed hourly.
        Falls back to the rule-based calendar if the feed is unreachable (and reports `degraded`).
Backtest: rule-based historical proxy - NFP (first Friday 08:30 ET, High) and weekly jobless claims
        (Thursday 08:30 ET, Medium). CPI / FOMC / PCE dates are NOT reconstructable offline, so backtest results
        with the filter are a LOWER BOUND on its effect.

A signal is blocked when an event of at least `min_impact` for the watched currencies lies within
[ts - before_min, ts + after_min] (default 60 min before to 30 min after): no fresh entries into a release.
"""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

log = logging.getLogger(__name__)
NY = ZoneInfo("America/New_York")
IMPACT_RANK = {"Low": 1, "Medium": 2, "High": 3}
FEEDS = ["https://nfs.faireconomy.media/ff_calendar_thisweek.json", "https://nfs.faireconomy.media/ff_calendar_nextweek.json"]
CACHE = Path(__file__).resolve().parents[1] / "runtime" / "news_cache.json"


def rule_events(start: str | pd.Timestamp, end: str | pd.Timestamp, include_claims: bool = True) -> pd.DataFrame:
    """Rule-based US calendar proxy (see module docstring)."""
    days = pd.date_range(pd.Timestamp(start).tz_localize(None).normalize(), pd.Timestamp(end).tz_localize(None).normalize(), freq="D")
    rows = []
    for d in days:
        local = pd.Timestamp(d.year, d.month, d.day, 8, 30, tz=NY)
        if d.day_of_week == 4 and d.day <= 7:
            rows.append((local.tz_convert("UTC"), "Non-Farm Employment Change (rule)", "USD", "High"))
        elif include_claims and d.day_of_week == 3:
            rows.append((local.tz_convert("UTC"), "Unemployment Claims (rule)", "USD", "Medium"))
    return pd.DataFrame(rows, columns=["time", "title", "currency", "impact"])


class NewsFilter:
    def __init__(self, events: pd.DataFrame | None = None, before_min: int = 60, after_min: int = 30,
                 min_impact: str = "High", currencies: tuple[str, ...] = ("USD",), live: bool = False):
        self.before, self.after = before_min, after_min
        self.min_rank = IMPACT_RANK[min_impact]
        self.currencies = set(currencies)
        self.live = live
        self.degraded = False
        self._fetched_at = 0.0
        self.events = self._prep(events if events is not None else pd.DataFrame(columns=["time", "title", "currency", "impact"]))

    def _prep(self, ev: pd.DataFrame) -> pd.DataFrame:
        if ev.empty:
            return ev.assign(rank=pd.Series(dtype=int))
        e = ev.copy()
        e["time"] = pd.to_datetime(e["time"], utc=True)
        e["rank"] = e["impact"].map(IMPACT_RANK).fillna(0).astype(int)
        e = e[e["currency"].isin(self.currencies) & (e["rank"] >= self.min_rank)]
        return e.sort_values("time").reset_index(drop=True)

    # ------------------------------------------------------------------ live feed
    def refresh(self, force: bool = False, http=None) -> bool:
        """Fetch the live calendar (hourly). Returns True if the live feed is healthy."""
        if not self.live:
            return True
        if not force and time.time() - self._fetched_at < 3600 and not self.events.empty:
            return not self.degraded
        import requests
        http = http or requests
        rows, ok = [], False
        for url in FEEDS:
            try:
                r = http.get(url, timeout=15, headers={"User-Agent": "Mozilla/5.0"})
                if r.status_code == 200:
                    for x in r.json():
                        rows.append((pd.Timestamp(x["date"]).tz_convert("UTC"), x["title"], x["country"], x["impact"]))
                    ok = True
            except Exception as e:
                log.warning("calendar fetch failed (%s)", type(e).__name__)
        if ok:
            df = pd.DataFrame(rows, columns=["time", "title", "currency", "impact"])
            try:
                CACHE.parent.mkdir(parents=True, exist_ok=True)
                CACHE.write_text(df.assign(time=df.time.astype(str)).to_json(orient="records"), encoding="utf-8")
            except Exception:
                pass
            self.events, self.degraded = self._prep(df), False
        else:
            self.degraded = True
            if CACHE.exists():
                try:
                    self.events = self._prep(pd.DataFrame(json.loads(CACHE.read_text(encoding="utf-8"))))
                except Exception:
                    pass
            if self.events.empty:
                now = pd.Timestamp.now(tz="UTC")
                self.events = self._prep(rule_events(now - pd.Timedelta(days=2), now + pd.Timedelta(days=14)))
            log.error("news feed unavailable - using cached/rule-based calendar (degraded)")
        self._fetched_at = time.time()
        return ok

    # ------------------------------------------------------------------ queries
    def blocked(self, ts: pd.Timestamp) -> tuple[bool, str]:
        ts = pd.Timestamp(ts)
        if ts.tzinfo is None:
            ts = ts.tz_localize("UTC")
        if self.events.empty:
            return False, ""
        lo, hi = ts - pd.Timedelta(minutes=self.after), ts + pd.Timedelta(minutes=self.before)   # event in [ts-after, ts+before]
        m = self.events[(self.events.time >= lo) & (self.events.time <= hi)]
        if m.empty:
            return False, ""
        e = m.iloc[0]
        return True, f"{e['impact']}-impact {e['currency']} news '{e['title']}' at {e['time']:%H:%M} UTC"

    def mask(self, times: pd.Series) -> pd.Series:
        """Vectorised blocked flag for a Series of UTC timestamps (backtests)."""
        if self.events.empty:
            return pd.Series(False, index=times.index)
        import numpy as np
        et = pd.DatetimeIndex(self.events["time"]).as_unit("ns").asi8
        ta = pd.DatetimeIndex(pd.to_datetime(times, utc=True)).as_unit("ns").asi8
        after_ns, before_ns = self.after * 60 * 10**9, self.before * 60 * 10**9
        idx = np.searchsorted(et, ta - after_ns, side="left")          # first event with time >= ts - after
        nxt = et[np.minimum(idx, len(et) - 1)]
        hit = (idx < len(et)) & (nxt <= ta + before_ns)
        return pd.Series(hit, index=times.index)

    def filter_signals(self, sig: pd.DataFrame) -> pd.DataFrame:
        if sig.empty:
            return sig
        return sig[~self.mask(sig["time"]).to_numpy()].reset_index(drop=True)
