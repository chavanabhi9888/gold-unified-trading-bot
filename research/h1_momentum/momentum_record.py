"""Record-only forward test of the H1 breakout BUY rule. The rules are in FORWARD_RULES.md and are fixed; read it before changing anything here.
SENDS NO ORDERS. Reads GOLD candles from the Standard terminal; writes only data\\h1_momentum\\ and reports\\h1_momentum\\FORWARD_LOG.md.
dashboard_web\\live_prices.py calls run() every minute; the terminal is read at most every 5 minutes, and once right after each new hour.
Also keeps the three GB4 records of FORWARD_RULES_GB4.md (own database and log each).
Usage: python momentum_record.py"""
from __future__ import annotations

import json
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = ROOT / "data" / "h1_momentum"
LOG = ROOT / "reports" / "h1_momentum" / "FORWARD_LOG.md"
TERMINAL = "C:/Program Files/XMTrading MT5/terminal64.exe"
SYMBOL = "GOLD"
SERVER_TZ = ZoneInfo("Europe/Athens")          # XM server time (gold_unified/timezone.py)
IST = ZoneInfo("Asia/Kolkata")

RULES_FROM = datetime(2026, 11, 27, 13, 50, tzinfo=timezone.utc)
STOP_ATR, HOLD, RR, SLIP = 1.5, 48, 3.0, 0.20
H1_BARS, M5_BARS = 1000, 8000
LATE_S, SETTLE_S, EVERY_S = 600, 600, 300
NEEDED, STOP_R = 100, 35.0
DONE = ("stop", "target", "time", "moved stop")

# More records on the same entry signals (rules: FORWARD_RULES_GB4.md). Each has its own database, log and one-trade-at-a-time.
GB4_FROM = datetime(2026, 11, 27, 17, 42, tzinfo=timezone.utc)
GB4_C_FROM = datetime(2026, 11, 27, 17, 52, tzinfo=timezone.utc)
# by_market: target 4R in a strong market, else 3R (otherwise always 4R). lock: when the stop moves to +1R (False = never, True = at touch, "h1 close").
BOOKS = {"gb4": dict(title="GB4 (target 1:4, stop never moved)", history=0.203, stop_r=35.0, by_market=False, lock=False, since=GB4_FROM),
         "gb4_owner": dict(title="GB4 with the owner's rule (at +1R the stop moves to +1R; target 1:4 in a strong market, else 1:3)", history=0.031, stop_r=37.0, by_market=True, lock=True, since=GB4_FROM),
         "gb4_c": dict(title="GB4 rule C (after an H1 candle closes above +1R the stop moves to +1R; target 1:4 in a strong market, else 1:3)", history=0.133, stop_r=22.0,
                       by_market=True, lock="h1 close", since=GB4_C_FROM)}


def to_utc(server: datetime) -> datetime:
    return server.replace(tzinfo=SERVER_TZ).astimezone(timezone.utc)


def to_server(utc: datetime) -> datetime:
    return utc.astimezone(SERVER_TZ).replace(tzinfo=None)


def _db(data: Path, name: str = "record") -> sqlite3.Connection:
    data.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(data / f"{name}.db", timeout=20)
    db.row_factory = sqlite3.Row
    db.execute("""CREATE TABLE IF NOT EXISTS signals (bar_time TEXT PRIMARY KEY, seen_utc TEXT, delay_s INTEGER, close REAL, high24 REAL, atr REAL, body REAL, volume REAL, volume_avg10 REAL,
                  live_spread REAL, state TEXT, entry_time TEXT, fill REAL, stop REAL, target REAL, exit_time TEXT, exit_price REAL, r REAL, r_slip REAL)""")
    if "rr" not in [c[1] for c in db.execute("PRAGMA table_info(signals)")]:
        db.execute("ALTER TABLE signals ADD COLUMN rr REAL")          # target in R, fixed when the signal is saved
    db.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT)")
    return db


def closed_h1(h1, now_server):
    """Candles that are finished: a later candle exists, or the hour ended at least SETTLE_S ago (weekend / daily break)."""
    import pandas as pd
    over = h1.time + pd.Timedelta(hours=1)
    done = (h1.time < h1.time.iloc[-1]) | (over + pd.Timedelta(seconds=SETTLE_S) <= now_server)
    return h1[done & (over <= now_server)].reset_index(drop=True)


def find_new(db, h1, now: datetime, live_spread=None, since: datetime | None = None, rr=None) -> int:
    """h1: finished candles, server time. Saves each signal once, with the figures seen at that moment. rr: target in R for every h1 candle (default 3)."""
    since = since or RULES_FROM
    sys.path.insert(0, str(HERE))
    import backtest as b
    import backtest_volume10 as v
    buy = v.signals(h1, "V1")[0]
    atr = b.atr_before(h1)
    high24 = h1.high.rolling(24).max().shift(1)
    avg10 = h1.tick_volume.rolling(10).mean().shift(1)
    added = 0
    for i in buy.nonzero()[0]:
        bar = h1.time.iat[i].to_pydatetime()
        closes = to_utc(bar + timedelta(hours=1))
        if closes < since or db.execute("SELECT 1 FROM signals WHERE bar_time=?", (str(bar),)).fetchone():
            continue
        delay = int((now - closes).total_seconds())
        db.execute("INSERT INTO signals (bar_time, seen_utc, delay_s, close, high24, atr, body, volume, volume_avg10, live_spread, rr, state) VALUES (?,?,?,?,?,?,?,?,?,?,?,'new')",
                   (str(bar), now.isoformat(timespec="seconds"), delay, float(h1.close.iat[i]), float(high24.iat[i]), float(atr.iat[i]), float(h1.close.iat[i] - h1.open.iat[i]),
                    float(h1.tick_volume.iat[i]), float(avg10.iat[i]), live_spread if delay <= LATE_S else None, RR if rr is None else float(rr[i])))
        added += 1
    db.commit()
    return added


def settle(db, h1_all, h1_done, m5, lock_1r: bool | str = False) -> int:
    """Resolve saved signals in time order. h1_all includes the forming candle (its open time is the next entry); m5: finished M5 candles, server time."""
    sys.path.insert(0, str(ROOT))
    import pandas as pd
    from gold_unified.native_shadow import _spread_eff
    spread = _spread_eff(m5, 0.01).to_numpy(float)
    times = list(h1_all.time)
    index = {t: i for i, t in enumerate(times)}
    changed, free, busy = 0, None, False
    for row in db.execute("SELECT * FROM signals ORDER BY bar_time").fetchall():
        key = row["bar_time"]
        if row["state"] in DONE:
            free = pd.Timestamp(row["exit_time"])
            continue
        if row["state"] in ("skipped", "no_data"):
            continue

        def put(**values):
            nonlocal changed
            if any(row[k] != v for k, v in values.items()):
                db.execute(f"UPDATE signals SET {', '.join(k + '=?' for k in values)} WHERE bar_time=?", (*values.values(), key))
                changed += 1

        if busy:
            put(state="skipped")
            continue
        i = index.get(pd.Timestamp(key))
        if i is None:
            put(state="no_data")
            continue
        if i + 1 >= len(times):
            busy = True                                    # waiting for the next candle (market closed)
            continue
        entry = times[i + 1]
        if m5.time.iloc[0] > entry:
            put(state="no_data")                           # the entry is older than the candles the terminal returned
            continue
        after = m5[m5.time >= entry]
        if not len(after):
            busy = True
            continue
        a = int(after.index[0])
        if m5.time.iat[a] - entry > pd.Timedelta(minutes=15):
            put(state="no_data")
            continue
        if free is not None and m5.time.iat[a] <= free:
            put(state="skipped")
            continue
        dist = STOP_ATR * row["atr"]
        fill = float(m5.open.iat[a]) + float(spread[a])
        rr = row["rr"] or RR
        sl, tp = fill - dist, fill + rr * dist
        last = i + HOLD                                    # last of the HOLD H1 candles after the signal
        full = len(h1_done) > last
        window = m5.iloc[a:]
        if full:
            window = window[window.time < times[last] + pd.Timedelta(hours=1)]
        result, level = None, sl                           # level: the stop now in force
        for n, c in enumerate(window.itertuples()):
            if c.low <= level:
                price = c.open if n > 0 and c.open < level else level
                result = ("stop" if level == sl else "moved stop", c.time, price, (price - fill) / dist)
                break
            if c.high >= tp:
                result = ("target", c.time, tp, rr)
                break
            if lock_1r == "h1 close":                      # this M5 candle ended its hour: the next one is in another hour
                reached = n + 1 < len(window) and window.time.iat[n + 1].floor("h") != c.time.floor("h") and c.close > fill + dist
            else:
                reached = lock_1r and c.high >= fill + dist
            if reached:
                level = fill + dist                        # applies from the next M5 candle
        if result is None and full:
            result = ("time", window.time.iloc[-1], float(window.close.iloc[-1]), (float(window.close.iloc[-1]) - fill) / dist)
        base = dict(entry_time=str(entry), fill=round(fill, 3), stop=round(sl, 3), target=round(tp, 3))
        if result is None:
            put(state="open", **base)
            busy = True
        else:
            state, when, price, r = result
            put(state=state, exit_time=str(when), exit_price=round(float(price), 3), r=float(r), r_slip=float(r - SLIP / dist), **base)
            free = when
    db.commit()
    return changed


def worst_fall(values: list) -> float:
    total = peak = fall = 0.0
    for v in values:
        total += v
        peak = max(peak, total)
        fall = max(fall, peak - total)
    return fall


def report(db, now: datetime, title: str = "H1 breakout BUY", history: float = 0.148, stop_r: float = STOP_R, rules: str = "FORWARD_RULES.md") -> str:
    rows = db.execute("SELECT * FROM signals ORDER BY bar_time").fetchall()
    done = [r for r in rows if r["state"] in DONE]
    values = [r["r"] for r in done]
    L = [f"# {title}: forward record (no orders are placed)", "", f"Rules: `research/h1_momentum/{rules}`. History test average: {history:+.3f}R per trade.", "",
         f"**Finished trades: {len(done)} of {NEEDED}.**" + (" No result yet." if not done else "")]
    if done:
        on_time = [r["r"] for r in done if r["delay_s"] <= LATE_S]
        L += ["", f"Total {sum(values):+.1f}R, average {sum(values) / len(values):+.3f}R, won {sum(v > 0 for v in values)} of {len(values)}.",
              f"With $0.20 slippage per trade: total {sum(r['r_slip'] for r in done):+.1f}R. Without signals seen late: {len(on_time)} trades, total {sum(on_time):+.1f}R.",
              f"Largest fall from the highest total: {worst_fall(values):.1f}R (the test stops at {stop_r:g}R)."]
        if worst_fall(values) >= stop_r:
            L.append("**STOP RULE REACHED: worse than the history test.**")
        elif len(done) >= NEEDED:
            L.append("**Review point reached:** " + ("average zero or below - NOT SUPPORTED." if sum(values) <= 0 else "average above zero - see the rules; this is not proof."))
        else:
            L.append("Too few trades to draw any conclusion.")
    L += ["", "| Signal candle closed (IST) | MT5 H1 candle (server) | Close / 24-candle high | Volume / 10 average | Entry | Stop | Target | State | R | Seen late |", "|---|---|---|---|---|---|---|---|---|---|"]
    for r in reversed(rows):
        bar = datetime.fromisoformat(r["bar_time"])
        when = to_utc(bar + timedelta(hours=1)).astimezone(IST).strftime("%d %b %H:%M")
        f = lambda k: "-" if r[k] is None else f"{r[k]:.2f}"
        L.append(f"| {when} | {bar:%d %b %H:%M} | {r['close']:.2f} / {r['high24']:.2f} | {r['volume']:.0f} / {r['volume_avg10']:.0f} | {f('fill')} | {f('stop')} | {f('target')} "
                 f"| {r['state']} | {f('r')} | {'yes' if r['delay_s'] > LATE_S else 'no'} |")
    L += ["", f"Last candle check: {now.astimezone(IST):%d %b %Y %H:%M} IST (this file is rewritten when a record changes)."]
    return "\n".join(L) + "\n"


def due(last: str | None, now: datetime) -> bool:
    if not last:
        return True
    before = datetime.fromisoformat(last)
    return (now - before).total_seconds() >= EVERY_S or before.replace(minute=0, second=0, microsecond=0) != now.replace(minute=0, second=0, microsecond=0)


def fetch(mt5):
    """(H1 including the forming candle, M5, spread now). MT5 gives server wall-clock time written as if it were UTC."""
    import pandas as pd
    mt5.symbol_select(SYMBOL, True)
    out = []
    for code, n in ((mt5.TIMEFRAME_H1, H1_BARS), (mt5.TIMEFRAME_M5, M5_BARS)):
        rates = mt5.copy_rates_from_pos(SYMBOL, code, 0, n)          # noqa: bar-limit (warm-up for ATR and the 48-hour trade window)
        if rates is None or len(rates) < 500:
            raise RuntimeError("not enough candles")
        d = pd.DataFrame(rates)
        d["time"] = pd.to_datetime(d["time"], unit="s")
        out.append(d[["time", "open", "high", "low", "close", "tick_volume", "spread"]])
    tick = mt5.symbol_info_tick(SYMBOL)
    return out[0], out[1], (round(float(tick.ask - tick.bid), 3) if tick is not None and tick.bid > 0 else None)


def fetch_trend(mt5):
    """H4 and D1 candles for the market-condition check."""
    import pandas as pd
    out = []
    for code in (mt5.TIMEFRAME_H4, mt5.TIMEFRAME_D1):
        rates = mt5.copy_rates_from_pos(SYMBOL, code, 0, H1_BARS)    # noqa: bar-limit (warm-up for the 200 EMA)
        if rates is None or len(rates) < 500:
            raise RuntimeError("not enough candles")
        d = pd.DataFrame(rates)
        d["time"] = pd.to_datetime(d["time"], unit="s")
        out.append(d[["time", "open", "high", "low", "close"]])
    return out


def run_books(h1, done, m5, h4, d1, now, live_spread, data: Path, reports: Path) -> dict:
    sys.path.insert(0, str(HERE))
    import numpy as np
    import backtest_owner_rule as o
    from gold_unified import atomic
    target = {False: np.full(len(done), 4.0), True: np.where(o.strong_market(done, h4, d1), 4.0, 3.0)}
    out = {}
    for name, book in BOOKS.items():
        db = _db(data, name)
        try:
            added = find_new(db, done, now, live_spread, since=book["since"], rr=target[book["by_market"]])
            changed = settle(db, h1, done, m5, lock_1r=book["lock"])
            path = reports / f"FORWARD_LOG_{name}.md"
            if added or changed or not path.exists():
                atomic.write_text(path, report(db, now, book["title"], book["history"], book["stop_r"], "FORWARD_RULES_GB4.md"))
            out[name] = dict(new_signals=added, changed=changed)
        finally:
            db.close()
    return out


def run(now: datetime | None = None, data: Path | None = None, log: Path | None = None, mt5=None) -> dict:
    now, data, log = now or datetime.now(timezone.utc), data or DATA, log or LOG
    db = _db(data)
    try:
        last = db.execute("SELECT value FROM meta WHERE key='checked'").fetchone()
        if not due(last and last[0], now):
            return dict(checked=False)
        sys.path.insert(0, str(ROOT))
        import pandas as pd
        from gold_unified import atomic
        from gold_unified.lock import FileLock
        if mt5 is None:
            import MetaTrader5 as mt5
        with FileLock(ROOT / "work" / "mt5.lock", wait_s=10, ttl_s=120):
            if not mt5.initialize(path=TERMINAL, timeout=15000):
                return dict(checked=False, error="terminal not reachable")
            try:
                h1, m5, live_spread = fetch(mt5)
                h4, d1 = fetch_trend(mt5)
            finally:
                mt5.shutdown()
        server_now = pd.Timestamp(to_server(now))
        done = closed_h1(h1, server_now)
        m5 = m5[m5.time + pd.Timedelta(minutes=5) <= server_now].reset_index(drop=True)
        added = find_new(db, done, now, live_spread)
        changed = settle(db, h1, done, m5)
        db.execute("INSERT OR REPLACE INTO meta VALUES ('checked', ?)", (now.isoformat(timespec="seconds"),))
        db.commit()
        if added or changed or not log.exists():
            log.parent.mkdir(parents=True, exist_ok=True)
            atomic.write_text(log, report(db, now))
        extra = run_books(h1, done, m5, h4, d1, now, live_spread, data, log.parent)
        return dict(checked=True, last_h1=str(done.time.iloc[-1]), new_signals=added, changed=changed, **extra)
    finally:
        db.close()


if __name__ == "__main__":
    print(run())
