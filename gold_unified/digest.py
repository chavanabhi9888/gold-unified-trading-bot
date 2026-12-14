"""Twice-daily Telegram digest (12:00 AM and 12:00 PM IST): for every strategy, in a few lines, the SIGNAL (latest and what the demo did with it), WHY it fired, WHY NOT now (the exact condition that is missing) and WHEN it is next checked,
plus one chart that shows the levels the strategies are waiting for. Read-only: it never sends an order and never writes to a ledger.

Every "why not" is computed from the closed candles and the rules of the frozen strategies (P6/P9b trend filters, S4/S4N Donchian-80 with EMA50 slope, forward_h4b session range, forward_h4pb EMA pullback).
"""
from __future__ import annotations

import html
import io
import json
import re
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from . import atomic
from .newscal import NewsCalendar
from .timezone import server_to_utc, utc_to_server

IST = ZoneInfo("Asia/Kolkata")
ROOT = Path(__file__).resolve().parent.parent
STRATS = ["P6", "P9b", "S4", "S4N", "forward_h4b_native", "forward_h4pb_native"]
BTC_KEY = "S4_BTC"            # BTCUSD demo of S4 (btc_demo package, its own ledger); shown after the gold strategies
LABEL = {"P6": "P6", "P9b": "P9b", "S4": "S4", "S4N": "S4N", "forward_h4b_native": "h4b", "forward_h4pb_native": "h4pb"}
TFMIN = {"P6": 15, "P9b": 15, "S4": 240, "S4N": 240, "forward_h4b_native": 5, "forward_h4pb_native": 240}
E = lambda x: html.escape(str(x), quote=False)


# ------------------------------------------------------------------------------------------------ time helpers
def ist_of_server(ts) -> pd.Timestamp:
    return server_to_utc(pd.DatetimeIndex([pd.Timestamp(ts)]))[0].tz_convert(IST)


def fmt(ts, f="%d %b %H:%M") -> str:
    return pd.Timestamp(ts).strftime(f)


def next_close_ist(now_utc: datetime, minutes: int) -> pd.Timestamp:
    """IST time of the next bar close of a timeframe whose bars open on multiples of `minutes` of the server day."""
    now_srv = utc_to_server(pd.DatetimeIndex([pd.Timestamp(now_utc).tz_convert("UTC")]))[0].tz_localize(None) if pd.Timestamp(now_utc).tzinfo else pd.Timestamp(now_utc)
    day = now_srv.normalize()
    k = int((now_srv - day) / pd.Timedelta(minutes=minutes)) + 1
    return ist_of_server(day + pd.Timedelta(minutes=minutes * k))


def ago(now_utc: datetime, ts_ist: pd.Timestamp) -> str:
    m = int((pd.Timestamp(now_utc).tz_convert(IST) - ts_ist).total_seconds() // 60)
    return f"{m} min ago" if m < 120 else (f"{m // 60} h ago" if m < 2880 else f"{m // 1440} days ago")


# ------------------------------------------------------------------------------------------------ data
def _load(tf: str) -> pd.DataFrame:
    return atomic.read_parquet(ROOT / "data" / "gold" / f"{tf}.parquet").reset_index(drop=True)


def _ema(x: pd.Series, n: int) -> pd.Series:
    return x.ewm(span=n, adjust=False).mean()


def _atr(d: pd.DataFrame, n: int = 14) -> pd.Series:
    pc = d["close"].shift(1)
    tr = pd.concat([d["high"] - d["low"], (d["high"] - pc).abs(), (d["low"] - pc).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False).mean()


@dataclass
class Market:
    d1: pd.DataFrame
    h1: pd.DataFrame
    h4: pd.DataFrame
    m15: pd.DataFrame
    m5: pd.DataFrame | None
    price: float
    d1_dir: int          # +1 / -1 / 0 : EMA50 vs EMA200 and close vs EMA200
    h1_dir: int          # close vs EMA200 (H1)
    h4_dir: int          # EMA20 vs EMA50 and close vs EMA50 (H4)


def load_market(m5: pd.DataFrame | None = None) -> Market:
    d1, h1, h4, m15 = _load("D1"), _load("H1"), _load("H4"), _load("M15")
    d1["ema50"], d1["ema200"] = _ema(d1.close, 50), _ema(d1.close, 200)
    h1["ema200"] = _ema(h1.close, 200)
    h4["ema20"], h4["ema50"], h4["atr"] = _ema(h4.close, 20), _ema(h4.close, 50), _atr(h4)
    a, b, c = d1.iloc[-1], h1.iloc[-1], h4.iloc[-1]
    d1_dir = 1 if (a.ema50 > a.ema200 and a.close > a.ema200) else (-1 if (a.ema50 < a.ema200 and a.close < a.ema200) else 0)
    h1_dir = 1 if b.close > b.ema200 else -1
    h4_dir = 1 if (c.ema20 > c.ema50 and c.close > c.ema50) else (-1 if (c.ema20 < c.ema50 and c.close < c.ema50) else 0)
    return Market(d1, h1, h4, m15, m5, float(m15.close.iloc[-1]), d1_dir, h1_dir, h4_dir)


ARROW = {1: "▲", -1: "▼", 0: "◆"}
SIDE = {1: "BUY", -1: "SELL"}


# ------------------------------------------------------------------------------------------------ per-strategy diagnostics ("why not")
def s4_levels(m: Market, n: int = 80) -> dict:
    h = m.h4
    hh = float(h.high.iloc[-n:].max()) if len(h) >= n else float("nan")      # the last N closed bars: what the NEXT bar's close must beat
    ll = float(h.low.iloc[-n:].min())
    ema50 = _ema(h.close, 50)
    slope = float(ema50.iloc[-1] - ema50.iloc[-7])
    return dict(hh=hh, ll=ll, slope=slope, close=float(h.close.iloc[-1]), atr=float(h.atr.iloc[-1]))


def forming_h4(m: Market) -> dict | None:
    """The H4 bar that is still open, built from the M15 candles since its open (server time)."""
    t = pd.Timestamp(m.m15.time.iloc[-1]).floor("4h")
    x = m.m15[m.m15.time >= t]
    if x.empty or t <= pd.Timestamp(m.h4.time.iloc[-1]):
        return None
    return dict(time=t, open=float(x.open.iloc[0]), high=float(x.high.max()), low=float(x.low.min()), close=float(x.close.iloc[-1]))


def h4pb_armed(m: Market) -> bool:
    side = m.d1_dir
    f, h = forming_h4(m), m.h4.iloc[-1]
    if not side or m.h4_dir != side or f is None:
        return False
    touched = (f["high"] >= h.ema20) if side < 0 else (f["low"] <= h.ema20)
    prev_ok = (h.close < h.ema20) if side < 0 else (h.close > h.ema20)
    return bool(touched and prev_ok)


def h4b_state(m: Market, now_utc: datetime, fired: set[str]) -> dict:
    """Phase of the London / New York session breakout (UTC rules of the frozen strategy)."""
    now = pd.Timestamp(now_utc).tz_convert("UTC")
    mins = now.hour * 60 + now.minute
    sessions = {"London": (7 * 60, 8 * 60), "New York": (13 * 60 + 30, 14 * 60 + 30)}
    out = dict(phase="closed", detail="", next_utc=None)
    nxt = []
    for name, (a, b) in sessions.items():
        if a <= mins < b:
            out.update(phase="range", detail=f"{name} range is forming (07:00-08:00 UTC)" if name == "London" else f"{name} range is forming (13:30-14:30 UTC)", session=name)
            return out
        if b <= mins < b + 180:
            out.update(phase="window", session=name, a=a, b=b)
            return out
        start = a if mins < a else a + 1440
        nxt.append((start - mins, name, a))
    d, name, a = min(nxt)
    out.update(phase="closed", session=name, next_utc=(now + pd.Timedelta(minutes=d)).floor("min"))
    return out


# ------------------------------------------------------------------------------------------------ ledgers
def _rows(path: Path, sql: str, args=()):
    c = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=30)
    try:
        c.row_factory = sqlite3.Row
        return [dict(r) for r in c.execute(sql, args).fetchall()]
    finally:
        c.close()


def last_signal(strategy: str) -> dict | None:
    r = _rows(ROOT / "data" / "ledger.db", "SELECT signal_id, bar_time, direction, entry, stop, status, signal_class, payload, created_utc FROM signals WHERE strategy=? AND status!='removed_module_b' ORDER BY bar_time DESC, created_utc DESC LIMIT 1", (strategy,))
    return r[0] if r else None


def readable_reason(r: str) -> str:
    """Re-words a demo gate message for people; anything unknown is shown unchanged."""
    m = re.match(r"signal is fresh: ([\d.]+) min old, limit (\d+) min", r)
    return f"signal exceeded the {m.group(2)}-minute freshness limit ({float(m.group(1)):.0f} min old when checked)" if m else r


def demo_info(signal_id: str, led: Path | None = None) -> dict:
    """What the DEMO account did with a signal: kind is open | closed | skipped | none. The ledger writes statuses in capitals (OPEN / CLOSED); both spellings are accepted."""
    led = led or ROOT / "data" / "demo_ledger.db"
    try:
        d = _rows(led, "SELECT decision, reasons FROM decisions WHERE signal_id=? ORDER BY id DESC LIMIT 1", (signal_id,))
        t = _rows(led, "SELECT status, open_price, sl_current, tp_current, net_pnl, exit_reason FROM trades WHERE signal_id=? LIMIT 1", (signal_id,))
    except Exception:
        return dict(kind="none", text="n/a (demo ledger unreadable)")
    if t:
        x = t[0]
        num = lambda v, f: f.format(v) if v is not None else "n/a"
        if str(x["status"]).upper() == "OPEN":
            return dict(kind="open", text=f"order OPEN | entry {num(x['open_price'], '{:.0f}')} | SL {num(x['sl_current'], '{:.0f}')}" + (f" | TP {x['tp_current']:.0f}" if x["tp_current"] else ""))
        if str(x["status"]).upper() == "CLOSED":
            return dict(kind="closed", text=f"order CLOSED ({x['exit_reason'] or 'n/a'}) | {num(x['net_pnl'], '{:+.2f}')} USD")
        return dict(kind="none", text=f"order {x['status']}")
    if d and str(d[0]["decision"]).upper() != "ACCEPT":
        why = json.loads(d[0]["reasons"] or "[]")
        return dict(kind="skipped", text="skipped - " + (readable_reason(why[0]) if why else str(d[0]["decision"])))
    if d:
        return dict(kind="none", text="accepted by demo, order not found yet")
    return dict(kind="none", text="no demo record")


def explain_signal(strategy: str, row: dict) -> str:
    try:
        p = json.loads(row.get("payload") or "{}")
    except Exception:
        p = {}
    if strategy in ("P6", "P9b"):
        s = p.get("sig", {})
        return f"{s.get('mode', 'setup')} on {s.get('tf', 'M15')} at level {s.get('level', '?')}"
    if strategy in ("S4", "S4N"):
        s = p.get("sig", {})
        return str(s.get("setup") or "H4 close beyond the 80-bar range")
    raw = p.get("raw", {})
    if strategy == "forward_h4b_native":
        return f"{raw.get('session', '')} range {raw.get('range_low', '?')}-{raw.get('range_high', '?')} broken on volume"
    return "H4 pullback to the EMA20 inside the trend"


def demo_summary() -> dict:
    led = ROOT / "data" / "demo_ledger.db"
    eq = _rows(led, "SELECT ts_utc, balance, equity, open_positions FROM equity_snapshots ORDER BY id DESC LIMIT 1")
    op = _rows(led, "SELECT strategy, direction, open_price, sl_current, tp_current FROM trades WHERE UPPER(status)='OPEN'")
    return dict(eq=eq[0] if eq else None, open=op)


def health_summary() -> str:
    f = ROOT / "reports" / "status" / "health_latest.json"
    try:
        cs = json.loads(f.read_text(encoding="utf-8"))
        bad = [c["name"] for c in cs if c["status"] != "OK"]
        return f"{len(cs) - len(bad)}/{len(cs)} checks OK" + (f" (not OK: {', '.join(bad)[:80]})" if bad else "")
    except Exception:
        return "health unknown"


def last_scan_ist(step: str) -> tuple[pd.Timestamp | None, str]:
    r = _rows(ROOT / "data" / "ledger.db", "SELECT ts_utc, message FROM run_events WHERE step=? AND level='OK' ORDER BY id DESC LIMIT 1", (step,))
    if not r:
        return None, ""
    return pd.Timestamp(r[0]["ts_utc"]).tz_convert(IST), r[0]["message"]


# ------------------------------------------------------------------------------------------------ text: collect (reads ledgers and candles) -> snapshot dict -> render (pure, tested)
FRESH_MIN = 180       # a signal counts as fresh for 3 hours (deliberately not tied to the 12-hour digest interval)
RECENT_H = 24         # skipped / blocked / closed signals stay on the board for 24 hours
STATUS_ICON = {"SIGNAL": "🟢", "ARMED": "🟡", "WAITING": "⚪", "BLOCKED": "🟠", "SKIPPED": "🔴", "OPEN": "🔵", "CLOSED": "✅"}
STATUS_RANK = ["SIGNAL", "OPEN", "SKIPPED", "BLOCKED", "ARMED", "CLOSED", "WAITING"]
LIMIT = 3900          # Telegram allows 4096 characters per message; split at section boundaries, never drop anything


def hhmm(ts) -> str:
    return pd.Timestamp(ts).strftime("%H:%M")


def next_update_ist(now_ist: pd.Timestamp) -> str:
    """The digest runs at 00:00 and 12:00 IST."""
    nxt = now_ist.floor("h") + pd.Timedelta(hours=1)
    while nxt.hour % 12:
        nxt += pd.Timedelta(hours=1)
    return nxt.strftime("%H:%M")


def status_of(last: dict | None, demo: dict, armed: bool) -> str:
    if demo["kind"] == "open":
        return "OPEN"
    if last is not None and last["age_min"] / 60 <= RECENT_H:
        if demo["kind"] == "skipped":
            return "SKIPPED"
        if last["blocked"]:
            return "BLOCKED"
        if demo["kind"] == "closed":
            return "CLOSED"
        if last["age_min"] <= FRESH_MIN:
            return "SIGNAL"
    return "ARMED" if armed else "WAITING"


def signal_view(strategy: str, now_utc: datetime) -> tuple[dict | None, dict]:
    """(latest signal of the strategy, what the demo did with it). The time shown is the signal bar's CLOSE (when the signal exists); detection is when this system recorded it."""
    try:
        row = last_signal(strategy)
    except Exception:
        return None, dict(kind="none", text="n/a")
    if row is None:
        return None, dict(kind="none", text="")
    close_ist = ist_of_server(row["bar_time"]) + pd.Timedelta(minutes=TFMIN[strategy])
    now_ist = pd.Timestamp(now_utc).tz_convert(IST)
    cls = row.get("signal_class") or ""
    last = dict(side=int(row["direction"]), close_ist=close_ist, age_min=(now_ist - close_ist).total_seconds() / 60, entry=row.get("entry"), stop=row.get("stop"),
                detected_ist=pd.Timestamp(row["created_utc"]).tz_convert(IST) if row.get("created_utc") else None, klass=cls, portfolio=row.get("portfolio_status") or "",
                blocked=(row.get("status") == "blocked") or (row.get("portfolio_status") == "CAP_BLOCKED"), why=explain_signal(strategy, row), signal_id=row["signal_id"])
    return last, demo_info(row["signal_id"])


def collect(now_utc: datetime | None = None, m5: pd.DataFrame | None = None, m: Market | None = None) -> dict:
    """Everything the message needs, as plain values. Any optional piece that cannot be read becomes None / 'n/a' and the message still renders."""
    now_utc = now_utc or datetime.now(timezone.utc)
    m = m or load_market(m5)
    now_ist = pd.Timestamp(now_utc).tz_convert(IST)
    snap = dict(now_ist=now_ist, price=m.price, trend=(m.d1_dir, m.h1_dir, m.h4_dir), account_last3="n/a", equity=None, open_positions=None, health_ok=None, health_total=None,
                health_issues=[], strategies=[], next_update=next_update_ist(now_ist))
    try:
        import tomllib
        snap["account_last3"] = str(tomllib.loads((ROOT / "config" / "demo_execution.toml").read_text(encoding="utf-8"))["account"]["number"])[-3:]
    except Exception:
        pass
    try:
        dm = demo_summary()
        snap["open_positions"] = len(dm["open"])
        snap["equity"] = dm["eq"]["equity"] if dm["eq"] else None
    except Exception:
        pass
    try:
        cs = json.loads((ROOT / "reports" / "status" / "health_latest.json").read_text(encoding="utf-8"))
        snap["health_total"] = len(cs)
        snap["health_ok"] = sum(c["status"] == "OK" for c in cs)
        snap["health_issues"] = [(c["name"].removeprefix("task "), c["status"]) for c in cs if c["status"] != "OK"]
        age_h = (now_utc.timestamp() - (ROOT / "reports" / "status" / "health_latest.json").stat().st_mtime) / 3600
        snap["health_checked"] = (pd.Timestamp(now_utc).tz_convert(IST) - pd.Timedelta(hours=age_h)).strftime("%H:%M")
        if age_h > 6:                                                                  # an old health file would show problems that are long gone, or hide new ones
            snap["health_issues"].append((f"health check is {age_h:.0f} h old", "WARN"))
    except Exception:
        pass
    try:
        armed = h4pb_armed(m)
    except Exception:
        armed = False
    for s in STRATS:
        last, demo = signal_view(s, now_utc)
        try:
            lines, next_txt = detail_lines(s, m, now_utc)
        except Exception as e:
            lines, next_txt = [("Data", f"n/a ({type(e).__name__})")], "n/a"
        snap["strategies"].append(dict(key=s, label=LABEL[s], status=status_of(last, demo, armed and s == "forward_h4pb_native"), last=last, demo=demo, lines=lines, next=next_txt, demo_limit=demo_limit_min(s)))
    try:
        snap["live_trades"] = live_trades(now_utc)
    except Exception:
        snap["live_trades"] = []
    try:
        view = btc_view(now_utc)
        snap["strategies"].append(view)
        snap["btc_price"] = view.get("price")
        snap["btc_open"] = view.get("open_n", 0)
        if snap["open_positions"] is not None:
            snap["open_positions"] += snap["btc_open"]
        from btc_demo.status import tick_issue
        issue = tick_issue(now_utc)
        if issue:
            snap["health_issues"].append(issue)
    except Exception:
        pass                                                         # BTC is optional: a problem there never removes the gold report
    return snap


def live_trades(now_utc: datetime) -> list[dict]:
    """The demo trades that are open right now with their live P/L, for the 'LIVE TRADES' block. Gold demo ledger plus the separate BTC demo ledger (both read-only); prices from the dashboard's
    live.json (terminal bid/ask, refreshed every minute). A trade without a price is still listed, without P/L."""
    out = []
    try:
        prices = json.loads((ROOT / "reports" / "trade_charts" / "live.json").read_text(encoding="utf-8")).get("prices", {})
    except Exception:
        prices = {}
    sql = ("SELECT strategy, symbol, market, direction, lots, open_time, open_price, sl_initial, sl_current, tp_current, protective_tp, usd_per_price_unit FROM trades "
           "WHERE UPPER(status)='OPEN' ORDER BY open_time")
    srcs = [ROOT / "data" / "demo_ledger.db"]
    try:
        from btc_demo import LEDGER as BTC_LEDGER
        srcs.append(BTC_LEDGER)
    except Exception:
        pass
    for db in srcs:
        try:
            rows = _rows(db, sql) if db.exists() else []
        except Exception:
            rows = []
        for r in rows:
            d = int(r["direction"])
            p = prices.get(r["market"])
            px = (p["bid"] if d > 0 else p["ask"]) if p else None
            risk = abs(r["open_price"] - r["sl_initial"]) or None
            usd = (px - r["open_price"]) * d * r["usd_per_price_unit"] * r["lots"] if (px is not None and r["usd_per_price_unit"]) else None
            out.append(dict(label=LABEL.get(r["strategy"], {"S4_BTC": "S4BTC", "H4B_BTC": "h4bBTC"}.get(r["strategy"], r["strategy"])), side=SIDE[d], market=r["market"], entry=r["open_price"], now=px,
                            usd=usd, r=((px - r["open_price"]) * d / risk) if (px is not None and risk) else None, sl=r["sl_current"] or r["sl_initial"], tp=None if r["protective_tp"] else r["tp_current"],
                            age_min=(pd.Timestamp(now_utc) - pd.Timestamp(r["open_time"])).total_seconds() / 60, price_age_min=(pd.Timestamp(now_utc) - pd.Timestamp(p["time"])).total_seconds() / 60 if p else None))
    return out


def btc_view(now_utc: datetime) -> dict:
    """The BTCUSD demo of S4 as one strategy entry of the snapshot. All BTC data comes from the btc_demo package (its own ledger and store); nothing of it is mixed into the gold ledgers."""
    from btc_demo import LEDGER as BTC_LEDGER
    from btc_demo import status as bs
    lv, row, hb = bs.store_levels(), bs.last_signal(), bs.heartbeat(now_utc)
    now_ist = pd.Timestamp(now_utc).tz_convert(IST)
    last, demo = None, dict(kind="none", text="")
    if row:
        close_ist = ist_of_server(row["bar_time"]) + pd.Timedelta(minutes=240)
        last = dict(side=int(row["direction"]), close_ist=close_ist, age_min=(now_ist - close_ist).total_seconds() / 60, entry=row["entry_ref"], stop=row["sl"],
                    detected_ist=pd.Timestamp(row["ts_utc"]).tz_convert(IST), klass="", portfolio="", blocked=False, why="H4 close beyond the 80-bar range", signal_id=row["signal_id"])
        demo = demo_info(row["signal_id"], BTC_LEDGER)
    nxt = next_close_ist(now_utc, 240)
    lines = []
    price = None
    if lv:
        price = lv["close"]
        down = lv["slope"] <= 0
        cond = (f"SELL breakout needs an H4 close below {lv['ll']:,.0f} ({lv['ll'] - price:+,.0f})" if down else f"BUY breakout needs an H4 close above {lv['hh']:,.0f} ({lv['hh'] - price:+,.0f})")
        other = (f"BUY: above {lv['hh']:,.0f} ({lv['hh'] - price:+,.0f}), blocked by the EMA50 slope" if down else f"SELL: below {lv['ll']:,.0f} ({lv['ll'] - price:+,.0f}), blocked by the EMA50 slope")
        lines += [("Price", f"{price:,.0f} (H4 close)"), ("Condition", cond), ("Other side", other)]
    else:
        lines.append(("Data", "BTC store not available"))
    lines.append(("Tick", f"{hb['state']} ({int(hb['age_min'])} min ago)" if hb else "never ran"))
    lines.append(("Next H4 close", f"{nxt.strftime('%d %b, %H:%M')} IST"))
    return dict(key=BTC_KEY, label="S4BTC", status=status_of(last, demo, False), last=last, demo=demo, lines=lines, next=hhmm(nxt), demo_limit=20, no_shadow=True, since="26 Nov", price=price,
                open_n=bs.open_count())


def detail_lines(s: str, m: Market, now_utc: datetime) -> tuple[list[tuple[str, str]], str]:
    """The strategy-specific lines of a card (label, value) and the HH:MM of its next check."""
    A = ARROW
    if s in ("P6", "P9b"):
        scan_ist, msg = last_scan_ist("p6")
        n = msg.split(",")[1].strip().split(" ")[0] if msg.count(",") >= 2 else "n/a"
        nxt = hhmm(next_close_ist(now_utc, 15))
        agree = m.d1_dir == m.h1_dir != 0
        filt = f"{SIDE[m.d1_dir]} only (D1 {A[m.d1_dir]}, H1 {A[m.h1_dir]})" if agree else f"D1 {A[m.d1_dir]} and H1 {A[m.h1_dir]} disagree"
        req = "SL ≥ 1.5 ATR | RR ≥ 1.5" if s == "P6" else "SL ≥ 2.5 ATR | favourable candle close"
        return [("Trend filter", filt), ("Requirements", req), ("Last scan", f"{hhmm(scan_ist) if scan_ist is not None else 'n/a'} | Candidates: {n}"), ("Next scan", f"{nxt} IST")], nxt
    if s in ("S4", "S4N"):
        lv = s4_levels(m)
        nxt_ts = next_close_ist(now_utc, 240)
        down = lv["slope"] <= 0
        cond = f"SELL breakout needs an H4 close below {lv['ll']:.0f} ({lv['ll'] - m.price:+.0f})" if down else f"BUY breakout needs an H4 close above {lv['hh']:.0f} ({lv['hh'] - m.price:+.0f})"
        other = (f"BUY: above {lv['hh']:.0f} ({lv['hh'] - m.price:+.0f}), blocked by the EMA50 slope" if down else f"SELL: below {lv['ll']:.0f} ({lv['ll'] - m.price:+.0f}), blocked by the EMA50 slope")
        out = [("Condition", cond), ("Other side", other), ("Next H4 close", f"{nxt_ts.strftime('%d %b, %H:%M')} IST")]
        if s == "S4N":
            try:
                a = NewsCalendar(ROOT / "data" / "calendar").assess(pd.Timestamp(now_utc).tz_convert("UTC").tz_localize(None))
                out.insert(2, ("News now", ("BLACKOUT - " + "; ".join(a.reasons)) if a.status == "BLACKOUT" else f"no blackout ({a.status.lower()})"))
            except Exception:
                out.insert(2, ("News now", "n/a"))
        return out, hhmm(nxt_ts)
    if s == "forward_h4pb_native":
        nxt_ts = next_close_ist(now_utc, 240)
        side = m.d1_dir
        h, f = m.h4.iloc[-1], forming_h4(m)
        if not side or m.h4_dir != side:
            setup, cond = "no pullback setup (trends do not agree)", "needs D1 and H4 trends in the same direction"
        elif h4pb_armed(m):
            setup = f"open H4 candle touched EMA20 ({h.ema20:.0f}), extreme {f['high'] if side < 0 else f['low']:.0f}"
            cond = f"{SIDE[side]} triggers only if this H4 candle closes {'below' if side < 0 else 'above'} EMA20"
        else:
            setup = f"waiting for price to {'rally to' if side < 0 else 'drop to'} EMA20 ({h.ema20:.0f})"
            cond = f"then an H4 close back {'below' if side < 0 else 'above'} it"
        return [("Trend", f"D1 {A[m.d1_dir]} | H4 {A[m.h4_dir]}"), ("Setup", setup), ("Price", f"{m.price:.0f}"), ("Condition", cond), ("Next H4 close", f"{nxt_ts.strftime('%d %b, %H:%M')} IST")], hhmm(nxt_ts)
    st = h4b_state(m, now_utc, set())
    if st["phase"] == "closed":
        nx = st["next_utc"].tz_convert(IST)
        return [("Reason", "outside session window"), ("London range", "07:00-08:00 UTC"), ("New York range", "13:30-14:30 UTC"), ("Next range", f"{nx.strftime('%d %b, %H:%M')} IST ({st['session']})")], hhmm(nx)
    nxt = hhmm(next_close_ist(now_utc, 5))
    if st["phase"] == "range":
        return [("Reason", st["detail"]), ("Breakouts", "allowed only after the range ends"), ("Next M5 close", f"{nxt} IST")], nxt
    return [("Window", f"{st['session']} breakout window open"), ("Check", h4b_window_text(m, st)), ("Next M5 close", f"{nxt} IST")], nxt


def h4b_window_text(m: Market, st: dict) -> str:
    if m.m5 is None or len(m.m5) < 60:
        return "M5 candles unavailable just now"
    d = m.m5.copy()
    utc = server_to_utc(pd.DatetimeIndex(d["time"]))
    d["utc"] = utc.tz_localize(None) if utc.tz is not None else utc
    day = d["utc"].iloc[-1].normalize()
    a, b = day + pd.Timedelta(minutes=st["a"]), day + pd.Timedelta(minutes=st["b"])
    rng = d[(d.utc >= a) & (d.utc < b)]
    if rng.empty:
        return "today's range candles are missing"
    hi, lo = float(rng.high.max()), float(rng.low.min())
    last = d.iloc[-1]
    vma = float(d.tick_volume.iloc[-20:].mean())
    ratio = float(last.tick_volume) / vma if vma else 0.0
    pos = "above" if last.close > hi else ("below" if last.close < lo else "inside")
    return f"range {lo:.0f}-{hi:.0f}; M5 close {last.close:.0f} is {pos} it; volume {ratio:.1f}x (needs >1.5x)"


# ------------------------------------------------------------------------------------------------ text: pure rendering (tested with synthetic snapshots)
def fmt_age(minutes: float) -> str:
    m = int(minutes)
    return f"{m} min ago" if m < 120 else (f"{m // 60} h ago" if m < 2880 else f"{m // 1440} days ago")


def demo_limit_min(key: str) -> int | None:
    """The demo engine's own freshness limit for the strategy (read from the approved configuration; never changed here)."""
    try:
        import tomllib
        return int(tomllib.loads((ROOT / "config" / "demo_execution.toml").read_text(encoding="utf-8"))["strategies"][key]["max_signal_age_min"])
    except Exception:
        return None


def _n(v, f: str = ".0f") -> str:
    """A price for the message; a missing value is 'n/a', never an exception (a crash here would suppress the whole digest)."""
    try:
        return format(float(v), f)
    except (TypeError, ValueError):
        return "n/a"


def signal_lines(sv: dict) -> list[tuple[str, str]]:
    """The four facts about a signal, kept apart: detected, valid in Shadow, accepted or skipped by Demo, and its freshness / expiry."""
    last, demo = sv["last"], sv["demo"]
    if last is None:
        return [("Signal", f"none since {sv.get('since', '23 Nov')}")]
    when = f"{last['close_ist'].strftime('%d %b, %H:%M')} IST ({fmt_age(last['age_min'])})"
    if sv["status"] in ("WAITING", "ARMED"):
        return [("Last signal", f"{SIDE[last['side']]} | {when}")]
    out = [("Signal" if sv["status"] == "SIGNAL" else "Last signal", f"{SIDE[last['side']]} | {when}")]
    if last["detected_ist"] is not None:
        out.append(("Detected", f"{last['detected_ist'].strftime('%d %b, %H:%M')} IST"))
    if last["stop"] or last["entry"]:
        out.append(("Entry", f"{_n(last['entry'])} | SL: {_n(last['stop'])}"))
    shadow = "valid, recorded" if last["klass"] == "VALID" else (f"recorded ({last['klass']})" if last["klass"] else "recorded")
    if not sv.get("no_shadow"):
        out.append(("Shadow", shadow + (f", {last['portfolio']}" if last["portfolio"] not in ("", "ACCEPTED") else "")))
    if demo["kind"] != "none" or demo["text"]:
        out.append(("Demo", demo["text"] or "n/a"))
    lim = sv.get("demo_limit")
    if demo["kind"] in ("open", "closed"):
        pass                                                   # the demo accepted it in time; its age now says nothing about freshness
    elif lim and last["age_min"] > lim:
        out.append(("Freshness", f"expired - {fmt_age(last['age_min']).replace(' ago', ' old')}, demo limit {lim} min"))
    elif lim:
        out.append(("Freshness", f"{fmt_age(last['age_min']).replace(' ago', ' old')}, demo limit {lim} min"))
    return out


FAMILIES = [("P6", "P9b"), ("S4", "S4N"), ("forward_h4b_native",), ("forward_h4pb_native",), ("S4_BTC",)]
SHARED = {"Trend filter", "Last scan", "Next scan", "Condition", "Other side", "Next H4 close"}     # detail lines that are identical inside a family and are shown once


def family_cards(snap: dict) -> list[str]:
    """One card per family (P6+P9b, S4+S4N, h4b, h4pb). Strategies in the same state share one header and one signal block; only what differs (filter requirements, S4N's news line) is listed per strategy."""
    by_key = {sv["key"]: sv for sv in snap["strategies"]}
    cards = []
    for fam in FAMILIES:
        svs = [by_key[k] for k in fam if k in by_key]
        if not svs:
            continue
        first = svs[0]
        same = all(x["status"] == first["status"] and signal_lines(x) == signal_lines(first) for x in svs)
        names = " · ".join(x["label"] for x in svs)
        relabel = {"Setup": "Next setup", "Condition": "Next condition"} if first["status"] in ("OPEN", "CLOSED") else {}       # with a trade open, setup lines describe the NEXT trade
        shared = [(relabel.get(k, k), v) for k, v in first["lines"] if len(svs) == 1 or k in SHARED]
        own = lambda x: [kv for kv in x["lines"] if len(svs) > 1 and kv[0] not in SHARED]
        if same:
            lines = signal_lines(first) + shared
            for x in svs:
                if own(x):
                    lines += [(f"{x['label']} {k}" if len(svs) > 1 else k, v) for k, v in own(x)]
            cards.append((first["status"], [f"{STATUS_ICON[first['status']]} <b>{E(names)} — {first['status']}</b>"] + [f"{E(k)}: {E(v)}" for k, v in lines]))
        else:
            for i, x in enumerate(svs):
                lines = signal_lines(x) + (shared if i == 0 else []) + [(f"{k}", v) for k, v in own(x)]
                cards.append((x["status"], [f"{STATUS_ICON[x['status']]} <b>{E(x['label'])} — {x['status']}</b>"] + [f"{E(k)}: {E(v)}" for k, v in lines]))
    cards.sort(key=lambda c: STATUS_RANK.index(c[0]))
    return ["\n".join(c[1]) for c in cards]


def summary_table(snap: dict) -> str:
    rows = ["Name  Status  Signal       Next"]
    for sv in snap["strategies"]:
        last = sv["last"]
        if sv["status"] == "ARMED":
            sig = f"Pending {SIDE[snap['trend'][0]]}" if snap["trend"][0] else "Pending"
        elif last is None or sv["status"] == "WAITING":
            sig = "None"                                   # an old signal is not shown as the current state; its card has the history
        else:
            sig = f"{SIDE[last['side']]} {last['close_ist'].strftime('%d %b')}"
        rows.append(f"{sv['label']:<5} {sv['status']:<7} {sig:<12} {sv['next']}")
    return "<pre>" + "\n".join(E(r) for r in rows) + "</pre>"


def alerts(snap: dict) -> list[str]:
    """Prominent lines, most important first; strategies in an identical situation are merged so no alert appears twice."""
    groups: dict[tuple, list[dict]] = {}
    for sv in snap["strategies"]:
        last, st = sv["last"], sv["status"]
        if st == "OPEN" and snap.get("live_trades"):
            continue                                                  # open trades are shown once, in the LIVE TRADES block
        if st in ("SIGNAL", "OPEN"):
            key = (1, st, last["side"] if last else 0, str(last["close_ist"]) if last else "", sv["demo"]["text"])
        elif st == "SKIPPED":
            key = (2, st, last["side"], str(last["close_ist"]), sv["demo"]["text"])
        elif st == "BLOCKED":
            key = (3, st, last["side"], str(last["close_ist"]), last["portfolio"] or last["klass"])
        elif st == "ARMED":
            key = (4, st, "", "", "")
        else:
            continue
        groups.setdefault(key, []).append(sv)
    out = []
    for key in sorted(groups, key=lambda k: (k[0], k[3])):
        svs = groups[key]
        names = ", ".join(E(x["label"]) for x in svs)
        sv = svs[0]
        last = sv["last"]
        if key[0] == 1:
            what = "FRESH SIGNAL" if key[1] == "SIGNAL" else "demo order OPEN"
            out.append(f"{STATUS_ICON[key[1]]} <b>{names}</b> {SIDE[last['side']]} — {what}: {last['close_ist'].strftime('%d %b, %H:%M')} IST ({fmt_age(last['age_min'])}). Demo: {E(sv['demo']['text'] or 'no demo record')}.")
        elif key[0] == 2:
            out.append(f"{STATUS_ICON['SKIPPED']} <b>{names}</b> {SIDE[last['side']]} skipped by demo: {E(sv['demo']['text'].removeprefix('skipped - '))}. "
                       f"Signal {last['close_ist'].strftime('%d %b, %H:%M')} IST ({fmt_age(last['age_min'])}). Not actionable.")
        elif key[0] == 3:
            out.append(f"{STATUS_ICON['BLOCKED']} <b>{names}</b> {SIDE[last['side']]} blocked ({E(last['portfolio'] or last['klass'])}): signal {last['close_ist'].strftime('%d %b, %H:%M')} IST. Shadow record only.")
        else:
            out.append(f"{STATUS_ICON['ARMED']} <b>{names}</b> armed: {E(next((v for k, v in sv['lines'] if k == 'Condition'), 'one condition left'))}. This is not a signal.")
    for name, st in snap["health_issues"]:
        if st == "ERROR":
            out.append(f"❌ <b>System ERROR</b>: {E(name)}")
    return out


def footer(snap: dict) -> str:
    return f"🟣 Shadow = recorded only · 🔵 Demo = demo-account orders\nNext update: {snap['next_update']} IST"


def live_block(trades: list[dict]) -> str:
    """Two short lines per open trade: what it is, then live P/L, entry to now, stop and target."""
    lines = ["📌 <b>LIVE TRADES</b>"]
    for t in trades:
        dot = "🟢" if t["side"] == "BUY" else "🔴"
        pl = (f"{'+' if t['usd'] >= 0 else '−'}${abs(t['usd']):,.2f}" if t["usd"] is not None else "P/L n/a") + (f" ({t['r']:+.2f}R)" if t["r"] is not None else "")
        stale = f" · price {int(t['price_age_min'])} min old" if t["price_age_min"] is not None and t["price_age_min"] > 10 else ""
        lines.append(f"{dot} <b>{E(t['label'])}</b> {t['side']} {E(t['market'])} · open {fmt_age(t['age_min']).replace(' ago', '')}")
        lines.append(f"   <b>{E(pl)}</b> · {t['entry']:,.0f} → {('%s' % format(t['now'], ',.0f')) if t['now'] is not None else 'n/a'} · SL {t['sl']:,.0f} · " + (f"TP {t['tp']:,.0f}" if t["tp"] else "TP trailing") + stale)
    return "\n".join(lines)


def render(snap: dict) -> list[str]:
    """The text of the Telegram alert in the order header, important alerts, six-strategy overview, details. The footer goes under the charts (see chart_caption).
    Returns one or more HTML strings, each below the Telegram limit; nothing is dropped when it has to be split."""
    d1, h1, h4 = snap["trend"]
    eq = f"${snap['equity']:,.0f}" if snap["equity"] is not None else "n/a"
    op = snap["open_positions"] if snap["open_positions"] is not None else "n/a"
    health = (f"{snap['health_ok']}/{snap['health_total']} checks OK" + (f" (checked {snap['health_checked']})" if snap.get("health_checked") else "")) if snap["health_total"] else "n/a"
    head = ["📊 <b>GOLD LIQUIDITY ALERTS</b>", f"{snap['now_ist'].strftime('%d %b %Y')} | {snap['now_ist'].strftime('%H:%M')} IST", "",
            f"Gold: <b>{snap['price']:,.1f}</b>", f"Trend: D1 {ARROW[d1]} | H1 {ARROW[h1]} | H4 {ARROW[h4]}"] + ([f"BTC: {snap['btc_price']:,.0f} (H4 close, demo S4 only)"] if snap.get("btc_price") else []) + [""] + [
            f"Demo: Account …{E(snap['account_last3'])} | 0.01 lot", f"Open positions: {op}{' (BTC ' + str(snap['btc_open']) + ')' if snap.get('btc_open') else ''} | Equity: {E(eq)}", f"System health: {E(health)}"]
    head += [f"{'❌' if st == 'ERROR' else '⚠️'} Issue: {E(name)}" for name, st in snap["health_issues"]]
    try:
        al = alerts(snap)
    except Exception as e:
        al = [f"⚠️ alerts could not be built ({type(e).__name__}); see the cards below"]
    sections = ["\n".join(head)]
    sections.append(("🚨 <b>IMPORTANT</b>\n" + "\n".join(al)) if al else "✅ No new signals or alerts.")
    if snap.get("live_trades"):
        sections.append(live_block(snap["live_trades"]))
    try:
        sections.append(summary_table(snap))
    except Exception as e:
        sections.append(f"<i>overview table unavailable ({type(e).__name__})</i>")
    try:
        sections += family_cards(snap)
    except Exception as e:                                           # one bad value must not suppress the digest: fall back to one plain line per strategy
        sections += [f"{STATUS_ICON.get(sv.get('status'), '⚪')} <b>{E(sv.get('label'))} — {E(sv.get('status'))}</b>\ndetails unavailable ({type(e).__name__})" for sv in snap["strategies"]]
    return pack(sections)


def chart_caption(snap: dict) -> str:
    """Short caption under the chart image (Telegram allows 1024 characters): which panel is which, then the footer."""
    return f"📈 <b>H4</b> (top) · <b>M15</b> (bottom) · {snap['now_ist'].strftime('%H:%M')} IST\n{footer(snap)}"


def unique_images(images: list[bytes]) -> list[bytes]:
    """Never send the same image twice."""
    import hashlib
    seen, out = set(), []
    for b in images:
        h = hashlib.sha256(b).hexdigest()
        if h not in seen:
            seen.add(h)
            out.append(b)
    return out


def pack(sections: list[str], limit: int = LIMIT) -> list[str]:
    """Greedy packing of whole sections into messages of at most `limit` characters; a section that is too long on its own is split on line breaks."""
    pieces: list[str] = []
    for sec in sections:
        if len(sec) <= limit:
            pieces.append(sec)
            continue
        cur = ""
        for line in sec.split("\n"):
            if cur and len(cur) + 1 + len(line) > limit:
                pieces.append(cur)
                cur = line
            else:
                cur = f"{cur}\n{line}" if cur else line
        if cur:
            pieces.append(cur)
    msgs, cur = [], ""
    for p in pieces:
        if cur and len(cur) + 2 + len(p) > limit:
            msgs.append(cur)
            cur = p
        else:
            cur = f"{cur}\n\n{p}" if cur else p
    if cur:
        msgs.append(cur)
    return msgs

# ------------------------------------------------------------------------------------------------ chart
def render_chart(m: Market, now_utc: datetime) -> tuple[bytes, str]:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    def to_ist_series(t):
        u = server_to_utc(pd.DatetimeIndex(t))
        return u.tz_convert(IST).tz_localize(None)

    s = s4_levels(m)
    h4 = m.h4.iloc[-66:].reset_index(drop=True)
    m15 = m.m15.iloc[-192:].reset_index(drop=True)      # noqa: bar-limit (chart display window: the last 48 hours; no strategy input)
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(9, 7.4), dpi=100, gridspec_kw=dict(height_ratios=[1.15, 1]))
    try:
        def candles(ax, d, w):
            for i, r in d.iterrows():
                col = "#1a7f37" if r.close >= r.open else "#cf222e"
                ax.vlines(i, r.low, r.high, color=col, linewidth=0.8)
                ax.add_patch(plt.Rectangle((i - w / 2, min(r.open, r.close)), w, max(abs(r.close - r.open), 1e-9), color=col))

        n4 = len(h4)
        candles(a1, h4, 0.6)
        f = forming_h4(m)
        if f:                                                                           # the bar that is still open (hatched): what the next H4 close will decide
            col = "#1a7f37" if f["close"] >= f["open"] else "#cf222e"
            a1.vlines(n4, f["low"], f["high"], color=col, linewidth=0.8, alpha=0.6)
            a1.add_patch(plt.Rectangle((n4 - 0.3, min(f["open"], f["close"])), 0.6, max(abs(f["close"] - f["open"]), 1e-9), fill=False, edgecolor=col, hatch="////", linewidth=0.8))
            a1.text(n4, f["high"] + 6, "open bar", fontsize=6.5, ha="center", color="#57606a")
        xe = n4 + 1
        a1.plot(range(n4), h4.ema20, color="#0969da", linewidth=1.2, label="EMA20 (h4pb: price must pull back to it)")
        a1.plot(range(n4), h4.ema50, color="#bf8700", linewidth=1.2, label="EMA50")
        ylo = min(h4.low.min(), s["ll"]) - 25
        yhi = max(h4.high.max(), m.price) + 40
        a1.hlines(s["ll"], -1, xe, colors="#cf222e", linestyles="--", linewidth=1)
        a1.text(xe + 0.3, s["ll"], f"S4/S4N SELL:\nH4 close below {s['ll']:.0f}", color="#cf222e", fontsize=7.5, va="center", clip_on=False)
        if s["hh"] <= yhi:
            a1.hlines(s["hh"], -1, xe, colors="#1a7f37", linestyles="--", linewidth=1)
            a1.text(xe + 0.3, s["hh"], f"S4/S4N BUY:\nH4 close above {s['hh']:.0f}", color="#1a7f37", fontsize=7.5, va="center", clip_on=False)
        else:
            a1.annotate(f"S4/S4N BUY needs an H4 close above {s['hh']:.0f} (off the chart, +{s['hh'] - m.price:.0f})", xy=(n4 / 2, yhi - 8), fontsize=7.5, color="#1a7f37", ha="center", va="top")
        a1.axhline(m.price, color="#57606a", linestyle=":", linewidth=0.9)
        a1.text(-0.8, m.price, f"now {m.price:.0f}", fontsize=7, color="#57606a", va="bottom")
        for strat, mk, col in (("S4", "v", "#8250df"), ("forward_h4pb_native", "x", "#0969da")):
            for r in _rows(ROOT / "data" / "ledger.db", "SELECT bar_time, direction, entry FROM signals WHERE strategy=? AND status!='blocked' ORDER BY bar_time DESC LIMIT 12", (strat,)):
                t = pd.Timestamp(r["bar_time"])
                hit = h4.index[h4.time == t]
                if len(hit):
                    a1.scatter(hit[0], r["entry"], marker=mk, s=45, color=col, zorder=5)
        step = max(1, n4 // 8)
        a1.set_xticks(range(0, n4, step))
        a1.set_xticklabels([fmt(x, "%d %b %H:%M") for x in to_ist_series(h4.time)[::step]], fontsize=7)
        a1.set_title("H4 chart (IST): what S4, S4N and h4pb are waiting for", fontsize=10, loc="left")
        a1.legend(fontsize=7, loc="upper right")
        a1.grid(alpha=0.2)
        a1.set_ylim(ylo, yhi)
        a1.set_xlim(-1, n4 + 14)

        n15 = len(m15)
        candles(a2, m15, 0.6)
        h1e = m.h1[["time", "ema200"]].copy()
        e = pd.merge_asof(m15[["time"]], h1e, on="time", direction="backward")
        a2.plot(e.ema200, color="#8250df", linewidth=1.1, label="H1 EMA200 (P6/P9b trend filter)")
        ist15 = to_ist_series(m15.time)
        u15 = server_to_utc(pd.DatetimeIndex(m15.time)).tz_localize(None)
        for day in sorted(set(u15.normalize())):
            for name, (aa, bb), col in (("London", (7 * 60, 8 * 60), "#0969da"), ("New York", (13 * 60 + 30, 14 * 60 + 30), "#bf8700")):
                msk = (u15 >= day + pd.Timedelta(minutes=aa)) & (u15 < day + pd.Timedelta(minutes=bb))
                if msk.sum() >= 3:
                    ix = np.flatnonzero(msk)
                    top, bot = float(m15.high[msk].max()), float(m15.low[msk].min())
                    a2.add_patch(plt.Rectangle((ix[0] - 0.5, bot), ix[-1] - ix[0] + 1, top - bot, color=col, alpha=0.22, linewidth=0))
                    a2.text(ix[0], top + 1, f"{name} range", fontsize=6.5, color=col, va="bottom")
        for r in _rows(ROOT / "data" / "ledger.db", "SELECT strategy, bar_time, direction, entry FROM signals WHERE strategy IN ('P6','P9b','forward_h4b_native') AND status!='blocked' ORDER BY bar_time DESC LIMIT 20"):
            t = pd.Timestamp(r["bar_time"]).floor("15min")
            hit = m15.index[m15.time == t]
            if len(hit):
                a2.scatter(hit[0], r["entry"], marker="^" if r["direction"] > 0 else "v", s=45, color="#8250df", zorder=5)
        step = max(1, n15 // 8)
        a2.set_xticks(range(0, n15, step))
        a2.set_xticklabels([fmt(x, "%d %b %H:%M") for x in ist15[::step]], fontsize=7)
        a2.set_title("M15 chart (IST): P6/P9b trend line and the h4b session ranges (shaded boxes)", fontsize=10, loc="left")
        a2.legend(fontsize=7, loc="upper right")
        a2.grid(alpha=0.2)
        a2.set_xlim(-1, n15 + 2)
        fig.tight_layout()
        buf = io.BytesIO()
        fig.savefig(buf, format="png")
        png = buf.getvalue()
    finally:
        plt.close(fig)
    cap = ""                                                                                    # the caption is built from the snapshot (chart_caption): short, with the footer
    return png, cap


def build(now_utc: datetime | None = None, m5: pd.DataFrame | None = None) -> tuple[list[str], bytes, str]:
    """-> (message parts, chart PNG, chart caption with the footer). Read-only."""
    now = now_utc or datetime.now(timezone.utc)
    m = load_market(m5)
    snap = collect(now, m5, m)
    png, _ = render_chart(m, now)
    return render(snap), png, chart_caption(snap)
