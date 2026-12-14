"""MA 15m and 30m PROTECT-ONCE, RECORD ONLY (owner's request, 4 Dec 2026). Places no order, reads no bot ledger or setting, and writes only data/m15_once.db and data/m30_once.db.

Rules, as tested in research/ma_trail_all_tf (2015-2022; chosen from 272 patterns, so the old result is probably too good):
  entry  every EMA 20/50 cross on a closed GOLD candle of the timeframe, at the next candle's open
  stop   M15: 4 x ATR(14) from the entry; M30: 1.5 x ATR(14)          target: none
  lock   once the price has been half the first stop in profit, the stop goes to one tenth of the first stop in profit (at that candle's close) and is not trailed further
  exit   the stop, the close of the opposite cross candle, or the close of the 240th candle
Spread 0.26 is assumed (a BUY pays it at the entry, a SELL at the exit). No slippage, no overnight fee. Amounts are for 0.01 lot.
Only crosses that close after the first run are recorded; they are rebuilt from the candles, so nothing is lost while the laptop is off. Run with the trade charts (every 5 minutes)."""
from __future__ import annotations

import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(HERE), str(ROOT)]
import m15_carry as C  # noqa: E402
from ma_demo import rules  # noqa: E402

# One line per pattern: minutes of the candle and the first stop in ATR.
PATTERNS = {"MA15_ONCE": dict(minutes=15, stop_atr=4.0, db=ROOT / "data" / "m15_once.db"), "MA30_ONCE": dict(minutes=30, stop_atr=1.5, db=ROOT / "data" / "m30_once.db")}
ARM, LOCK, HOLD = 0.5, 0.1, 240                                                        # in first-stop distances; HOLD in candles


def trades(candles: pd.DataFrame, now: pd.Timestamp, start: pd.Timestamp, minutes: int, stop_atr: float) -> list[dict]:
    """The recorded trades of crosses that closed after `start`. candles: time (server), open, high, low, close, the forming candle may be last. now, start: server time."""
    d, step = candles.reset_index(drop=True), pd.Timedelta(minutes=minutes)
    done = d[d.time + step <= now]
    if len(done) < 500:
        return []
    cross, atr = rules.averages(done, 20, 50)[2], rules.atr14(done)
    out = []
    for i in range(499, len(done)):
        closed, j = done.time.iat[i] + step, i + 1
        if not cross[i] or closed <= start or j >= len(d):
            continue
        side = int(cross[i])
        add = 0.0 if side > 0 else C.SPREAD                                            # a SELL closes at the Ask
        entry = float(d.open.iat[j]) + (C.SPREAD if side > 0 else 0.0)
        risk = stop_atr * float(atr.iat[i])
        stop, best, armed = entry - side * risk, 0.0, False
        t = dict(bar_time=str(done.time.iat[i]), direction=side, open_utc=C.utc_iso(d.time.iat[j]), entry=round(entry, 2), stop=round(stop, 2), sl_now=round(stop, 2),
                 status="open", exit=None, close_utc=None, pnl=None, r=None, rule=None)
        for k in range(j, len(d)):
            price = rule = when = None
            if side * (float(d.low.iat[k] if side > 0 else d.high.iat[k]) + add - stop) <= 0:
                opened = float(d.open.iat[k]) + add
                price, when = (opened if side * (opened - stop) < 0 else stop), d.time.iat[k]
                rule = "moved stop (small profit)" if side * (stop - entry) > 0 else (f"first stop ({stop_atr:g} x ATR)" if abs(stop - (entry - side * risk)) < 1e-9 else "moved stop")
            elif k < len(done):
                close = float(d.close.iat[k]) + add
                if cross[k] == -side:
                    price, rule, when = close, "opposite crossover", d.time.iat[k] + step
                elif k - j + 1 >= HOLD:
                    price, rule, when = close, f"{HOLD} candles passed", d.time.iat[k] + step
                else:
                    best = max(best, side * (float(d.high.iat[k] if side > 0 else d.low.iat[k]) + add - entry))
                    armed = armed or best >= ARM * risk
                    if armed:                                                          # never beyond the closing price, never loosened
                        new = entry + side * min(LOCK * risk, side * (close - entry))
                        if side * (new - stop) > 0:
                            stop = new
                            t["sl_now"] = round(stop, 2)
            if price is not None:
                move = side * (price - entry)
                t.update(status="closed", exit=round(price, 2), close_utc=C.utc_iso(when), pnl=round(move, 2), r=round(move / risk, 3), rule=rule)
                break
        out.append(t)
    return out


def open_db(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(path, timeout=20)
    c.execute("CREATE TABLE IF NOT EXISTS trades (bar_time TEXT PRIMARY KEY, direction INTEGER, open_utc TEXT, entry REAL, stop REAL, sl_now REAL, status TEXT, exit REAL, close_utc TEXT, pnl REAL, r REAL, rule TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT)")
    return c


def fetch() -> dict[int, pd.DataFrame]:
    import MetaTrader5 as mt5
    from gold_unified.lock import FileLock
    with FileLock(ROOT / "work" / "mt5.lock", wait_s=60, ttl_s=120):
        if not mt5.initialize(path=C.STD_TERMINAL, timeout=20000):
            raise RuntimeError(f"Standard terminal not reachable: {mt5.last_error()}")
        try:
            raw = {m: mt5.copy_rates_from_pos("GOLD", getattr(mt5, f"TIMEFRAME_M{m}"), 0, C.CANDLES) for m in (15, 30)}        # noqa: bar-limit (warm-up of the averages)
        finally:
            mt5.shutdown()
    out = {}
    for m, r in raw.items():
        if r is None or len(r) == 0:
            raise RuntimeError(f"no M{m} candles")
        d = pd.DataFrame(r)
        d["time"] = pd.to_datetime(d["time"], unit="s")
        out[m] = d[["time", "open", "high", "low", "close"]]
    return out


def main() -> str:
    now = datetime.now(timezone.utc)
    candles = fetch()
    said = []
    for name, p in PATTERNS.items():
        db = open_db(p["db"])
        try:
            start = C.started(db, now)
            C.save(db, trades(candles[p["minutes"]], C.server_of(now), C.server_of(start), p["minutes"], p["stop_atr"]))
            n = dict(db.execute("SELECT status, COUNT(*) FROM trades GROUP BY status").fetchall())
            db.execute("INSERT OR REPLACE INTO meta VALUES ('last_ok', ?)", (now.isoformat(timespec="seconds"),))
            db.commit()
            said.append(f"{name} since {start.isoformat(timespec='seconds')}: {n.get('closed', 0)} closed, {n.get('open', 0)} open")
        finally:
            db.close()
    return "; ".join(said)


if __name__ == "__main__":
    print(main())
