"""Demo execution ledger (data/demo_ledger.db). Completely separate from the shadow ledger and from any backtest result.
One row per signal seen, per decision (with every check and reason), per order request, per broker deal, per modification, per trade (entry and exit reasons),
per equity snapshot, per event/error, and the owner's manual notes."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS signals_seen (
    signal_id TEXT PRIMARY KEY, ts_utc TEXT NOT NULL, strategy TEXT NOT NULL, version TEXT, market TEXT, symbol TEXT, direction INTEGER, bar_time TEXT, timeframe TEXT,
    entry_ref REAL, sl REAL, tp REAL, news_class TEXT, source TEXT, payload TEXT);
CREATE TABLE IF NOT EXISTS decisions (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ts_utc TEXT NOT NULL, signal_id TEXT NOT NULL, strategy TEXT, decision TEXT NOT NULL, reasons TEXT, checks TEXT);
CREATE TABLE IF NOT EXISTS orders (
    order_key TEXT PRIMARY KEY, signal_id TEXT NOT NULL UNIQUE, ts_utc TEXT NOT NULL, strategy TEXT, symbol TEXT, direction INTEGER, lots REAL, req_price REAL, sl REAL, tp REAL,
    magic INTEGER, comment TEXT, spread_at_request REAL, status TEXT NOT NULL, retcode INTEGER, retmsg TEXT, order_ticket INTEGER, position_ticket INTEGER);
CREATE TABLE IF NOT EXISTS trades (
    ticket INTEGER PRIMARY KEY, signal_id TEXT, strategy TEXT, version TEXT, market TEXT, symbol TEXT, group_name TEXT, direction INTEGER, lots REAL, timeframe TEXT,
    open_time TEXT, open_price REAL, sl_initial REAL, tp_initial REAL, sl_current REAL, tp_current REAL, protective_tp INTEGER, risk_usd REAL, entry_reason TEXT,
    spread_open REAL, slippage_open REAL, status TEXT NOT NULL, close_time TEXT, close_price REAL, exit_reason TEXT, commission REAL, swap REAL, profit REAL, fee REAL,
    net_pnl REAL, net_r REAL, balance_before REAL, equity_before REAL);
CREATE TABLE IF NOT EXISTS modifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ts_utc TEXT NOT NULL, ticket INTEGER NOT NULL, kind TEXT NOT NULL, old_value REAL, new_value REAL, reason TEXT, ok INTEGER);
CREATE TABLE IF NOT EXISTS deals (
    deal_ticket INTEGER PRIMARY KEY, position_ticket INTEGER, ts_utc TEXT, symbol TEXT, type INTEGER, entry INTEGER, volume REAL, price REAL, commission REAL, swap REAL,
    profit REAL, fee REAL, reason_code INTEGER, comment TEXT);
CREATE TABLE IF NOT EXISTS equity_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ts_utc TEXT NOT NULL, balance REAL, equity REAL, floating REAL, margin_free REAL, open_positions INTEGER);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ts_utc TEXT NOT NULL, level TEXT NOT NULL, step TEXT NOT NULL, message TEXT);
CREATE TABLE IF NOT EXISTS notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ts_utc TEXT NOT NULL, scope TEXT NOT NULL, ref TEXT, text TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS state (key TEXT PRIMARY KEY, value TEXT);
"""


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class DemoLedger:
    def __init__(self, path: str | Path):
        self.path = str(path)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.path, isolation_level=None, timeout=60)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript(SCHEMA)
        have = {r[1] for r in self.db.execute("PRAGMA table_info(trades)").fetchall()}
        for col, typ in (("exit_type", "TEXT"), ("virtual_equity", "REAL"), ("real_risk_pct", "REAL"), ("feed_offset", "REAL"), ("hold_hours_limit", "REAL"),
                         ("risk_price_usd", "REAL"), ("risk_costs_usd", "REAL"), ("usd_per_price_unit", "REAL"), ("conversion_rate", "REAL"), ("swap_night_usd", "REAL"), ("reference_equity", "REAL"),
                         ("reference_risk_pct", "REAL"), ("reward_usd", "REAL")):
            if col not in have:
                self.db.execute(f"ALTER TABLE trades ADD COLUMN {col} {typ}")

    # ------------------------------------------------------------------ generic
    def _insert(self, table: str, row: dict, ignore: bool = False) -> bool:
        cols = list(row)
        cur = self.db.execute(f"INSERT {'OR IGNORE ' if ignore else ''}INTO {table} ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})", [row[c] for c in cols])
        return cur.rowcount == 1

    def _update(self, table: str, key: str, key_val, fields: dict) -> None:
        self.db.execute(f"UPDATE {table} SET {','.join(f'{k}=?' for k in fields)} WHERE {key}=?", (*fields.values(), key_val))

    def rows(self, sql: str, args: tuple = ()) -> list[dict]:
        cur = self.db.execute(sql, args)
        names = [c[0] for c in cur.description]
        return [dict(zip(names, r)) for r in cur.fetchall()]

    # ------------------------------------------------------------------ signals and decisions
    def add_signal(self, **s) -> bool:
        s.setdefault("ts_utc", now_iso())
        if isinstance(s.get("payload"), (dict, list)):
            s["payload"] = json.dumps(s["payload"], default=str)
        return self._insert("signals_seen", s, ignore=True)

    def has_signal(self, signal_id: str) -> bool:
        return self.db.execute("SELECT 1 FROM signals_seen WHERE signal_id=?", (signal_id,)).fetchone() is not None

    def add_decision(self, signal_id: str, strategy: str, decision: str, reasons: list, checks: list) -> None:
        self._insert("decisions", dict(ts_utc=now_iso(), signal_id=signal_id, strategy=strategy, decision=decision, reasons=json.dumps(reasons), checks=json.dumps(checks)))

    def decided(self, signal_id: str) -> bool:
        return self.db.execute("SELECT 1 FROM decisions WHERE signal_id=?", (signal_id,)).fetchone() is not None

    # ------------------------------------------------------------------ orders and trades
    def claim_order(self, row: dict) -> bool:
        """Reserve the order BEFORE sending it (idempotent). False if this signal already has an order (duplicate prevention)."""
        row = dict(row, ts_utc=now_iso(), status="claimed")
        return self._insert("orders", row, ignore=True)

    def update_order(self, signal_id: str, **f) -> None:
        self._update("orders", "signal_id", signal_id, f)

    def add_trade(self, **t) -> None:
        self._insert("trades", t, ignore=True)

    def update_trade(self, ticket: int, **f) -> None:
        self._update("trades", "ticket", ticket, f)

    def open_trades(self, strategy: str | None = None) -> list[dict]:
        if strategy:
            return self.rows("SELECT * FROM trades WHERE status='OPEN' AND strategy=?", (strategy,))
        return self.rows("SELECT * FROM trades WHERE status='OPEN'")

    def closed_trades(self, since_iso: str | None = None) -> list[dict]:
        if since_iso:
            return self.rows("SELECT * FROM trades WHERE status='CLOSED' AND close_time>=? ORDER BY close_time", (since_iso,))
        return self.rows("SELECT * FROM trades WHERE status='CLOSED' ORDER BY close_time")

    def add_modification(self, ticket: int, kind: str, old, new, reason: str, ok: bool) -> None:
        self._insert("modifications", dict(ts_utc=now_iso(), ticket=ticket, kind=kind, old_value=old, new_value=new, reason=reason, ok=int(ok)))

    def add_deal(self, **d) -> None:
        self._insert("deals", d, ignore=True)

    # ------------------------------------------------------------------ snapshots, events, notes, state
    def snapshot(self, balance: float, equity: float, margin_free: float, open_positions: int) -> None:
        self._insert("equity_snapshots", dict(ts_utc=now_iso(), balance=balance, equity=equity, floating=equity - balance, margin_free=margin_free, open_positions=open_positions))

    def log(self, level: str, step: str, message: str) -> None:
        self._insert("events", dict(ts_utc=now_iso(), level=level, step=step, message=str(message)[:1500]))

    def add_note(self, scope: str, text: str, ref: str | None = None) -> None:
        self._insert("notes", dict(ts_utc=now_iso(), scope=scope, ref=ref, text=text))

    def get_state(self, key: str, default=None):
        r = self.db.execute("SELECT value FROM state WHERE key=?", (key,)).fetchone()
        return default if r is None else r[0]

    def set_state(self, key: str, value) -> None:
        self.db.execute("INSERT INTO state (key, value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, str(value)))

    def count(self, table: str) -> int:
        return self.db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]

    def close(self) -> None:
        self.db.close()
