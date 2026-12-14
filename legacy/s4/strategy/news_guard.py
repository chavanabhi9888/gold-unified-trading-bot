"""News-aware entry gate with failure-safe behaviour.

* Windows (pre-registered, hypothesis_registry A5):  Tier-1 30 min before / 90 min after (derived from the NFP volatility study),
  Tier-2 30 / 30, Tier-3 (claims) excluded (study peak 1.24x < 1.5x).
* Calendar unusable (fetch failed, stale > 12 h, invalid rows > 20 %, no coverage of 'now') => status NEWS DATA UNAVAILABLE and,
  under the default policy, NEW ENTRIES ARE BLOCKED until the calendar is verified. We never assume "no news".
* Only blocks NEW entries. Existing positions and stops are never modified.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field, asdict

import pandas as pd

from strategy.calendar_providers import CalendarEvent, CalendarProvider, CalendarSnapshot, classify

log = logging.getLogger(__name__)


@dataclass
class NewsPolicy:
    t1_pre: int = 30
    t1_post: int = 90
    t2_pre: int = 30
    t2_post: int = 30
    include_claims: bool = False
    t3_pre: int = 30
    t3_post: int = 30
    max_age_hours: float = 12.0
    max_invalid_fraction: float = 0.20
    block_on_unavailable: bool = True
    upcoming_alert_min: int = 60
    version: str = "news-policy-1.0"

    def windows(self, tier: str) -> tuple[int, int] | None:
        return {"T1": (self.t1_pre, self.t1_post), "T2": (self.t2_pre, self.t2_post),
                "T3": (self.t3_pre, self.t3_post) if self.include_claims else None}.get(tier)

    def dict(self):
        return asdict(self)


@dataclass
class Blackout:
    event: CalendarEvent
    tier: str
    start: pd.Timestamp
    end: pd.Timestamp


@dataclass
class NewsStatus:
    available: bool
    reason: str = ""
    last_update: pd.Timestamp | None = None
    source: str = ""


@dataclass
class NewsDecision:
    blocked: bool
    unavailable: bool = False
    reasons: list[str] = field(default_factory=list)
    blackout: Blackout | None = None


class NewsGuard:
    def __init__(self, provider: CalendarProvider, policy: NewsPolicy | None = None):
        self.provider, self.policy = provider, policy or NewsPolicy()
        self.snapshot: CalendarSnapshot | None = None
        self.blackouts: list[Blackout] = []
        self._active_keys: set[str] = set()
        self._upcoming_sent: set[str] = set()
        self._was_available: bool | None = None

    # ------------------------------------------------------------------ data
    def refresh(self) -> NewsStatus:
        snap = self.provider.fetch()
        self.snapshot = snap
        self.blackouts = []
        for e in snap.events:
            tier = classify(e)
            w = self.policy.windows(tier) if tier else None
            if w is None:
                continue
            self.blackouts.append(Blackout(e, tier, e.time_utc - pd.Timedelta(minutes=w[0]), e.time_utc + pd.Timedelta(minutes=w[1])))
        self.blackouts.sort(key=lambda b: b.start)
        return self.status(pd.Timestamp.now(tz="UTC"))

    def status(self, now: pd.Timestamp) -> NewsStatus:
        s = self.snapshot
        if s is None:
            return NewsStatus(False, "calendar never loaded")
        if s.error and not s.events:
            return NewsStatus(False, s.error, s.last_update, s.source)
        if not s.events:
            return NewsStatus(False, "calendar returned no events", s.last_update, s.source)
        age_h = (now - s.last_update).total_seconds() / 3600
        if age_h > self.policy.max_age_hours:
            return NewsStatus(False, f"calendar stale ({age_h:.1f} h old > {self.policy.max_age_hours:.0f} h)", s.last_update, s.source)
        if s.invalid_fraction > self.policy.max_invalid_fraction:
            return NewsStatus(False, f"{s.invalid_rows}/{s.total_rows} calendar rows invalid/missing information", s.last_update, s.source)
        lo, hi = s.span
        if now > hi + pd.Timedelta(hours=12) or now < lo - pd.Timedelta(days=8):
            return NewsStatus(False, f"calendar covers {lo:%d %b}-{hi:%d %b} only, not the current time", s.last_update, s.source)
        note = f"cache fallback ({s.error})" if "(cache)" in s.source else ""
        return NewsStatus(True, note, s.last_update, s.source)

    # ------------------------------------------------------------------ decisions
    def check(self, now: pd.Timestamp) -> NewsDecision:
        now = pd.Timestamp(now)
        st = self.status(now)
        if not st.available:
            return NewsDecision(self.policy.block_on_unavailable, True, [f"NEWS DATA UNAVAILABLE: {st.reason}"])
        act = [b for b in self.blackouts if b.start <= now <= b.end]
        if act:
            b = sorted(act, key=lambda x: x.tier)[0]
            return NewsDecision(True, False, [f"{b.tier} scheduled USD event '{b.event.name}' inside blackout window"], b)
        return NewsDecision(False)

    def upcoming(self, now: pd.Timestamp, horizon_min: int | None = None) -> list[Blackout]:
        h = pd.Timedelta(minutes=horizon_min or self.policy.upcoming_alert_min)
        return [b for b in self.blackouts if now < b.start <= now + h]

    def poll_transitions(self, now: pd.Timestamp) -> list[tuple[str, object, str]]:
        """Edge-triggered notifications: (kind, payload, dedupe_key). Kinds: UNAVAILABLE, RESTORED, UPCOMING, STARTED, ENDED."""
        out: list[tuple[str, object, str]] = []
        st = self.status(now)
        if self._was_available is None or st.available != self._was_available:
            if not st.available:
                out.append(("UNAVAILABLE", st, f"news-unavail:{st.reason[:30]}:{now:%Y%m%d%H}"))
            elif self._was_available is False:
                out.append(("RESTORED", st, f"news-restored:{now:%Y%m%d%H%M}"))
            self._was_available = st.available
        if not st.available:
            return out
        for b in self.upcoming(now):
            if b.event.key not in self._upcoming_sent:
                self._upcoming_sent.add(b.event.key)
                out.append(("UPCOMING", b, f"news-upcoming:{b.event.key}"))
        current = {b.event.key: b for b in self.blackouts if b.start <= now <= b.end}
        for k, b in current.items():
            if k not in self._active_keys:
                self._active_keys.add(k)
                out.append(("STARTED", b, f"news-start:{k}"))
        for k in list(self._active_keys):
            if k not in current:
                self._active_keys.discard(k)
                b = next((x for x in self.blackouts if x.event.key == k), None)
                if b is not None:
                    out.append(("ENDED", b, f"news-end:{k}"))
        return out
