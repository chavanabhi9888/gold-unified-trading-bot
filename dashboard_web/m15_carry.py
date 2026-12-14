"""MA 15m CARRY, RECORD ONLY (owner's request, 4 Dec 2026). Places no order, reads no bot ledger or setting, and writes only data/m15_carry.db.

Rules, as tested in research/ma_m15 (failed the bar: 5 of 8 years; most of the profit came from the 10 best trades):
  entry  EMA 20/50 cross on a closed M15 GOLD candle (not when it closes at or after 23:12 server time), at the next candle's open
  stop   3 x ATR(14) of M15 from the entry          target and trailing: none
  exit   the close of the next opposite cross candle, or the stop
Spread 0.26 is assumed (a BUY pays it at the entry, a SELL at the exit). No slippage, no overnight fee. Amounts are for 0.01 lot.
Only crosses that close after the first run are recorded; they are rebuilt from the candles, so nothing is lost while the laptop is off. Run with the trade charts (every 5 minutes)."""
from __future__ import annotations

import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from ma_demo import rules  # noqa: E402

DB = ROOT / "data" / "m15_carry.db"
STRATEGY = "MA15_CARRY"
SERVER_TZ = ZoneInfo("Europe/Athens")
STD_TERMINAL = "C:/Program Files/XMTrading MT5/terminal64.exe"
STOP_ATR, SPREAD, CANDLES, STEP = 3.0, 0.26, 3000, pd.Timedelta(minutes=15)


def server_of(utc: datetime) -> pd.Timestamp:
    return pd.Timestamp(utc.astimezone(SERVER_TZ).replace(tzinfo=None))


def utc_iso(server) -> str:
    return pd.Timestamp(server).to_pydatetime().replace(tzinfo=SERVER_TZ).astimezone(timezone.utc).isoformat(timespec="seconds")


def trades(m15: pd.DataFrame, now: pd.Timestamp, start: pd.Timestamp) -> list[dict]:
    """The recorded trades of crosses that closed after `start`. m15: time (server), open, high, low, close, the forming candle may be last. now, start: server time."""
    m15 = m15.reset_index(drop=True)
    done = m15[m15.time + STEP <= now]
    if len(done) < 500:
        return []
    cross, atr = rules.averages(done, 20, 50)[2], rules.atr14(done)
    out = []
    for i in range(499, len(done)):
        closed = done.time.iat[i] + STEP
        minute = closed.hour * 60 + closed.minute
        j = i + 1
        if not cross[i] or closed <= start or not 0 < minute < rules.LATE_MINUTE or j >= len(m15) or m15.time.iat[j] != closed:
            continue
        side = int(cross[i])
        add = 0.0 if side > 0 else SPREAD                                              # a SELL closes at the Ask
        entry = float(m15.open.iat[j]) + (SPREAD if side > 0 else 0.0)
        risk = STOP_ATR * float(atr.iat[i])
        stop = entry - side * risk
        t = dict(bar_time=str(done.time.iat[i]), direction=side, open_utc=utc_iso(closed), entry=round(entry, 2), stop=round(stop, 2), status="open", exit=None, close_utc=None, pnl=None, r=None, rule=None)
        for k in range(j, len(m15)):
            worst = float(m15.low.iat[k] if side > 0 else m15.high.iat[k]) + add
            price = rule = when = None
            if side * (worst - stop) <= 0:
                opened = float(m15.open.iat[k]) + add
                price, rule, when = (opened if side * (opened - stop) < 0 else stop), "stop (3 x ATR)", m15.time.iat[k]
            elif k < len(done) and cross[k] == -side:
                price, rule, when = float(m15.close.iat[k]) + add, "opposite crossover", m15.time.iat[k] + STEP
            if price is not None:
                move = side * (price - entry)
                t.update(status="closed", exit=round(price, 2), close_utc=utc_iso(when), pnl=round(move, 2), r=round(move / risk, 3), rule=rule)
                break
        out.append(t)
    return out


def open_db(path: Path = DB) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(path, timeout=20)
    c.execute("CREATE TABLE IF NOT EXISTS trades (bar_time TEXT PRIMARY KEY, direction INTEGER, open_utc TEXT, entry REAL, stop REAL, status TEXT, exit REAL, close_utc TEXT, pnl REAL, r REAL, rule TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT)")
    return c


def save(db: sqlite3.Connection, rows: list[dict]) -> None:
    for t in rows:
        old = db.execute("SELECT status FROM trades WHERE bar_time=?", (t["bar_time"],)).fetchone()
        if old and old[0] == "closed":                                                 # a finished trade is never rewritten
            continue
        db.execute(f"INSERT OR REPLACE INTO trades ({','.join(t)}) VALUES ({','.join('?' * len(t))})", tuple(t.values()))
    db.commit()


def started(db: sqlite3.Connection, now: datetime) -> datetime:
    db.execute("INSERT OR IGNORE INTO meta VALUES ('start_utc', ?)", (now.isoformat(timespec="seconds"),))
    db.commit()
    return datetime.fromisoformat(db.execute("SELECT value FROM meta WHERE key='start_utc'").fetchone()[0])


def fetch() -> pd.DataFrame:
    import MetaTrader5 as mt5
    from gold_unified.lock import FileLock
    with FileLock(ROOT / "work" / "mt5.lock", wait_s=60, ttl_s=120):
        if not mt5.initialize(path=STD_TERMINAL, timeout=20000):
            raise RuntimeError(f"Standard terminal not reachable: {mt5.last_error()}")
        try:
            r = mt5.copy_rates_from_pos("GOLD", mt5.TIMEFRAME_M15, 0, CANDLES)        # noqa: bar-limit (warm-up of the averages)
        finally:
            mt5.shutdown()
    if r is None or len(r) == 0:
        raise RuntimeError("no M15 candles")
    d = pd.DataFrame(r)
    d["time"] = pd.to_datetime(d["time"], unit="s")
    return d[["time", "open", "high", "low", "close"]]


def main() -> str:
    now = datetime.now(timezone.utc)
    db = open_db()
    try:
        start = started(db, now)
        save(db, trades(fetch(), server_of(now), server_of(start)))
        n = dict(db.execute("SELECT status, COUNT(*) FROM trades GROUP BY status").fetchall())
        db.execute("INSERT OR REPLACE INTO meta VALUES ('last_ok', ?)", (now.isoformat(timespec="seconds"),))
        db.commit()
        return f"recording since {start.isoformat(timespec='seconds')}: {n.get('closed', 0)} closed, {n.get('open', 0)} open"
    finally:
        db.close()


if __name__ == "__main__":
    print(main())
