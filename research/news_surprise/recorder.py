"""Record-only test of the idea "red USD news worse for the dollar -> buy gold, better -> sell gold". The rules are in SPEC.md and are fixed; read it before changing anything here.
SENDS NO ORDERS. Reads reports\\trade_charts\\ff_calendar.json and GOLD tick history from the Standard terminal; writes only data\\news_surprise\\ and reports\\news_surprise\\LOG.md.
dashboard_web\\live_prices.py calls run() every minute. The terminal is touched only when a release is at least 62 minutes old and its prices are not saved yet.
Usage: python recorder.py"""
from __future__ import annotations

import gzip
import json
import random
import sqlite3
import sys
from bisect import bisect_left
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from gold_unified import atomic  # noqa: E402

CALENDAR = ROOT / "reports" / "trade_charts" / "ff_calendar.json"
DATA = ROOT / "data" / "news_surprise"
LOG = ROOT / "reports" / "news_surprise" / "LOG.md"
TERMINAL = "C:/Program Files/XMTrading MT5/terminal64.exe"
SYMBOL = "GOLD"
SERVER_TZ = ZoneInfo("Europe/Athens")          # XM server time (gold_unified/timezone.py)
IST = ZoneInfo("Asia/Kolkata")

RULES_FROM = datetime(2026, 11, 27, 4, 15, tzinfo=timezone.utc)
GIVE_UP_ACTUAL_S = 3 * 3600
ENTRIES, EXITS, PRIMARY = (1, 5, 15), (30, 60), "5-60"
QUOTE_WITHIN_S = 60
BEFORE_MIN, AFTER_MIN, READY_MIN = 5, 61, 62
RETRY_TICKS_S = 600
GIVE_UP_TICKS_S = 3 * 86400
NEEDED = 40
DIRECTION = {"USD_BETTER": -1, "USD_WORSE": 1}
SIDE = {1: "BUY", -1: "SELL", 0: "no trade"}


def _db(data: Path) -> sqlite3.Connection:
    data.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(data / "records.db", timeout=20)
    db.row_factory = sqlite3.Row
    db.execute("""CREATE TABLE IF NOT EXISTS releases (release_utc TEXT PRIMARY KEY, sample TEXT, state TEXT, events TEXT, verdict TEXT, direction INTEGER, decided_utc TEXT, delay_s INTEGER,
                  outcome TEXT, tried_utc TEXT)""")
    return db


# ------------------------------------------------------------------------------------------------ verdict (saved once, from the calendar only)
def red_figures(events: list) -> list:
    return [e for e in events if e.get("impact") == "High" and e.get("forecast")]


def verdict(figures: list) -> str:
    if any(not e.get("actual") for e in figures):
        return "INCOMPLETE"
    marks = {int(e.get("better") or 0) for e in figures}
    if any(not int(e.get("better") or 0) and e["actual"] != e["forecast"] for e in figures):
        return "UNCLEAR"
    if {1, 2} <= marks:
        return "MIXED"
    return "USD_BETTER" if 1 in marks else "USD_WORSE" if 2 in marks else "IN_LINE"


def collect(db: sqlite3.Connection, calendar: dict, now: datetime) -> int:
    """Open a row for every released red figure group and save its verdict once. Returns the number of rows changed."""
    if calendar.get("source") != "page":
        return 0
    groups: dict[datetime, list] = {}
    for e in calendar.get("events") or []:
        if "actual" not in e or not e.get("timed", True):
            continue
        t = datetime.fromisoformat(e["date"]).astimezone(timezone.utc)
        if t <= now:
            groups.setdefault(t, []).append(e)
    changed = 0
    for t, events in groups.items():
        if not red_figures(events):
            continue
        key = t.isoformat(timespec="seconds")
        row = db.execute("SELECT state FROM releases WHERE release_utc=?", (key,)).fetchone()
        if row is None:
            db.execute("INSERT INTO releases (release_utc, sample, state, events, direction) VALUES (?,?,?,?,0)", (key, "forward" if t >= RULES_FROM else "before_rules", "waiting", json.dumps(events)))
            changed += 1
        elif row["state"] == "waiting":
            db.execute("UPDATE releases SET events=? WHERE release_utc=?", (json.dumps(events), key))
    for r in db.execute("SELECT * FROM releases WHERE state='waiting'").fetchall():
        figures = red_figures(json.loads(r["events"]))
        age = (now - datetime.fromisoformat(r["release_utc"])).total_seconds()
        v = verdict(figures)
        if v == "INCOMPLETE" and age < GIVE_UP_ACTUAL_S:
            continue
        db.execute("UPDATE releases SET state='decided', verdict=?, direction=?, decided_utc=?, delay_s=? WHERE release_utc=?",
                   (v, DIRECTION.get(v, 0), now.isoformat(timespec="seconds"), int(age), r["release_utc"]))
        changed += 1
    db.commit()
    return changed


# ------------------------------------------------------------------------------------------------ prices (from tick history)
def fetch_ticks(mt5, release: datetime) -> list[tuple[float, float, float]]:
    """[(utc epoch seconds, bid, ask)] from BEFORE_MIN before to AFTER_MIN after the release. MT5 takes and returns server wall-clock time written as if it were UTC."""
    def as_server(t: datetime) -> datetime:
        return t.astimezone(SERVER_TZ).replace(tzinfo=timezone.utc)

    raw = mt5.copy_ticks_range(SYMBOL, as_server(release - timedelta(minutes=BEFORE_MIN)), as_server(release + timedelta(minutes=AFTER_MIN)), mt5.COPY_TICKS_ALL)
    out = []
    for x in (raw if raw is not None else []):
        wall = datetime.fromtimestamp(int(x["time_msc"]) / 1000, timezone.utc).replace(tzinfo=SERVER_TZ)
        bid, ask = float(x["bid"]), float(x["ask"])
        if bid > 0 and ask >= bid:
            out.append((wall.timestamp(), bid, ask))
    return sorted(out, key=lambda q: q[0])


def measure(ticks: list, release: datetime, direction: int) -> dict:
    """Prices around one release. For a release with no trade the trade figures are those of a BUY, kept only for comparison."""
    t0, times = release.timestamp(), [q[0] for q in ticks]

    def at(minute: float):
        i = bisect_left(times, t0 + minute * 60)
        return i if i < len(ticks) and times[i] - (t0 + minute * 60) <= QUOTE_WITHIN_S else None

    i0 = bisect_left(times, t0) - 1
    ref = ticks[i0] if i0 >= 0 and t0 - times[i0] <= QUOTE_WITHIN_S else None
    minutes = {}
    for m in range(0, 61):
        i = at(m)
        if i is not None:
            minutes[str(m)] = [round(ticks[i][1], 2), round(ticks[i][2], 2)]
    spreads = [a - b for t, b, a in ticks if t0 <= t < t0 + 300]
    d = direction or 1
    trades = {}
    for a in ENTRIES:
        for b in EXITS:
            i, j = at(a), at(b)
            if i is None or j is None or j <= i:
                continue
            entry = ticks[i][2] if d > 0 else ticks[i][1]
            path = [d * ((q[1] if d > 0 else q[2]) - entry) for q in ticks[i:j + 1]]        # marked at the price the trade would close at
            trades[f"{a}-{b}"] = dict(pnl=round(path[-1], 2), worst=round(min(path), 2), best=round(max(path), 2))
    return dict(side="long" if d > 0 else "short", hypothetical=direction == 0, ref_mid=round((ref[1] + ref[2]) / 2, 2) if ref else None, ref_spread=round(ref[2] - ref[1], 2) if ref else None,
                max_spread_5m=round(max(spreads), 2) if spreads else None, minutes=minutes, trades=trades, ticks=len(ticks))


def pending(db: sqlite3.Connection, now: datetime) -> list:
    out = []
    for r in db.execute("SELECT * FROM releases WHERE state='decided' ORDER BY release_utc").fetchall():
        old_enough = now >= datetime.fromisoformat(r["release_utc"]) + timedelta(minutes=READY_MIN)
        rested = not r["tried_utc"] or (now - datetime.fromisoformat(r["tried_utc"])).total_seconds() >= RETRY_TICKS_S
        if old_enough and rested:
            out.append(r)
    return out


def save_prices(db: sqlite3.Connection, mt5, row, data: Path, now: datetime) -> str:
    release = datetime.fromisoformat(row["release_utc"])
    ticks = fetch_ticks(mt5, release)
    got = measure(ticks, release, row["direction"])
    complete = got["ref_mid"] is not None and len(got["trades"]) == len(ENTRIES) * len(EXITS)
    gave_up = (now - release).total_seconds() >= GIVE_UP_TICKS_S
    if not complete and not gave_up:
        db.execute("UPDATE releases SET tried_utc=? WHERE release_utc=?", (now.isoformat(timespec="seconds"), row["release_utc"]))
        db.commit()
        return "retry"
    if ticks:
        (data / "ticks").mkdir(parents=True, exist_ok=True)
        text = "utc_epoch,bid,ask\n" + "".join(f"{t:.3f},{b},{a}\n" for t, b, a in ticks)
        atomic.write_bytes(data / "ticks" / f"{release:%Y%m%d_%H%M}.csv.gz", gzip.compress(text.encode()))
    state = "measured" if complete else "no_prices"
    db.execute("UPDATE releases SET state=?, outcome=?, tried_utc=? WHERE release_utc=?", (state, json.dumps(got), now.isoformat(timespec="seconds"), row["release_utc"]))
    db.commit()
    return state


# ------------------------------------------------------------------------------------------------ report
def summary(values: list) -> dict | None:
    if not values:
        return None
    rng = random.Random(1)
    means = sorted(sum(rng.choices(values, k=len(values))) / len(values) for _ in range(5000))
    trimmed = sorted(values)[:-2]
    return dict(n=len(values), mean=sum(values) / len(values), wins=sum(v > 0 for v in values), lo=means[124], hi=means[4874], mean_less_best2=sum(trimmed) / len(trimmed) if trimmed else None)


def report(db: sqlite3.Connection) -> str:
    rows = db.execute("SELECT * FROM releases ORDER BY release_utc DESC").fetchall()
    scored = []
    for r in rows:
        if r["sample"] == "forward" and r["direction"] and r["state"] == "measured":
            scored.append((json.loads(r["outcome"])["trades"][PRIMARY]["pnl"], r["delay_s"]))
    L = ["# News surprise record (no orders are placed)", "", "Rules: `research/news_surprise/SPEC.md`. Dollar figures are per 0.01 lot, spread included, no stop.", ""]
    s = summary([p for p, _ in scored])
    L.append(f"**Counted releases: {len(scored)} of {NEEDED} needed.**" + ("" if s else " No result yet."))
    if s:
        L += ["", f"Primary (enter +5 min, exit +60 min): average ${s['mean']:+.2f}, {s['wins']} of {s['n']} positive, 95% range ${s['lo']:+.2f} to ${s['hi']:+.2f}.",
              f"Verdict was available within 5 minutes for {sum(d <= 300 for _, d in scored)} of {len(scored)}."]
        if len(scored) < NEEDED:
            L.append("Too few releases to draw any conclusion.")
        else:
            ok = s["mean"] > 0 and s["lo"] > 0 and s["mean_less_best2"] > 0
            L.append("All three pass conditions are met." if ok else "The pass conditions are NOT met: the idea is not supported.")
    L += ["", "| Release (IST) | Counted | Red figures: actual / forecast | Verdict | Gold | Seen after | +5 to +60 | Worst on the way | Max spread, first 5 min |", "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        figs = "; ".join(f"{e['title']} {e.get('actual') or '?'} / {e['forecast']}" for e in red_figures(json.loads(r["events"])))
        out = json.loads(r["outcome"]) if r["outcome"] else {}
        tr = out.get("trades", {}).get(PRIMARY)
        result = (f"${tr['pnl']:+.2f}" + (" (buy side, comparison only)" if out.get("hypothetical") else "")) if tr else ("no prices" if r["state"] == "no_prices" else "waiting")
        seen = f"{r['delay_s'] // 60} min" if r["delay_s"] is not None else "-"
        when = datetime.fromisoformat(r["release_utc"]).astimezone(IST).strftime("%d %b %H:%M")
        L.append(f"| {when} | {'yes' if r['sample'] == 'forward' else 'no (before rules)'} | {figs} | {r['verdict'] or 'waiting'} | {SIDE[r['direction']] if r['verdict'] else '-'} | {seen} | {result} "
                 f"| {'$' + format(tr['worst'], '+.2f') if tr else '-'} | {out.get('max_spread_5m') if out.get('max_spread_5m') is not None else '-'} |")
    return "\n".join(L) + "\n"


# ------------------------------------------------------------------------------------------------ entry point
def run(now: datetime | None = None, calendar_path: Path | None = None, data: Path | None = None, log: Path | None = None, mt5=None) -> dict:
    now, data, log = now or datetime.now(timezone.utc), data or DATA, log or LOG
    try:
        calendar = json.loads((calendar_path or CALENDAR).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        calendar = {}
    db = _db(data)
    try:
        changed = collect(db, calendar, now)
        todo = pending(db, now)
        priced = None
        if todo:                                            # one release per run keeps the minute task short
            from gold_unified.lock import FileLock
            if mt5 is None:
                import MetaTrader5 as mt5
            row = min(todo, key=lambda r: r["tried_utc"] or "")
            with FileLock(ROOT / "work" / "mt5.lock", wait_s=10, ttl_s=120):
                if mt5.initialize(path=TERMINAL, timeout=15000):
                    try:
                        mt5.symbol_select(SYMBOL, True)
                        priced = save_prices(db, mt5, row, data, now)
                    finally:
                        mt5.shutdown()
        if changed or priced in ("measured", "no_prices") or not log.exists():
            log.parent.mkdir(parents=True, exist_ok=True)
            atomic.write_text(log, report(db))
        return dict(changed=changed, priced=priced, waiting_prices=len(todo))
    finally:
        db.close()


if __name__ == "__main__":
    print(run())
