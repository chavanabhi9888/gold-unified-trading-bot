"""Data model for demo execution."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class DemoSignal:
    signal_id: str                 # deterministic id, identical to the shadow ledger's id for the same signal (used for shadow-versus-demo comparison)
    strategy: str
    version: str
    market: str                    # strategy market name (e.g. GOLD, EURUSD)
    symbol: str                    # broker symbol on the demo account (e.g. GOLD.i#, EURUSD#)
    direction: int                 # +1 buy, -1 sell
    bar_time: str                  # signal bar (server time, ISO)
    timeframe: str                 # M5 | M15 | H4 | D1
    signal_time_utc: str           # when the signal bar closed (UTC, ISO): used for the age check
    entry_ref: float               # reference entry price from the frozen strategy
    sl: float
    tp: float | None = None        # None when the frozen strategy has no profit target (a protective TP is then added and flagged)
    news_class: str = "VALID"
    group: str = ""
    reason: str = ""               # human-readable entry reason from the strategy (setup, level, mode ...)
    source: str = ""
    payload: dict = field(default_factory=dict)
    ref_close: float | None = None   # close of the signal bar on the feed the frozen strategy used (for the Standard-versus-Ultra-Low check)
    ref_feed: str = ""              # 'standard' | 'ultralow'
    sl_dist: float | None = None     # stop DISTANCE for strategies whose frozen order takes the stop from the fill (forward_h4pb): stop = fill -/+ sl_dist
