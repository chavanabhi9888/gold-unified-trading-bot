"""forward_h4b adapter: a READ-ONLY mirror of the frozen bot's own ledger (C:\\scalp\\...\\forward_h4b\\ledger.csv) and state.json.
The bot already runs its frozen logic (session breakout, 1:3, 15% cost filter) on its demo account; duplicating that logic would risk drift, and touching it is forbidden.
Mirrored: ORDER rows -> open positions (they ARE real demo positions and always count toward the group caps), CLOSED rows -> results (R as the bot computed it),
REJECT rows -> blocked signals with the bot's own reason. Nothing is ever written to the bot's files."""
from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from .groups import group_of
from .newscal import NewsCalendar
from .shadow_engine import to_utc
from .store import Ledger, signal_id

STRAT, VERSION, MARKET = "forward_h4b", "H4b", "GOLD"
DEFAULT_DIR = Path(r"C:\scalp\scalp_system\reports\forward_h4b")


def _dir(side: str) -> int:
    s = str(side).strip().upper()
    return 1 if s in ("BUY", "1", "LONG", "+1") else -1


H4PB = dict(strat="forward_h4pb", version="H4PB", entry_offset_hours=4.0)      # frozen H4 EMA-pullback bot (research_v2); same ledger layout; the H4 bar closes 4 hours after its open time
H4PB_DIR = Path(r"C:\scalp\research_v2\results\forward")


def sync_h4pb(ledger: Ledger, cal: NewsCalendar, bot_dir: Path = H4PB_DIR, equity: float | None = None) -> dict:
    """Read-only mirror of the frozen forward_h4pb bot (nothing of it is touched), recorded in the shadow ledger as strategy forward_h4pb."""
    return sync(ledger, cal, bot_dir, equity, **H4PB)


def sync(ledger: Ledger, cal: NewsCalendar, bot_dir: Path = DEFAULT_DIR, equity: float | None = None, strat: str = STRAT, version: str = VERSION,
         entry_offset_hours: float = 0.0) -> dict:
    out = {"orders": 0, "rejects": 0, "closed": 0, "missing_ledger": False, "bot_state": None}
    lf, sf = Path(bot_dir) / "ledger.csv", Path(bot_dir) / "state.json"
    state = json.loads(sf.read_text(encoding="utf-8")) if sf.exists() else {}
    out["bot_state"] = {k: state.get(k) for k in ("start_server_time", "last_bar", "trades", "total_R", "killed")}
    start_eq = equity or float(state.get("start_equity") or 10_000.0)
    if not lf.exists():
        out["missing_ledger"] = True                  # normal until the bot's first event
        return out
    rows = list(csv.DictReader(lf.open(encoding="utf-8")))
    by_ticket: dict[str, str] = {}
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    grp = group_of("GOLD.i#", "Derivatives")
    for r in rows:
        ev = r["event"]
        if ev not in ("ORDER", "REJECT"):
            continue
        bar = r["bar_time"]
        d = _dir(r["side"])
        sid = signal_id(strat, version, MARKET, bar, d)
        if ledger.get_signal(sid) is None:
            entry_srv = pd.Timestamp(bar) + pd.Timedelta(hours=entry_offset_hours)
            a = cal.assess(to_utc(entry_srv))
            cls = {"VALID": "VALID", "PARTIAL": "NEWS_PARTIAL", "UNVERIFIED": "NEWS_UNVERIFIED"}.get(a.status, "BLOCKED_NEWS")
            risk_money = float(r["risk_money"] or 0.0)
            base = dict(signal_id=sid, created_utc=now, strategy=strat, version=version, tier="C", market=MARKET, bar_time=bar, direction=d,
                        entry=float(r["price"] or 0), stop=float(r["sl"] or 0) if r["sl"] else None, lots=float(r["lots"] or 0) if r["lots"] else None,
                        group_name=grp, payload=json.dumps(dict(ticket=r["ticket"], mirror=True)), entry_instant=str(entry_srv), news_detail="; ".join(a.reasons))
            if ev == "ORDER":
                ledger.add_signal(**base, risk_usd=risk_money, risk_pct=100 * risk_money / start_eq, status="open", signal_class=cls, portfolio_status="ACCEPTED",
                                  reason="mirror of a real demo order by the frozen bot")
                out["orders"] += 1
            else:
                ledger.add_signal(**base, risk_usd=0.0, risk_pct=0.0, status="blocked", signal_class="REJECTED_BY_BOT", portfolio_status=None,
                                  block_reason=r["note"] or "rejected by the bot's own gate", reason="signal the bot did not trade")
                out["rejects"] += 1
        if ev == "ORDER" and r["ticket"]:
            by_ticket[str(r["ticket"])] = sid
    for r in rows:
        if r["event"] != "CLOSED" or str(r["ticket"]) not in by_ticket:
            continue
        sid = by_ticket[str(r["ticket"])]
        if ledger.get_signal(sid)["status"] == "closed":
            continue
        R = float(r["R"]) if r["R"] not in ("", "nan") else float("nan")
        sig = ledger.get_signal(sid)
        ledger.save_shadow_result(signal_id=sid, market=MARKET, direction=sig["direction"], entry_time=sig["entry_instant"], exit_time=r["utc"], entry_fill=sig["entry"],
                                  exit_fill=float(r["price"] or 0), bars_held=None, r_price=R, r_swap=0.0, r_net=R, risk_usd=sig["risk_usd"], pnl_usd=float(r["pnl"] or 0),
                                  recorded_utc=now)
        ledger.set_status(sid, "closed")
        out["closed"] += 1
    return out
