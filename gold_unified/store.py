"""SQLite ledger: signals (idempotent ids), orders, shadow outcomes. One writer per file; WAL mode; restart-safe."""
from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS signals (
    signal_id TEXT PRIMARY KEY, created_utc TEXT NOT NULL, strategy TEXT NOT NULL, version TEXT NOT NULL, tier TEXT NOT NULL,
    market TEXT NOT NULL, bar_time TEXT NOT NULL, direction INTEGER NOT NULL, entry REAL, stop REAL, lots REAL, risk_usd REAL,
    status TEXT NOT NULL, reason TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS orders (
    order_key TEXT PRIMARY KEY, signal_id TEXT NOT NULL UNIQUE, sent_utc TEXT NOT NULL, account_last3 TEXT, magic INTEGER,
    ticket INTEGER, retcode INTEGER, status TEXT NOT NULL, FOREIGN KEY(signal_id) REFERENCES signals(signal_id));
CREATE TABLE IF NOT EXISTS shadow_outcomes (
    signal_id TEXT PRIMARY KEY, closed_utc TEXT, exit_price REAL, r_net REAL, note TEXT, FOREIGN KEY(signal_id) REFERENCES signals(signal_id));
CREATE TABLE IF NOT EXISTS shadow_results (
    signal_id TEXT PRIMARY KEY, market TEXT, direction INTEGER, entry_time TEXT, exit_time TEXT, entry_fill REAL, exit_fill REAL,
    bars_held INTEGER, r_price REAL, r_swap REAL, r_net REAL, risk_usd REAL, pnl_usd REAL, recorded_utc TEXT,
    FOREIGN KEY(signal_id) REFERENCES signals(signal_id));
CREATE TABLE IF NOT EXISTS run_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ts_utc TEXT NOT NULL, step TEXT NOT NULL, level TEXT NOT NULL, message TEXT);
CREATE TABLE IF NOT EXISTS deals (
    deal_ticket INTEGER PRIMARY KEY, signal_id TEXT, time_utc TEXT, symbol TEXT, commission REAL, fee REAL, swap REAL, profit REAL);
"""


def signal_id(strategy: str, version: str, market: str, bar_time: str, direction: int) -> str:
    """Deterministic id: the same signal on the same closed bar always gets the same id (idempotent)."""
    return hashlib.sha256(f"{strategy}|{version}|{market}|{bar_time}|{direction}".encode()).hexdigest()[:24]


EXTRA_SIGNAL_COLUMNS = {      # added after the first release; migrated in place (existing rows are kept)
    "signal_class": "TEXT",       # VALID | NEWS_PARTIAL | NEWS_UNVERIFIED | BLOCKED_NEWS | NOT_TRADABLE
    "portfolio_status": "TEXT",   # ACCEPTED | CAP_BLOCKED  (group/total risk caps, counted from this ledger)
    "group_name": "TEXT", "risk_pct": "REAL", "payload": "TEXT", "block_reason": "TEXT", "news_detail": "TEXT", "entry_instant": "TEXT",
}


class Ledger:
    def __init__(self, path: str | Path):
        self.path = str(path)
        self.db = sqlite3.connect(self.path, isolation_level=None, timeout=60)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript(SCHEMA)
        have = {r[1] for r in self.db.execute("PRAGMA table_info(signals)").fetchall()}
        for col, typ in EXTRA_SIGNAL_COLUMNS.items():
            if col not in have:
                self.db.execute(f"ALTER TABLE signals ADD COLUMN {col} {typ}")

    # ------------------------------------------------------------------ events / errors
    def log_event(self, step: str, level: str, message: str) -> None:
        from datetime import datetime, timezone
        self.db.execute("INSERT INTO run_events (ts_utc, step, level, message) VALUES (?,?,?,?)",
                        (datetime.now(timezone.utc).isoformat(timespec="seconds"), step, level, str(message)[:1000]))

    def error_streak(self, step: str) -> int:
        """How many of the most recent runs of this step ended in ERROR in a row (0 when the last one was OK). Skips and warnings are not runs."""
        n = 0
        for (level,) in self.db.execute("SELECT level FROM run_events WHERE step=? AND level IN ('OK','ERROR') ORDER BY id DESC LIMIT 20", (step,)).fetchall():
            if level != "ERROR":
                break
            n += 1
        return n

    def last_event(self, step: str, level: str = "OK") -> dict | None:
        r = self.db.execute("SELECT ts_utc, step, level, message FROM run_events WHERE step=? AND level=? ORDER BY id DESC LIMIT 1", (step, level)).fetchone()
        return None if r is None else dict(zip(("ts_utc", "step", "level", "message"), r))

    def events_since(self, ts_utc_iso: str, levels: tuple = ("ERROR", "WARN")) -> list[dict]:
        q = ",".join("?" * len(levels))
        cur = self.db.execute(f"SELECT ts_utc, step, level, message FROM run_events WHERE ts_utc >= ? AND level IN ({q}) ORDER BY id", (ts_utc_iso, *levels))
        return [dict(zip(("ts_utc", "step", "level", "message"), r)) for r in cur.fetchall()]

    # ------------------------------------------------------------------ book queries (the single source of truth for caps)
    def held_positions(self) -> list[dict]:
        """Every shadow position currently counting toward the risk caps: accepted by the caps and not yet closed. Survives reruns and restarts."""
        cur = self.db.execute("SELECT strategy, market, group_name, risk_pct FROM signals WHERE portfolio_status='ACCEPTED' AND status IN ('shadow','open')")
        return [dict(strategy=a, market=b, group=c, risk_pct=float(d or 0.0)) for a, b, c, d in cur.fetchall()]

    def open_exists(self, strategy: str, market: str) -> bool:
        return self.db.execute("SELECT 1 FROM signals WHERE strategy=? AND market=? AND status IN ('shadow','open') LIMIT 1", (strategy, market)).fetchone() is not None

    def update_signal(self, sid: str, **fields) -> None:
        sets = ",".join(f"{k}=?" for k in fields)
        self.db.execute(f"UPDATE signals SET {sets} WHERE signal_id=?", (*fields.values(), sid))

    def all_signals(self) -> list[dict]:
        cur = self.db.execute("SELECT * FROM signals ORDER BY created_utc")
        names = [c[0] for c in cur.description]
        return [dict(zip(names, r)) for r in cur.fetchall()]

    def add_signal(self, **s) -> bool:
        """Returns True if the signal is new, False if the id already exists (duplicate -> must not trade again)."""
        cols = ("signal_id", "created_utc", "strategy", "version", "tier", "market", "bar_time", "direction", "entry", "stop", "lots",
                "risk_usd", "status", "reason") + tuple(EXTRA_SIGNAL_COLUMNS)
        vals = [s.get(c) for c in cols]
        cur = self.db.execute(f"INSERT OR IGNORE INTO signals ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})", vals)
        return cur.rowcount == 1

    def get_signal(self, sid: str) -> dict | None:
        r = self.db.execute("SELECT * FROM signals WHERE signal_id=?", (sid,)).fetchone()
        return None if r is None else dict(zip([c[0] for c in self.db.execute("SELECT * FROM signals LIMIT 0").description], r))

    def set_status(self, sid: str, status: str, reason: str = "") -> None:
        self.db.execute("UPDATE signals SET status=?, reason=? WHERE signal_id=?", (status, reason, sid))

    def claim_order(self, sid: str, order_key: str, sent_utc: str, account_last3: str, magic: int) -> bool:
        """Reserve the right to send the order BEFORE sending it. False if an order for this signal already exists."""
        cur = self.db.execute("INSERT OR IGNORE INTO orders (order_key, signal_id, sent_utc, account_last3, magic, status) VALUES (?,?,?,?,?, 'claimed')",
                              (order_key, sid, sent_utc, account_last3, magic))
        return cur.rowcount == 1

    def finish_order(self, sid: str, ticket: int | None, retcode: int, status: str) -> None:
        self.db.execute("UPDATE orders SET ticket=?, retcode=?, status=? WHERE signal_id=?", (ticket, retcode, status, sid))

    def orders_in_state(self, status: str) -> list[dict]:
        cur = self.db.execute("SELECT order_key, signal_id, magic, ticket, status FROM orders WHERE status=?", (status,))
        return [dict(zip(("order_key", "signal_id", "magic", "ticket", "status"), r)) for r in cur.fetchall()]

    def shadow_signals(self, strategy: str) -> list[dict]:
        cur = self.db.execute("SELECT signal_id, market, bar_time, direction, lots, risk_usd, status, reason, payload FROM signals WHERE strategy=? AND status IN ('shadow','open')", (strategy,))
        return [dict(zip(("signal_id", "market", "bar_time", "direction", "lots", "risk_usd", "status", "reason", "payload"), r)) for r in cur.fetchall()]

    def save_shadow_result(self, **r) -> bool:
        cols = ("signal_id", "market", "direction", "entry_time", "exit_time", "entry_fill", "exit_fill", "bars_held", "r_price", "r_swap",
                "r_net", "risk_usd", "pnl_usd", "recorded_utc")
        cur = self.db.execute(f"INSERT OR IGNORE INTO shadow_results ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})", [r.get(c) for c in cols])
        return cur.rowcount == 1

    def shadow_results(self) -> list[dict]:
        cur = self.db.execute("SELECT * FROM shadow_results ORDER BY exit_time")
        names = [c[0] for c in cur.description]
        return [dict(zip(names, row)) for row in cur.fetchall()]

    def count(self, table: str) -> int:
        return self.db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]

    def close(self) -> None:
        self.db.close()
