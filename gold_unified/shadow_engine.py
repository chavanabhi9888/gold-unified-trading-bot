"""One path for every shadow strategy (P6, P9b, S4, S4N, forward_h4b / forward_h4pb mirrors):
Candidate -> (dedupe, one position per strategy and market, sizing, NEWS assessment at the real entry instant, correlation-group caps counted from the LEDGER) -> ledger.

Classes (signal_class):  VALID | NEWS_PARTIAL | NEWS_UNVERIFIED | BLOCKED_NEWS | NOT_TRADABLE
Portfolio status:        ACCEPTED | CAP_BLOCKED  (caps are evaluated against every ACCEPTED shadow position of EVERY strategy, read from the ledger, so reruns and restarts cannot forget them)
Standalone evidence for a strategy uses all VALID signals; the combined book uses only ACCEPTED ones. No order is ever sent from here.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone

import pandas as pd

from .groups import check_open_risk
from .newscal import NewsCalendar
from .registry import tier_of
from .risk import size_lots
from .store import Ledger, signal_id
from .timezone import server_to_utc


@dataclass
class Candidate:
    strategy: str
    version: str
    market: str
    group: str
    direction: int
    bar_time: str                 # signal bar (server time, ISO)
    entry_server: pd.Timestamp    # intended entry instant, server wall-clock time
    entry_ref: float
    stop: float
    risk_per_lot_usd: float       # USD loss per 1.0 lot if the stop is hit
    vmin: float
    vstep: float
    vmax: float
    payload: dict = field(default_factory=dict)
    note: str = ""
    fixed_risk_pct: float | None = None     # mirror strategies that trade their own size (forward_h4b)


@dataclass
class Outcome:
    new: list = field(default_factory=list)          # (strategy, market, class, portfolio_status)
    blocked: list = field(default_factory=list)      # (strategy, market, reason)
    in_position: list = field(default_factory=list)
    duplicates: int = 0


def to_utc(entry_server: pd.Timestamp) -> pd.Timestamp:
    return server_to_utc(pd.DatetimeIndex([pd.Timestamp(entry_server).tz_localize(None)]))[0].tz_localize(None)


def process_candidates(ledger: Ledger, cands: list[Candidate], equity: float, risk_pct: float, cal: NewsCalendar, now_utc: datetime | None = None) -> Outcome:
    now_utc = now_utc or datetime.now(timezone.utc)
    out = Outcome()
    for c in cands:
        sid = signal_id(c.strategy, c.version, c.market, c.bar_time, c.direction)
        if ledger.get_signal(sid) is not None:
            out.duplicates += 1
            continue
        if ledger.open_exists(c.strategy, c.market):
            out.in_position.append((c.strategy, c.market))
            continue
        base = dict(signal_id=sid, created_utc=now_utc.isoformat(timespec="seconds"), strategy=c.strategy, version=c.version, tier=tier_of(c.strategy),
                    market=c.market, bar_time=c.bar_time, direction=c.direction, entry=c.entry_ref, stop=c.stop, group_name=c.group,
                    payload=json.dumps(c.payload, default=str), entry_instant=str(pd.Timestamp(c.entry_server)))
        sz = size_lots(equity, risk_pct, c.risk_per_lot_usd, c.vmin, c.vstep, c.vmax) if c.fixed_risk_pct is None else None
        not_tradable = sz is not None and bool(sz.reason)
        # A signal whose minimum lot exceeds the risk cap is still TRACKED for evidence (R multiples do not depend on lot size) but is marked NOT_TRADABLE
        # in the portfolio status: it never counts toward the caps or the combined book. Hypothetical risk is then the target (equity x risk %).
        lots = None if not_tradable else (sz.lots if sz is not None else None)
        risk_usd = equity * risk_pct / 100.0 if not_tradable else (sz.risk_usd if sz is not None else equity * c.fixed_risk_pct / 100.0)
        rp = 100 * risk_usd / equity
        a = cal.assess(to_utc(c.entry_server))
        if a.status == "BLACKOUT":
            ledger.add_signal(**base, lots=lots, risk_usd=risk_usd, risk_pct=rp, status="blocked", signal_class="BLOCKED_NEWS", portfolio_status=None,
                              block_reason="; ".join(a.reasons), news_detail="; ".join(a.reasons), reason=c.note)
            out.blocked.append((c.strategy, c.market, "news blackout: " + "; ".join(a.reasons)))
            continue
        cls = {"VALID": "VALID", "PARTIAL": "NEWS_PARTIAL", "UNVERIFIED": "NEWS_UNVERIFIED"}[a.status]
        # The same-market rule is per STRATEGY here (enforced above by open_exists); a different strategy may hold the same market, and its risk
        # still counts toward the group, total and position caps. So the market key is namespaced by strategy before calling the pure cap check.
        held = [dict(market=f"{h['strategy']}:{h['market']}", group=h["group"], risk_pct=h["risk_pct"]) for h in ledger.held_positions()]
        if not_tradable:
            ok, why, pstat = False, sz.reason, "NOT_TRADABLE"
        else:
            ok, why = check_open_risk(held, dict(market=f"{c.strategy}:{c.market}", group=c.group, risk_pct=rp))
            pstat = "ACCEPTED" if ok else "CAP_BLOCKED"
        ledger.add_signal(**base, lots=lots, risk_usd=risk_usd, risk_pct=rp, status="shadow", signal_class=cls, portfolio_status=pstat,
                          block_reason=None if ok else why, news_detail="; ".join(a.reasons), reason=c.note)
        out.new.append((c.strategy, c.market, cls, pstat))
    return out


def record_blocked(ledger: Ledger, c: Candidate, cls: str, reason: str, now_utc: datetime | None = None) -> bool:
    """Audit row for a signal that the frozen strategy's OWN gate removed (e.g. S4N's news guard). Never tracked, never counts toward caps."""
    now_utc = now_utc or datetime.now(timezone.utc)
    sid = signal_id(c.strategy, c.version, c.market, c.bar_time, c.direction)
    return ledger.add_signal(signal_id=sid, created_utc=now_utc.isoformat(timespec="seconds"), strategy=c.strategy, version=c.version, tier=tier_of(c.strategy),
                             market=c.market, bar_time=c.bar_time, direction=c.direction, entry=c.entry_ref, stop=c.stop, group_name=c.group, status="blocked",
                             signal_class=cls, portfolio_status=None, block_reason=reason, payload=json.dumps(c.payload, default=str), entry_instant=str(pd.Timestamp(c.entry_server)))


def stats_table(ledger: Ledger) -> pd.DataFrame:
    """Closed-trade statistics per strategy and per class (VALID standalone, ACCEPTED combined book)."""
    sig = pd.DataFrame(ledger.all_signals())
    res = pd.DataFrame(ledger.shadow_results())
    if len(res) == 0 or len(sig) == 0:
        return pd.DataFrame(columns=["strategy", "slice", "closed", "avg_r", "total_r", "win_rate"])
    d = res.merge(sig[["signal_id", "strategy", "signal_class", "portfolio_status"]], on="signal_id", how="left")
    rows = []
    for strat, g in d.groupby("strategy"):
        for label, sub in (("VALID standalone", g[g.signal_class == "VALID"]), ("all non-blocked standalone", g),
                           ("combined book (ACCEPTED)", g[g.portfolio_status == "ACCEPTED"]), ("not VALID (news partial/unverified)", g[g.signal_class != "VALID"])):
            if len(sub):
                rows.append(dict(strategy=strat, slice=label, closed=len(sub), avg_r=float(sub["r_net"].mean()), total_r=float(sub["r_net"].sum()), win_rate=float((sub["r_net"] > 0).mean())))
    return pd.DataFrame(rows)
