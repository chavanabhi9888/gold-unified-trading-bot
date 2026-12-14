"""Read-only status of the BTC demo for the Telegram digest and the dashboard: the store's Donchian levels, the latest signal, the open count and the tick heartbeat. Opens the ledger with mode=ro."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone


from gold_unified import atomic

from . import HEARTBEAT, LEDGER, STORE


def store_levels(n: int = 80) -> dict | None:
    """What the NEXT H4 close must beat (the last n closed bars' high and low) and the EMA50 slope the frozen S4 uses; None when the store is missing."""
    try:
        h = atomic.read_parquet(STORE)
    except Exception:
        return None
    if len(h) < n + 10:
        return None
    ema50 = h["close"].ewm(span=50, adjust=False).mean()
    return dict(hh=float(h["high"].iloc[-n:].max()), ll=float(h["low"].iloc[-n:].min()), slope=float(ema50.iloc[-1] - ema50.iloc[-7]), close=float(h["close"].iloc[-1]),
                last_bar_server=str(h["time_server"].iloc[-1]))


def _rows(sql: str, args=()):
    if not LEDGER.exists():
        return []
    c = sqlite3.connect(f"file:{LEDGER.as_posix()}?mode=ro", uri=True, timeout=20)
    try:
        c.row_factory = sqlite3.Row
        return [dict(r) for r in c.execute(sql, args).fetchall()]
    finally:
        c.close()


def last_signal(strategy: str = "S4_BTC") -> dict | None:
    r = _rows("SELECT signal_id, ts_utc, direction, bar_time, entry_ref, sl FROM signals_seen WHERE strategy=? ORDER BY bar_time DESC, ts_utc DESC LIMIT 1", (strategy,))
    return r[0] if r else None


def open_count() -> int:
    r = _rows("SELECT COUNT(*) AS n FROM trades WHERE UPPER(status)='OPEN'")
    return int(r[0]["n"]) if r else 0


def heartbeat(now_utc: datetime | None = None) -> dict | None:
    """{state, utc, age_min} of the last BTC demo tick, or None when it never ran."""
    try:
        h = json.loads(HEARTBEAT.read_text(encoding="utf-8"))
        age = ((now_utc or datetime.now(timezone.utc)) - datetime.fromisoformat(h["utc"])).total_seconds() / 60
        return dict(state=h.get("state", "?"), utc=h["utc"], age_min=age, why=h.get("why", ""))
    except Exception:
        return None


def tick_issue(now_utc: datetime | None = None) -> tuple[str, str] | None:
    """A health issue (name, level) when the tick is not approved, in error, stale (it runs every minute) or has never run; None when it is fine."""
    h = heartbeat(now_utc)
    if h is None:
        return "BTC demo tick has never run", "WARN"
    if h["state"] == "idle_not_approved":
        return "BTC demo not approved (config/BTC_DEMO_APPROVAL.txt)", "WARN"
    if h["state"] == "mt5_error":
        return "BTC demo tick: MT5 error", "WARN"
    if h["age_min"] > 15:
        return f"BTC demo tick stale ({int(h['age_min'])} min)", "WARN"
    return None
