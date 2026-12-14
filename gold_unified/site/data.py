"""Read-only collectors for the dashboards (system state, per-strategy activity, locks, research status). Everything is tolerant of missing files and never writes anywhere."""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
IST = ZoneInfo("Asia/Kolkata")

# Dated, human-written change log shown on both dashboards (newest first). Facts only; update when the system changes.
CHANGELOG = [
    ("26 Nov 2026", "Telegram trade cards with chart screenshots; live trades in the digest", "Trade-opened and trade-closed messages are now compact cards in the dashboard's dark style; the closing message carries a chart screenshot of the finished trade (entry, stop, target, exit, result). The digest has a short LIVE TRADES block (live P/L, stop, target, age). Presentation only: no trading logic changed."),
    ("26 Nov 2026", "Three-hourly Telegram digest", "Every 3 hours Telegram gets one short block per strategy (signal, why, why not now, when) and a chart of the levels the strategies are waiting for. Read-only: it sends no order."),
    ("26 Nov 2026", "forward_h4b entry delay fixed", "The frozen strategy only reports a breakout one candle late, so the native port entered 5 minutes after the backtest (about 0.1R per trade in the history) and the old bot never traded. A wrapper now shows the strategy the candle that just closed; the frozen code is untouched and the demo configuration (and its approval) are unchanged."),
    ("26 Nov 2026", "Native forward_h4b and forward_h4pb added to the shadow ledger", "Both native ports are now tracked in shadow as well as in the demo. Their signals come from the vendored frozen code; each trade is settled by replaying the frozen order rules (3R target, time stops, rollover flat) on closed candles, using the frozen engines' own price model (spread, 0.10 slippage, exits), checked trade by trade against the frozen backtests. No orders are sent from the shadow run."),
    ("26 Nov 2026", "Fixed SL and TP kept; trailing-SL research closed", "Trailing and dynamic stop-loss variants were backtested and none beat the plain fixed stop and target, so all of that research code, documents and reports were deleted. Trading behaviour is unchanged."),
    ("26 Nov 2026", "Gold (XAUUSD) only: module B and all other markets removed", "The multi-market daily strategy module B and its universe, data, scripts, reports and tests were permanently deleted, and the demo configuration (now DEMO-CFG-v7) no longer contains it. Its old ledger rows are kept but hidden. BTCUSD is being evaluated in research only; it is not in the demo or shadow pipelines."),
    ("26 Nov 2026", "Dashboards rebuild every hour", "A scheduled job rebuilds both dashboards hourly at :52 (previously once a day), so new signals, decisions and trades appear within about an hour. Read-only: no orders, no MT5 access."),
    ("26 Nov 2026", "Shadow P6 run moved from :07 to :11", "The hourly shadow P6 run now starts after the demo's M15 collection and reuses its result when the M15 data is identical (shown as 'shared' in the shadow run log), "
     "so P6 is computed once instead of twice."),
    ("25 Nov 2026", "Lock recovery and orphan protection", "Locks record the owner's process id and start time and children; a lock is recovered only when the owner and its children are verified gone, "
     "and adapter processes die with their parent. A killed demo tick can no longer leave a stuck P6 lock."),
    ("25 Nov 2026", "Late D1 bar and failed collections retry", "A collection that fails, or a D1 bar that has not arrived yet, is retried instead of being marked processed."),
    ("25 Nov 2026", "Native forward_h4b and forward_h4pb (DEMO-CFG-v6)", "Signals now come from vendored frozen code inside this project. The old order-copying followers are switched off, so no trade is doubled."),
    ("25 Nov 2026", "Demo risk model", "Every order is a fixed 0.01 lot. Risk caps are informational (recorded, not enforced); the demo-account block, mandatory stop and target, duplicate protection, "
     "feed checks, kill switch and the -10% automatic drawdown stop stay active."),
]


def _read_json(p: Path, default=None):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def heartbeat() -> dict | None:
    return _read_json(ROOT / "reports" / "status" / "demo_heartbeat.json")


def health_checks() -> tuple[list[dict], datetime | None]:
    p = ROOT / "reports" / "status" / "health_latest.json"
    data = _read_json(p, [])
    when = datetime.fromtimestamp(p.stat().st_mtime, tz=timezone.utc) if p.exists() else None
    return (data if isinstance(data, list) else []), when


def lock_state(name: str) -> dict:
    """State of work/<name>: free | held (owner alive) | stale (owner and children gone, recoverable) | unreadable. Uses the same identity check as the lock itself."""
    from ..lock import FileLock, same_process_alive
    p = ROOT / "work" / name
    if not p.exists():
        return dict(name=name, state="free")
    fl = FileLock(p)
    st = fl._read()
    if st[0] == "ok":
        m = st[1]
        alive = same_process_alive(m["pid"], m["start"])
        return dict(name=name, state="held" if not FileLock.owner_gone(m) else "stale", pid=m["pid"], owner_alive=alive, children=len(m.get("children", [])), age_min=round((datetime.now().timestamp() - m.get("created", 0)) / 60, 1))
    if st[0] == "legacy":
        return dict(name=name, state="held", pid=st[1], owner_alive=None, children=0)
    return dict(name=name, state="unreadable", detail=st[1])


def shadow_p6_runs(shadow_db: Path | None, limit: int = 8) -> list[dict]:
    """Last hourly shadow P6 runs: when, whether the result was computed or shared with the demo, duration, any error/skip."""
    import sqlite3
    if not shadow_db or not Path(shadow_db).exists():
        return []
    try:
        c = sqlite3.connect(f"file:{Path(shadow_db).as_posix()}?mode=ro", uri=True)
        rows = c.execute("SELECT ts_utc, level, message FROM run_events WHERE step='p6' ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        c.close()
    except sqlite3.Error:
        return []
    out = []
    for ts, lvl, msg in rows:
        how = "shared" if "(shared)" in msg else "computed" if "(computed)" in msg else ""
        m = re.search(r"\[(\d+)s\]\s*$", msg)
        out.append(dict(ts=ts, level=lvl, how=how, seconds=int(m.group(1)) if m else None, message=msg[:140]))
    return out


def strategy_activity(led, cfg) -> list[dict]:
    """One row per configured demo strategy: what it is, and what it has produced so far."""
    rows = []
    now = datetime.now(IST)
    day0 = now.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc).isoformat()
    names = list(cfg.strategies) if cfg else sorted({r["strategy"] for r in led.rows("SELECT DISTINCT strategy FROM signals_seen WHERE strategy NOT IN ('module_b')")})
    for name in names:
        sc = cfg.strategies.get(name) if cfg else None
        seen = led.rows("SELECT COUNT(*) n, MAX(ts_utc) last FROM signals_seen WHERE strategy=?", (name,))[0]
        today = led.rows("SELECT COUNT(*) n FROM signals_seen WHERE strategy=? AND ts_utc>=?", (name, day0))[0]["n"]
        dec = led.rows("SELECT decision, COUNT(*) n FROM decisions WHERE strategy=? GROUP BY decision", (name,))
        last = led.rows("SELECT ts_utc, decision, reasons FROM decisions WHERE strategy=? ORDER BY id DESC LIMIT 1", (name,))
        tr = led.rows("SELECT COUNT(*) n, SUM(status='OPEN') o, SUM(status='CLOSED') c FROM trades WHERE strategy=?", (name,))[0]
        reason = ""
        if last:
            try:
                reason = "; ".join(json.loads(last[0]["reasons"]))[:160]
            except (ValueError, TypeError):
                reason = ""
        rows.append(dict(name=name, enabled=bool(sc.enabled) if sc else None, timeframe=sc.timeframe if sc else "", source=sc.source if sc else "", magic=sc.magic if sc else None,
                         max_age=sc.max_signal_age_min if sc else None, experimental=bool(sc.experimental) if sc else False, seen=seen["n"], seen_today=today, last_signal=seen["last"],
                         accepted=sum(d["n"] for d in dec if d["decision"] == "ACCEPT"), rejected=sum(d["n"] for d in dec if d["decision"] == "REJECT"),
                         last_decision=last[0]["decision"] if last else "", last_decision_ts=last[0]["ts_utc"] if last else "", last_reason=reason,
                         trades=tr["n"] or 0, open=int(tr["o"] or 0), closed=int(tr["c"] or 0)))
    return rows


def last_collections(led) -> dict:
    out = {}
    for r in led.rows("SELECT step, MAX(ts_utc) ts FROM events WHERE step LIKE 'collect_%' AND level='INFO' GROUP BY step"):
        tf = r["step"].replace("collect_", "")
        if tf in ("M5", "M15", "H4"):                                  # D1 collection belonged to the removed module B
            out[tf] = r["ts"]
    lp = led.get_state("last_processed")
    return dict(last_collected=out, last_processed=json.loads(lp) if lp else {})


def fmt_ist(ts_utc: str | None, fmt: str = "%d %b %H:%M") -> str:
    if not ts_utc:
        return "n/a"
    try:
        t = datetime.fromisoformat(str(ts_utc).replace("Z", "+00:00"))
        if t.tzinfo is None:
            t = t.replace(tzinfo=timezone.utc)
        return t.astimezone(IST).strftime(fmt) + " IST"
    except ValueError:
        return str(ts_utc)[:16]
