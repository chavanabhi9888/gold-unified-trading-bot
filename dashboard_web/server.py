"""READ-ONLY web dashboard for the GOLD_UNIFIED bots. Standard library only.

It only READS the ledgers (opened with SQLite mode=ro) and chart PNG files. It never places, closes or modifies a trade, never writes to the bots' files, never reads .env and never talks to MetaTrader.
  python server.py            start the server (port 8050)
  python server.py --test     print how many trades and chart images each bot has (checks that the data loads), then exit
Access: answers only this PC (127.0.0.0/8, ::1) and, when REMOTE_TAILSCALE is True, Tailscale addresses (100.64.0.0/10). Every other address gets 403.
To add a bot: add one line to BOTS.
"""
from __future__ import annotations

import csv
import ipaddress
import json
import re
import sqlite3
import sys
import tomllib
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse
from zoneinfo import ZoneInfo

sys.path.append(str(Path(__file__).resolve().parent))      # also when loaded from another folder (tests, -I)
import performance  # noqa: E402

# ------------------------------------------------------------------------------------------------ settings
REMOTE_TAILSCALE = True          # True: listen on 0.0.0.0 and answer 127.0.0.0/8 + Tailscale 100.64.0.0/10. False: listen on 127.0.0.1 only (this PC).
PORT = 8050
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent                                   # C:\GOLD_UNIFIED
DEMO_DB = ROOT / "data" / "demo_ledger.db"           # real orders on the demo account (module "Demo", gold)
BTC_DEMO_DB = ROOT / "data" / "btc_demo_ledger.db"   # real orders of the separate BTCUSD demo (S4 only)
GB4_DEMO_DB = ROOT / "data" / "gb4_demo_ledger.db"   # real orders of the separate GB4 rule C demo (gold H1, BUY)
MA_DEMO_DB = ROOT / "data" / "ma_demo_ledger.db"     # real orders of the separate moving-average demo (MA 1m, MA 5m; gold)
CARRY_DB = ROOT / "data" / "m15_carry.db"             # MA 15m carry, recorded only (dashboard_web/m15_carry.py)
ONCE_DBS = {"MA15_ONCE": ("M15ONCE", ROOT / "data" / "m15_once.db", "P15", 15),   # protect-once patterns, recorded only (dashboard_web/once_shadow.py)
            "MA30_ONCE": ("M30ONCE", ROOT / "data" / "m30_once.db", "P30", 30)}
MISSED_DB = ROOT / "data" / "missed_signals.db"       # signals missed while offline (dashboard_web/missed.py); never trades
SHADOW_DB = ROOT / "data" / "ledger.db"              # recorded-only signals and their replayed results (module "Shadow")
IMAGE_ROOT = ROOT / "reports" / "trade_charts"       # <IMAGE_ROOT>/<bot id>/*.png  (entry / exit chart images, if a bot saves any)
IST = ZoneInfo("Asia/Kolkata")                       # the time zone shown
SERVER_TZ = ZoneInfo("Europe/Athens")                # MT5 server time of the broker (UTC+2 winter, UTC+3 summer)

# One line per bot. strategies = the strategy names used in the ledgers (None = all of them). tf = signal timeframe in minutes (used to date shadow signals by the close of their bar).
BOTS = [
    dict(id="ALL", name="All bots", strategies=None),
    dict(id="P6", name="P6", strategies=["P6"], tf=15, magic=27110102),
    dict(id="P9b", name="P9b", strategies=["P9b"], tf=15, magic=27110103),
    dict(id="S4", name="S4", strategies=["S4"], tf=240, magic=27110104),
    dict(id="H4B", name="h4b", strategies=["forward_h4b_native", "forward_h4b"], tf=5, magic=27110108),
    dict(id="H4PB", name="h4pb", strategies=["forward_h4pb_native", "forward_h4pb"], tf=240, magic=27110109),
    dict(id="GB4", name="GB4-C", strategies=["GB4_C"], tf=60, magic=27110301),            # GB4 rule C demo: its own ledger; gold, so also in "All bots"
    dict(id="MA1", name="MA 1m", strategies=["MA_M1"], tf=1, magic=27110401),              # moving-average demo: its own ledger; gold, so also in "All bots"
    dict(id="MAS1", name="MA 1m scalp", strategies=["MA_S1"], tf=1, magic=27110403),         # scalp copy of MA 1m (stop 2, target 4, trail): same ledger
    dict(id="MA5", name="MA 5m", strategies=["MA_M5"], tf=5, magic=27110402),
    dict(id="LB15", name="Level bounce 15m", strategies=["SR_M15"], tf=15, magic=27110404),  # owner's typed levels (ma_demo/bounce.py): same ledger as the MA bots
    dict(id="LIQ5", name="Liquidity break 5m", strategies=["LIQ_M5"], tf=5, magic=27110405),  # owner 11 Dec 2026 (ma_demo/liquidity.py): break of yesterday's high / low; same ledger as the MA bots
    dict(id="CARRY15", name="MA 15m carry", strategies=["MA15_CARRY"], tf=15, magic=None, shadow_only=True),   # recorded only (m15_carry.py), never an order
    dict(id="M15ONCE", name="MA 15m once", strategies=["MA15_ONCE"], tf=15, magic=None, shadow_only=True),     # recorded only (once_shadow.py)
    dict(id="M30ONCE", name="MA 30m once", strategies=["MA30_ONCE"], tf=30, magic=None, shadow_only=True),
    dict(id="BTC", name="S4 BTC", strategies=["S4_BTC"], tf=240, magic=27110201),          # BTCUSD demo: its own ledger and tab; never summed into the gold "All" tab
    dict(id="BTCH4B", name="h4b BTC", strategies=["H4B_BTC"], tf=5, magic=27110202),       # h4b on BTCUSD (same BTC demo ledger and approval)
]
TF_BY_STRATEGY = {"SR_M15": 15, "LIQ_M5": 5, "MA_M1": 1, "MA_S1": 1, "MA_M5": 5, "GB4_C": 60, "S4_BTC": 240, "H4B_BTC": 5, "P6": 15, "P9b": 15, "S4": 240, "S4N": 240, "forward_h4b_native": 5, "forward_h4b": 5, "forward_h4pb_native": 240, "forward_h4pb": 240}
LABEL = {"SR_M15": "Level bounce 15m", "LIQ_M5": "Liquidity break 5m", "MA15_ONCE": "MA 15m once", "MA30_ONCE": "MA 30m once", "MA15_CARRY": "MA 15m carry", "MA_M1": "MA 1m", "MA_S1": "MA 1m scalp", "MA_M5": "MA 5m", "GB4_C": "GB4-C", "S4_BTC": "S4 BTC", "H4B_BTC": "h4b BTC", "forward_h4b_native": "h4b", "forward_h4pb_native": "h4pb", "forward_h4b": "h4b (old bot)", "forward_h4pb": "h4pb (old bot)"}
HIDDEN_STRATEGIES = {"module_b", "S4N"}              # removed from the dashboard (S4N: owner, 4 Dec 2026; it is switched off in the demo)
NOT_IN_ALL = {"S4_BTC", "H4B_BTC"}                              # the gold "All bots" tab never includes BTC (a different instrument)


# ------------------------------------------------------------------------------------------------ access control
def allowed(ip: str, remote: bool = REMOTE_TAILSCALE) -> bool:
    """True for this PC and, when `remote`, for Tailscale addresses only."""
    try:
        a = ipaddress.ip_address(ip.split("%")[0])
    except ValueError:
        return False
    if isinstance(a, ipaddress.IPv6Address) and a.ipv4_mapped:
        a = a.ipv4_mapped
    if a.is_loopback:
        return True
    return bool(remote and isinstance(a, ipaddress.IPv4Address) and a in ipaddress.ip_network("100.64.0.0/10"))


def safe_png(bot_id: str, name: str) -> Path | None:
    """A .png file inside IMAGE_ROOT/<bot id>/, nothing else (no path separators, no traversal)."""
    if not re.fullmatch(r"[A-Za-z0-9_-]+", bot_id) or not re.fullmatch(r"[A-Za-z0-9_.-]+\.png", name) or ".." in name:
        return None
    base = (IMAGE_ROOT / bot_id).resolve()
    p = (base / name).resolve()
    return p if p.is_file() and base in p.parents else None


# ------------------------------------------------------------------------------------------------ data (read-only)
def _ro(path: Path) -> sqlite3.Connection:
    c = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True, timeout=20)
    c.row_factory = sqlite3.Row
    return c


def _ist(ts: str | None, server_time: bool = False) -> datetime | None:
    """Parses a ledger time (UTC ISO unless server_time) into an aware IST datetime."""
    if not ts:
        return None
    try:
        t = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except ValueError:
        return None
    if t.tzinfo is None:
        t = t.replace(tzinfo=SERVER_TZ if server_time else timezone.utc)
    return t.astimezone(IST)


def _iso(t: datetime | None) -> str | None:
    return t.isoformat(timespec="seconds") if t else None


def _bot_of(strategy: str) -> str:
    for b in BOTS:
        if b["strategies"] and strategy in b["strategies"]:
            return b["id"]
    return strategy


def _wanted(bot_id: str, strategy: str) -> bool:
    if strategy in HIDDEN_STRATEGIES:
        return False
    if bot_id == "CRYPTO":                                    # every BTC strategy together (the web page loads them in one request)
        return strategy in NOT_IN_ALL
    b = next((x for x in BOTS if x["id"] == bot_id), None)
    if b is not None and b["strategies"] is None:
        return strategy not in NOT_IN_ALL
    return b is not None and strategy in b["strategies"]


def images_for(bot_id: str, key: str) -> list[str]:
    """Chart PNGs saved for a trade: IMAGE_ROOT/<bot id>/<key>*.png (key = ticket or signal id)."""
    d, k = IMAGE_ROOT / bot_id, str(key)
    if not re.fullmatch(r"[A-Za-z0-9_-]+", bot_id) or not d.is_dir() or not re.fullmatch(r"[A-Za-z0-9_-]+", k):
        return []
    return sorted(f"/img/{bot_id}/{p.name}" for p in d.glob(f"{k}*.png") if safe_png(bot_id, p.name))


def demo_trades(bot_id: str) -> list[dict]:
    out = []
    for db in (DEMO_DB, GB4_DEMO_DB, MA_DEMO_DB, BTC_DEMO_DB):
        out += _demo_trades_from(db, bot_id)
    return sorted(out, key=lambda t: t["open"] or "")


def _demo_trades_from(db: Path, bot_id: str) -> list[dict]:
    out = []
    if not db.exists():
        return out
    c = _ro(db)
    try:
        for r in c.execute("SELECT * FROM trades ORDER BY open_time"):
            if not _wanted(bot_id, r["strategy"]):
                continue
            op, cl = _ist(r["open_time"]), _ist(r["close_time"])
            status = "open" if str(r["status"]).upper() == "OPEN" else "closed"
            g = lambda k: r[k] if k in r.keys() else None
            day = cl or op
            score = _score(c, g("signal_id")) if r["strategy"] == "MA_M1" else None
            top = _highest().get(f"D{r['ticket']}") or {}
            exit_now = exit_history = None
            trail = {}
            try:
                mods = [tuple(m) for m in c.execute("SELECT old_value, new_value, reason FROM modifications WHERE ticket=? AND ok=1 ORDER BY id", (r["ticket"],))]
                trail = performance.trail_counts(r["sl_initial"], r["tp_initial"], r["sl_current"], r["tp_current"], mods)
            except sqlite3.Error:
                pass
            if r["strategy"] == "MA_M1" and g("version") == "MA-M1-v1.4":              # which of the two MA 1m exits the trade uses
                state = lambda k: (c.execute("SELECT value FROM state WHERE key=?", (f"{k}:{r['ticket']}",)).fetchone() or [None])[0]
                exit_now = state("m1_mode") or ("starts after +$5" if state("m1_trail_bar") is None else "+$1 locked, picked at the next candle")
                exit_history = state("m1_mode_history")
            out.append(dict(highest=top.get("usd"), highest_price=top.get("price"), score=score, id=f"D{r['ticket']}", src="demo", bot=_bot_of(r["strategy"]), strategy=LABEL.get(r["strategy"], r["strategy"]), market=r["market"] or "GOLD",
                            side="BUY" if r["direction"] > 0 else "SELL", lots=r["lots"], entry=r["open_price"], sl=r["sl_initial"], tp=r["tp_initial"], sl_now=r["sl_current"], exit=r["close_price"],
                            open=_iso(op), close=_iso(cl), day=day.strftime("%Y-%m-%d") if day else None, status=status, pnl=r["net_pnl"], r=r["net_r"],
                            why_taken=r["entry_reason"], why_closed=r["exit_reason"], exit_type=r["exit_type"], news=None, extra=dict(exit_now=exit_now, exit_history=exit_history, ticket=r["ticket"], spread=r["spread_open"], slippage=r["slippage_open"], risk_usd=r["risk_usd"], protective=bool(g("protective_tp")), usd_per_unit=g("usd_per_price_unit"), tp_now=g("tp_current"), version=g("version"), hold_hours=g("hold_hours_limit"), **trail),
                            strategy_raw=r["strategy"],
                            images=images_for(_bot_of(r["strategy"]), str(r["ticket"]))))
    finally:
        c.close()
    return out


def _highest() -> dict:
    """{trade id: highest profit while open}, written by extras.py."""
    try:
        return json.loads((IMAGE_ROOT / "highest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _score(c, signal_id) -> float | None:
    """The MA 1m model score saved with the signal of a trade (None when it is not recorded)."""
    try:
        row = c.execute("SELECT payload FROM signals_seen WHERE signal_id=?", (signal_id,)).fetchone()
        value = json.loads(row["payload"] or "{}").get("score") if row else None
        return None if value is None else round(float(value), 3)
    except (sqlite3.Error, ValueError, TypeError, AttributeError):
        return None


def _explain(strategy: str, payload: str | None) -> str:
    try:
        p = json.loads(payload or "{}")
    except ValueError:
        return ""
    if strategy in ("P6", "P9b"):
        s = p.get("sig", {})
        return f"{s.get('mode', 'setup')} on {s.get('tf', 'M15')} at level {s.get('level', '?')}"
    if strategy in ("S4", "S4N"):
        return str(p.get("sig", {}).get("setup") or "H4 close beyond the 80-bar range")
    raw = p.get("raw", {})
    if strategy == "forward_h4b_native":
        return f"{raw.get('session', '')} range {raw.get('range_low', '?')}-{raw.get('range_high', '?')} broken on volume".strip()
    if strategy == "forward_h4pb_native":
        return "H4 EMA20/50 pullback with the D1 trend"
    return "mirror of the old bot's order" if p.get("mirror") else ""


def carry_trades(bot_id: str) -> list[dict]:
    """MA 15m carry: recorded by m15_carry.py from the candles, never an order. Money is for 0.01 lot with an assumed spread."""
    if not CARRY_DB.exists() or not _wanted(bot_id, "MA15_CARRY"):
        return []
    c = _ro(CARRY_DB)
    try:
        rows = c.execute("SELECT * FROM trades ORDER BY open_utc").fetchall()
    except sqlite3.OperationalError:
        return []
    finally:
        c.close()
    out = []
    for r in rows:
        op, cl, key = _ist(r["open_utc"]), _ist(r["close_utc"]), "C15" + re.sub(r"[^0-9]", "", r["bar_time"])
        out.append(dict(id=f"S{key}", src="shadow", bot="CARRY15", strategy=LABEL["MA15_CARRY"], market="GOLD", side="BUY" if r["direction"] > 0 else "SELL", lots=0.01, entry=r["entry"], sl=r["stop"], tp=None, sl_now=None,
                        exit=r["exit"], open=_iso(op), close=_iso(cl), day=op.strftime("%Y-%m-%d"), status=r["status"], pnl=r["pnl"], r=r["r"], why_taken="EMA 20/50 cross on a closed M15 candle", why_closed=r["rule"],
                        exit_type=None, news=None, extra=dict(signal_id=key, risk_usd=round(abs(r["entry"] - r["stop"]), 2), note="recorded only, 0.01 lot, spread $0.26 assumed, no slippage or overnight fee"),
                        strategy_raw="MA15_CARRY", images=images_for("CARRY15", key)))
    return out


def once_trades(bot_id: str) -> list[dict]:
    """MA 15m / 30m protect-once: recorded by once_shadow.py from the candles, never an order. Money is for 0.01 lot with an assumed spread."""
    out = []
    for strategy, (bot, path, prefix, minutes) in ONCE_DBS.items():
        if not path.exists() or not _wanted(bot_id, strategy):
            continue
        c = _ro(path)
        try:
            rows = c.execute("SELECT * FROM trades ORDER BY open_utc").fetchall()
        except sqlite3.OperationalError:
            continue
        finally:
            c.close()
        for r in rows:
            op, cl, key = _ist(r["open_utc"]), _ist(r["close_utc"]), prefix + re.sub(r"[^0-9]", "", r["bar_time"])
            out.append(dict(id=f"S{key}", src="shadow", bot=bot, strategy=LABEL[strategy], market="GOLD", side="BUY" if r["direction"] > 0 else "SELL", lots=0.01, entry=r["entry"], sl=r["stop"], tp=None,
                            sl_now=r["sl_now"] if r["status"] == "open" else None, exit=r["exit"], open=_iso(op), close=_iso(cl), day=op.strftime("%Y-%m-%d"), status=r["status"], pnl=r["pnl"], r=r["r"],
                            why_taken=f"EMA 20/50 cross on a closed M{minutes} candle", why_closed=r["rule"], exit_type=None, news=None,
                            extra=dict(signal_id=key, risk_usd=round(abs(r["entry"] - r["stop"]), 2), note="recorded only, 0.01 lot, spread $0.26 assumed, no slippage or overnight fee"),
                            strategy_raw=strategy, images=images_for(bot, key)))
    return out


def shadow_trades(bot_id: str) -> list[dict]:
    """Recorded-only signals. They are dated by the close of their signal bar (the moment the signal exists) because the ledger's exit times use mixed time zones."""
    out = carry_trades(bot_id) + once_trades(bot_id)
    if not SHADOW_DB.exists():
        return out
    c = _ro(SHADOW_DB)
    try:
        res = {r["signal_id"]: r for r in c.execute("SELECT * FROM shadow_results")}
        for s in c.execute("SELECT * FROM signals ORDER BY bar_time"):
            if not _wanted(bot_id, s["strategy"]):
                continue
            tf = TF_BY_STRATEGY.get(s["strategy"], 15)
            sig_t = _ist(s["bar_time"], server_time=True)
            sig_t = sig_t + timedelta(minutes=tf) if sig_t else None
            r = res.get(s["signal_id"])
            if s["status"] == "blocked":
                status = "blocked"
            elif r is not None:
                status = "closed"
            else:
                status = "open"
            why_closed = (s["reason"] or None) if status == "closed" else (s["block_reason"] if status == "blocked" else None)
            if status == "closed" and not why_closed:
                why_closed = "settled by the shadow engine"
            out.append(dict(id=f"S{s['signal_id'][:10]}", src="shadow", bot=_bot_of(s["strategy"]), strategy=LABEL.get(s["strategy"], s["strategy"]), market=s["market"] or "GOLD",
                            side="BUY" if s["direction"] > 0 else "SELL", lots=s["lots"], entry=(r["entry_fill"] if r and r["entry_fill"] else s["entry"]), sl=s["stop"], tp=None, sl_now=None,
                            exit=(r["exit_fill"] if r else None), open=_iso(sig_t), close=_iso(sig_t) if status == "closed" else None, day=sig_t.strftime("%Y-%m-%d") if sig_t else None,
                            status=status, pnl=(r["pnl_usd"] if r else None), r=(r["r_net"] if r else None), why_taken=_explain(s["strategy"], s["payload"]) or s["reason"], why_closed=why_closed,
                            exit_type=None, news=s["signal_class"], extra=dict(class_=s["signal_class"], portfolio=s["portfolio_status"], risk_usd=s["risk_usd"], signal_id=s["signal_id"], note="hypothetical: $10,000 at 0.5% (R is what matters)"),
                            strategy_raw=s["strategy"],
                            images=images_for(_bot_of(s["strategy"]), s["signal_id"])))
    finally:
        c.close()
    return out


def missed() -> dict:
    """Signals the demo bots did not act on while offline, late or not approved (written by missed.py). They are not trades and never count in any result."""
    out = dict(rows=[], last_run=None, last_ok=None, errors=[], tz="Asia/Kolkata")
    if not MISSED_DB.exists():
        return out
    c = _ro(MISSED_DB)
    try:
        for r in c.execute("SELECT * FROM missed ORDER BY close_utc DESC LIMIT 500"):
            exit_t = _ist(r["est_exit_utc"])
            out["rows"].append(dict(key=f"{r['strategy']}|{r['bar_time']}|{r['direction']}", bot=_bot_of(r["strategy"]), strategy=LABEL.get(r["strategy"], r["strategy"]), market="BTCUSD" if r["strategy"] in NOT_IN_ALL else "GOLD",
                                    side="BUY" if r["direction"] > 0 else "SELL", at=_iso(_ist(r["close_utc"])), found=r["found_utc"], cause=r["cause"], note=r["note"],
                                    entry=r["est_entry"] if r["est_entry"] is not None else r["entry_ref"], sl=r["sl"], tp=r["tp"], state=r["est_state"], pnl=r["est_pnl"], rule=r["est_rule"],
                                    exit=_iso(exit_t) if r["est_state"] == "closed" else None))
            key = out["rows"][-1]["key"]
            name = re.sub(r"[^A-Za-z0-9_-]", "_", key) + ".png"
            out["rows"][-1]["image"] = f"/img/MISSED/{name}" if safe_png("MISSED", name) else None
        meta = {r["key"]: r["value"] for r in c.execute("SELECT key, value FROM meta")}
    except sqlite3.Error:
        return out
    finally:
        c.close()
    out.update(last_run=meta.get("last_run"), last_ok=meta.get("last_ok"), errors=json.loads(meta.get("errors") or "[]"))
    return out


def payload(bot_id: str, src: str) -> dict:
    trades = (demo_trades if src == "demo" else shadow_trades)(bot_id)
    return dict(bot=bot_id, src=src, trades=trades, updated=datetime.now(IST).isoformat(timespec="seconds"), tz="Asia/Kolkata")


def chart_count(bot_id: str) -> int:
    d = IMAGE_ROOT / bot_id
    return len(list(d.glob("*.png"))) if d.is_dir() else 0


def self_test() -> None:
    print(f"ledgers: demo {'found' if DEMO_DB.exists() else 'MISSING'} ({DEMO_DB}), BTC demo {'found' if BTC_DEMO_DB.exists() else 'MISSING'} ({BTC_DEMO_DB}), shadow {'found' if SHADOW_DB.exists() else 'MISSING'} ({SHADOW_DB})")
    for b in BOTS:
        d, s = demo_trades(b["id"]), shadow_trades(b["id"])
        n = lambda rows, st: sum(1 for x in rows if x["status"] == st)
        print(f"{b['name']:<9} demo: {len(d)} trades ({n(d, 'closed')} closed, {n(d, 'open')} open) | shadow: {len(s)} signals ({n(s, 'closed')} settled, {n(s, 'open')} open, {n(s, 'blocked')} blocked) | chart images: {chart_count(b['id'])}")
    print(f"access: {'this PC + Tailscale (100.64.0.0/10)' if REMOTE_TAILSCALE else 'this PC only'}; port {PORT}")


# ------------------------------------------------------------------------------------------------ overview: account, system health, sessions, schedule, economic calendar (all read-only)
STATUS_DIR = ROOT / "reports" / "status"
CONFIGS = (ROOT / "config" / "demo_execution.toml", ROOT / "config" / "btc_demo_execution.toml", ROOT / "config" / "gb4_demo_execution.toml", ROOT / "config" / "ma_demo_execution.toml")
KILL_FILE = ROOT / "config" / "KILL_DEMO"
GB4_KILL_FILE = ROOT / "config" / "KILL_GB4_DEMO"
MA_KILL_FILE = ROOT / "config" / "KILL_MA_DEMO"
CALENDAR_DIR = ROOT / "data" / "calendar"
FF_NAME = "ff_calendar.json"                         # saved by ff_calendar.py inside IMAGE_ROOT
SESSIONS = (("Tokyo", "Asia/Tokyo", 9, 18), ("London", "Europe/London", 8, 17), ("New York", "America/New_York", 8, 17))
M5_WINDOWS_UTC = ((8 * 60, 11 * 60 + 5, "London"), (14 * 60 + 30, 17 * 60 + 35, "New York"))      # same windows as gold_unified/demo/schedule.py
def h4b_windows(day_utc: datetime) -> tuple:
    """The h4b windows of the day as the demo bot uses them (the standard 3 hours, or the longer hours when the settings say so)."""
    try:
        if str(ROOT) not in sys.path:
            sys.path.append(str(ROOT))                  # the dashboard is started from its own folder
        from gold_unified.demo.schedule import m5_windows
        long = tomllib.loads((ROOT / "config" / "demo_execution.toml").read_text(encoding="utf-8"))["strategies"]["forward_h4b_native"].get("session_hours") == "long"
        w = m5_windows(day_utc, long)
        return ((w[0][0], w[0][1], "London"), (w[1][0], w[1][1], "New York"))
    except (OSError, KeyError, ValueError, ImportError):
        return M5_WINDOWS_UTC


EVENT_NAMES = {"NFP": "US Non-Farm Payrolls", "CPI": "US Consumer Price Index", "FOMC_STATEMENT": "FOMC rate statement", "FOMC_PRESS_CONFERENCE": "FOMC press conference",
               "ISM_MANUFACTURING": "ISM Manufacturing PMI", "ISM_SERVICES": "ISM Services PMI"}


def account(max_points: int = 240) -> dict | None:
    """Latest equity snapshot of the demo account and a thinned balance / equity history."""
    if not DEMO_DB.exists():
        return None
    c = _ro(DEMO_DB)
    try:
        rows = c.execute("SELECT ts_utc, balance, equity, floating, open_positions FROM equity_snapshots ORDER BY id").fetchall()
    except sqlite3.OperationalError:
        return None
    finally:
        c.close()
    if not rows:
        return None
    step = max(1, len(rows) // max_points)
    kept = rows[::step]
    if (len(rows) - 1) % step:
        kept.append(rows[-1])
    last = rows[-1]
    return dict(balance=last["balance"], equity=last["equity"], floating=last["floating"], open_positions=last["open_positions"], at=_iso(_ist(last["ts_utc"])),
                history=[[_iso(_ist(r["ts_utc"])), r["balance"], r["equity"]] for r in kept])


def _heartbeat(name: str, now: datetime) -> dict | None:
    try:
        h = json.loads((STATUS_DIR / name).read_text(encoding="utf-8"))
        return dict(age_min=round((now - datetime.fromisoformat(h["utc"])).total_seconds() / 60, 1), state=h.get("state"))
    except (OSError, ValueError, KeyError, TypeError):
        return None


def strategy_settings() -> dict:
    """strategy name -> enabled / timeframe / maximum holding hours, from the two demo configuration files."""
    out = {}
    for f in CONFIGS:
        try:
            cfg = tomllib.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for name, s in cfg.get("strategies", {}).items():
            out[name] = dict(enabled=bool(s.get("enabled")), timeframe=s.get("timeframe"), max_hold_hours=s.get("max_hold_hours"))
    return out


def gold_is_trading(now: datetime) -> bool:
    n = now.astimezone(timezone.utc)
    return not (n.weekday() == 5 or (n.weekday() == 4 and n.hour >= 22) or (n.weekday() == 6 and n.hour < 22))


def sessions(now: datetime) -> list[dict]:
    """Market sessions as IST minutes of the day (they follow each city's summer time)."""
    out = []
    for name, zone, a, b in SESSIONS:
        tz = ZoneInfo(zone)
        local = now.astimezone(tz)
        start, end = (local.replace(hour=h, minute=0, second=0, microsecond=0).astimezone(IST) for h in (a, b))
        out.append(dict(name=name, start=start.hour * 60 + start.minute, end=end.hour * 60 + end.minute, hours=f"{start:%H:%M}-{end:%H:%M}",
                        open=local.weekday() < 5 and a <= local.hour < b))
    return out


def schedule_today(now: datetime) -> list[dict]:
    """Today's (IST) bot check times and today's high-impact US events, in time order."""
    today = now.astimezone(IST).date()
    ev = []

    def add(t: datetime, kind: str, who: str, what: str) -> None:
        t = t.astimezone(IST)
        if t.date() == today:
            ev.append(dict(at=_iso(t), t=f"{t:%H:%M}", kind=kind, who=who, what=what))

    for shift in (-1, 0, 1):
        d = today + timedelta(days=shift)
        utc0 = datetime(d.year, d.month, d.day, tzinfo=timezone.utc)
        for h in range(0, 24, 4):                                              # H4 bars open on multiples of 4 h of the broker's server day
            t = datetime(d.year, d.month, d.day, h, tzinfo=SERVER_TZ)
            if gold_is_trading(t - timedelta(minutes=1)):
                add(t, "run", "S4 / h4pb", "H4 candle closes, signals checked")
        for a, b, label in h4b_windows(utc0):
            if utc0.weekday() < 5:
                add(utc0 + timedelta(minutes=a), "trade", "h4b / h4b BTC", f"{label} breakout window starts")
                add(utc0 + timedelta(minutes=b), "run", "h4b / h4b BTC", f"{label} breakout window ends")
        if datetime(d.year, d.month, d.day, 12, tzinfo=SERVER_TZ).weekday() < 5:
            add(datetime(d.year, d.month, d.day, 23, 55, tzinfo=SERVER_TZ), "run", "h4b / h4b BTC", "flat before the daily rollover")
    hour = now.astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)       # GB4-C checks every H1 close: only the next one is listed
    if gold_is_trading(hour - timedelta(minutes=1)):
        add(hour, "run", "GB4-C", "H1 candle closes, signal checked (repeats every hour)")
        add(hour, "run", "MA 1m / MA 5m", "checked after every 1-minute and 5-minute candle while gold trades")
    for e in merged_events(today, today)[0]:
        if e["time_known"] and e["impact"] == "High":
            add(datetime.fromisoformat(e["at"]), "news", e["currency"], e["title"])
    return sorted(ev, key=lambda x: x["at"])


def calendar_events(first, last) -> list[dict]:
    """High-impact US events between two IST dates, from the project's calendar files. Never invents an event; inferred rows are left out."""
    seen, out = set(), []
    for name in ("us_news_calendar_base.csv", "us_news_calendar_extension.csv"):
        try:
            rows = list(csv.DictReader((CALENDAR_DIR / name).read_text(encoding="utf-8-sig").splitlines()))
        except OSError:
            continue
        for r in rows:
            kind = r.get("event_type") or ""
            if kind not in EVENT_NAMES or str(r.get("verification_status", "")).startswith("UNVERIFIED_INFERRED"):
                continue
            t = _ist(r.get("datetime_utc"))
            known = str(r.get("time_known", "True")).lower() != "false" and t is not None
            try:
                day = t.date() if t else datetime.fromisoformat(r.get("date_et", "")).date()
            except ValueError:
                continue
            if first <= day <= last and (kind, day) not in seen:
                seen.add((kind, day))
                out.append(dict(type=kind, title=EVENT_NAMES[kind], day=day.isoformat(), at=_iso(t) if known else None, time_known=known, tier=2 if kind.startswith("ISM") else 1,
                                note=None if known else "time not published (US Eastern day)"))
    return sorted(out, key=lambda e: (e["day"], e["at"] or ""))


def forexfactory() -> tuple[list[dict], str | None, str | None]:
    """(USD events, last IST day the saved copy covers, when it was downloaded) from the calendar saved by ff_calendar.py."""
    try:
        saved = json.loads((IMAGE_ROOT / FF_NAME).read_text(encoding="utf-8"))
        rows = list(saved.get("events") or [])
    except (OSError, ValueError, AttributeError):
        return [], None, None
    out, through = [], None
    for r in rows:
        t = _ist(r.get("date"))
        if t is None or r.get("country") != "USD":
            continue
        day = t.date().isoformat()
        through = max(through or day, day)
        timed = bool(r.get("timed", r.get("impact") != "Holiday"))
        out.append(dict(title=r.get("title"), currency="USD", impact=r.get("impact"), day=day, at=_iso(t) if timed else None, time_known=timed, label=None if timed else r.get("label"),
                        actual=r.get("actual") or None, better=r.get("better") or 0, forecast=r.get("forecast") or None, previous=r.get("previous") or None, source="ForexFactory"))
    return out, through, saved.get("updated")


def merged_events(first, last) -> tuple[list[dict], str | None, str | None]:
    """ForexFactory only. The project's own calendar is a fallback for when no ForexFactory copy has been saved at all."""
    ff, through, updated = forexfactory()
    if through is not None:
        out = [e for e in ff if first.isoformat() <= e["day"] <= last.isoformat()]
    else:
        out = [dict(title=e["title"], currency="USD", impact="High", day=e["day"], at=e["at"], time_known=e["time_known"], label=None, actual=None, better=0, forecast=None, previous=None,
                    source="project calendar") for e in calendar_events(first, last)]
    return sorted(out, key=lambda e: (e["day"], e["at"] or "")), through, updated


def status(now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    return dict(updated=_iso(now.astimezone(IST)), account=account(), market_open=gold_is_trading(now), killed=KILL_FILE.exists(), gb4_killed=GB4_KILL_FILE.exists(), ma_killed=MA_KILL_FILE.exists(), strategies=strategy_settings(),
                heartbeats=dict(demo=_heartbeat("demo_heartbeat.json", now), btc=_heartbeat("btc_demo_heartbeat.json", now), gb4=_heartbeat("gb4_demo_heartbeat.json", now), ma=_heartbeat("ma_demo_heartbeat.json", now), watchdog=_heartbeat("watchdog_heartbeat.json", now)),
                sessions=sessions(now), timeline=schedule_today(now))


def news(now: datetime | None = None, days: int = 90, limit: int = 150) -> dict:
    """Events from the start of this week (so past days can be looked up) to `days` ahead. `upcoming` = today onwards."""
    today = (now or datetime.now(timezone.utc)).astimezone(IST).date()
    events, through, updated = merged_events(today - timedelta(days=7), today + timedelta(days=days))
    return dict(events=[e for e in events if e["day"] >= today.isoformat()][:limit], recent=[e for e in events if e["day"] < today.isoformat()], ff_through=through, ff_updated=updated)


def gold_price() -> float | None:
    try:
        return float(json.loads((IMAGE_ROOT / "live.json").read_text(encoding="utf-8"))["prices"]["GOLD"]["bid"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


# ------------------------------------------------------------------------------------------------ http
class Handler(BaseHTTPRequestHandler):
    server_version = "GoldDash/1.0"

    def _send(self, code: int, body: bytes, ctype: str = "text/plain; charset=utf-8", cache: str = "no-store") -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self' 'unsafe-inline' https://cdnjs.cloudflare.com; style-src 'self' 'unsafe-inline'; img-src 'self' data:")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _guard(self) -> bool:
        if not allowed(self.client_address[0]):
            self._send(403, b"403 forbidden")
            return False
        return True

    def do_GET(self) -> None:
        if not self._guard():
            return
        u = urlparse(self.path)
        q = parse_qs(u.query)
        try:
            if u.path in ("/", "/index.html"):
                self._send(200, (HERE / "index.html").read_bytes(), "text/html; charset=utf-8")
            elif u.path == "/health":
                self._send(200, b"ok")
            elif u.path == "/api/live":
                f = IMAGE_ROOT / "live.json"                                   # written (atomically) by live_prices.py / charts.py: current bid/ask for the markets of open trades
                try:
                    body = json.dumps(json.loads(f.read_text(encoding="utf-8"))).encode()
                except (OSError, ValueError):
                    body = b'{"updated": null, "prices": {}}'                  # missing or unreadable: no prices, never an error page
                self._send(200, body, "application/json")
            elif u.path == "/api/levels":
                import levels
                out = levels.current()
                out["price"] = gold_price()
                if str(HERE.parent) not in sys.path:
                    sys.path.append(str(HERE.parent))                          # the bot code (ma_demo, gold_unified) lives one folder up
                try:
                    from ma_demo import sr
                    out["bot_uses_them"] = hasattr(sr, "manual_levels")          # False until the bot change is approved and the dashboard restarted
                except Exception:
                    out["bot_uses_them"] = False
                try:
                    from gold_unified.demo.config import load_config
                    c = load_config()
                    out["gold_uses_them"] = all(c.strategies[n].owner_levels_block for n in ("P6", "P9b"))
                except Exception:
                    out["gold_uses_them"] = False
                self._send(200, json.dumps(out).encode(), "application/json")
            elif u.path == "/api/levels/image":
                import levels
                pic = levels.picture()
                if pic is None:
                    self._send(404, b"not found")
                else:
                    self._send(200, pic[0], pic[1])
            elif u.path == "/api/missed":
                self._send(200, json.dumps(missed()).encode(), "application/json")
            elif u.path == "/api/performance":
                self._send(200, json.dumps(performance.load()).encode(), "application/json")
            elif u.path == "/api/bots":
                self._send(200, json.dumps([dict(id=b["id"], name=b["name"], strategies=b["strategies"], shadow_only=bool(b.get("shadow_only"))) for b in BOTS]).encode(), "application/json")
            elif u.path == "/api/chart":
                bot = (q.get("bot") or [""])[0]
                try:
                    import livechart
                    out = livechart.build(bot) if any(x["id"] == bot for x in BOTS) else dict(ok=False, why="unknown bot")
                except Exception as e:                                       # a missing file or a bad read never breaks the page
                    out = dict(ok=False, why=f"chart not available ({type(e).__name__})")
                self._send(200, json.dumps(out).encode(), "application/json", "no-store")
            elif u.path == "/api/status":
                self._send(200, json.dumps(status(), default=str).encode(), "application/json")
            elif u.path == "/api/news":
                self._send(200, json.dumps(news()).encode(), "application/json")
            elif u.path == "/api/trades":
                bot = (q.get("bot") or ["ALL"])[0]
                src = (q.get("src") or ["demo"])[0]
                if src not in ("demo", "shadow") or not (bot == "CRYPTO" or any(b["id"] == bot for b in BOTS)):
                    self._send(400, b"bad request")
                    return
                self._send(200, json.dumps(payload(bot, src), default=str).encode(), "application/json")
            elif u.path.startswith("/img/"):
                parts = unquote(u.path)[5:].split("/")
                p = safe_png(parts[0], parts[1]) if len(parts) == 2 else None
                if p is None:
                    self._send(404, b"not found")
                else:
                    self._send(200, p.read_bytes(), "image/png", "max-age=300")
            else:
                self._send(404, b"not found")
        except sqlite3.Error as e:
            self._send(503, f"ledger unavailable: {type(e).__name__}".encode())
        except Exception as e:                                    # never leak paths or internals
            self._send(500, f"error: {type(e).__name__}".encode())

    do_HEAD = do_GET

    def _no(self) -> None:
        if self._guard():
            self._send(405, b"read-only dashboard: GET only")

    do_PUT = do_DELETE = do_PATCH = _no

    def do_POST(self) -> None:
        """Only /api/close (actions.py: closing one demo trade, from this PC only). Everything else stays read-only."""
        if not self._guard():
            return
        if urlparse(self.path).path == "/api/levels":                  # the owner's own support / resistance prices: allowed from this PC and the phone (Tailscale)
            try:
                import levels
                length = int(self.headers.get("Content-Length") or 0)
                if not 0 < length <= levels.MAX_BODY:
                    code, out = 413, dict(ok=False, message="Too large. Use a smaller screenshot.")
                else:
                    code, out = levels.handle(self.headers, self.server.server_address[1], self.rfile.read(length), gold_price())
            except Exception as e:
                code, out = 500, dict(ok=False, message=f"error: {type(e).__name__}")
            self._send(code, json.dumps(out).encode(), "application/json")
            return
        if urlparse(self.path).path != "/api/close":
            self._send(405, b"read-only dashboard: GET only")
            return
        try:
            import actions
            length = min(int(self.headers.get("Content-Length") or 0), 1000)
            code, out = actions.handle(self.client_address[0], self.headers, self.server.server_address[1], self.rfile.read(length))
        except Exception as e:                                    # never leak paths or internals
            code, out = 500, dict(ok=False, message=f"error: {type(e).__name__}")
        self._send(code, json.dumps(out).encode(), "application/json")

    def log_message(self, fmt, *args) -> None:
        """One line per request on stderr (client address, request line, status). Useful to see whether a friend's browser reaches the server; the console of start_dashboard.bat shows it."""
        sys.stderr.write(f"{datetime.now(IST):%Y-%m-%d %H:%M:%S} {self.client_address[0]} {fmt % args}\n")
        sys.stderr.flush()


def serve(port: int = PORT, host: str | None = None) -> None:
    host = host or ("0.0.0.0" if REMOTE_TAILSCALE else "127.0.0.1")
    srv = ThreadingHTTPServer((host, port), Handler)
    print(f"GOLD dashboard (read-only, except closing a demo trade from this PC) on http://127.0.0.1:{port}  | listening on {host} | remote access: {'Tailscale only' if REMOTE_TAILSCALE else 'off'}", flush=True)
    try:
        srv.serve_forever()
    finally:
        srv.server_close()


if __name__ == "__main__":
    if "--test" in sys.argv:
        self_test()
    else:
        serve(int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else PORT)
