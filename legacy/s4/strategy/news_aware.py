"""S4N - news-aware version of the frozen S4. S4 (candidates.DonchianTSMOM) is NOT modified; this subclass only adds an
entry gate. In research a calendar provider is attached and blocked signals are removed; in live trading the engine applies the
live NewsGuard (+MarketGuard) at emission time, so `generate()` returns the unchanged S4 signals when no calendar is attached."""
from __future__ import annotations

import pandas as pd

from strategy.base_strategy import MarketData
from strategy.calendar_providers import CalendarProvider
from strategy.candidates import REGISTRY, DonchianTSMOM
from strategy.news_guard import NewsGuard, NewsPolicy


class NewsAwareS4(DonchianTSMOM):
    strategy_id = "S4N_TSMOM_H4_NEWS"
    name = "H4 Donchian TSMOM (news-aware)"
    version = "1.1.0-news"
    base_strategy_id = "S4_TSMOM_H4"
    base_version = "1.0"

    def __init__(self, calendar: CalendarProvider | None = None, policy: NewsPolicy | None = None, **params):
        super().__init__(**params)
        self.calendar, self.policy = calendar, policy or NewsPolicy()
        self._guard: NewsGuard | None = None

    def _g(self) -> NewsGuard | None:
        if self.calendar is None:
            return None
        if self._guard is None:
            self._guard = NewsGuard(self.calendar, self.policy)
            self._guard.refresh()
        return self._guard

    def tag(self, sig: pd.DataFrame) -> pd.DataFrame:
        """All S4 signals + columns news_blocked / news_reason (research bookkeeping)."""
        g = self._g()
        s = sig.copy()
        blocked, why = [], []
        for t in s["time"]:
            hit = [b for b in (g.blackouts if g else []) if b.start <= t <= b.end]
            blocked.append(bool(hit))
            why.append(f"{hit[0].tier} {hit[0].event.name}" if hit else "")
        s["news_blocked"], s["news_reason"] = blocked, why
        return s

    def generate(self, md: MarketData) -> pd.DataFrame:
        s = self.tag(super().generate(md))
        return s[~s["news_blocked"]].drop(columns=["news_blocked", "news_reason"]).reset_index(drop=True)

    def config(self) -> dict:
        return dict(strategy_id=self.strategy_id, version=self.version, base=f"{self.base_strategy_id} v{self.base_version} (unchanged)",
                    params=self.params, news_policy=self.policy.dict(), exit_spec=vars(self.exit_spec()))


REGISTRY[NewsAwareS4.strategy_id] = NewsAwareS4
