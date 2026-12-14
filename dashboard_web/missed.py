"""MISSED SIGNALS: signals the demo bots did not act on because they were offline, asleep, disconnected, late, or waiting for approval (owner's request, 30 Nov 2026).

READ-ONLY toward the bots: places no order, never writes a bot ledger, setting or approval file. It writes only data/missed_signals.db. Run after the trade charts (every 5 minutes).

How each strategy is checked, always with the strategy's own rule code:
  MA 1m, MA 5m, GB4-C : the rules are run again on the closed candles since the last successful check.
  h4b, h4pb           : the frozen adapters, once an hour, looking back to the last successful check.
  S4 BTC              : the frozen adapter on the BTC candle store, once an hour.
  P6, P9b, S4         : the shadow ledger, which re-offers the last 24 hours after a gap (an older gap cannot be listed).
A signal is MISSED when the bot's ledger has no order decision for it, or only a refusal because the signal was too old. A refusal for any other reason (price, spread, limits) is not "missed".
The result shown is an ESTIMATE of that one signal alone; the bot's price, spread, broker and daily-limit checks are not replayed."""
from __future__ import annotations

import json
import math
import sqlite3
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "research" / "h1_momentum")]
DB = ROOT / "data" / "missed_signals.db"
SHADOW_DB = ROOT / "data" / "ledger.db"
LEDGERS = {"MA_M1": "ma_demo_ledger.db", "MA_M5": "ma_demo_ledger.db", "GB4_C": "gb4_demo_ledger.db", "S4_BTC": "btc_demo_ledger.db", "H4B_BTC": "btc_demo_ledger.db"}   # every other strategy: demo_ledger.db
CONFIGS = ("demo_execution.toml", "gb4_demo_execution.toml", "ma_demo_execution.toml", "btc_demo_execution.toml")
SERVER_TZ = ZoneInfo("Europe/Athens")
STD_TERMINAL = "C:/Program Files/XMTrading MT5/terminal64.exe"
START_UTC = datetime(2026, 11, 29, 22, 30, tzinfo=timezone.utc)       # 30 Nov 2026 04:00 IST: nothing before this is listed
MA_020_FROM_UTC = datetime(2026, 11, 30, 4, 11, tzinfo=timezone.utc)  # 30 Nov 09:41 IST: from here the MA 1m minimum score is 0.200; before it the rule was the study's 0.248
OLD_MA_CUT = 0.248
MA_SR_FROM_UTC = datetime(2026, 11, 30, 8, 6, tzinfo=timezone.utc)  # from here: version 3 stop, target and profit lock
SPREAD = 0.26                                                         # usual Ultra Low spread, used only in the estimates
GRACE_MIN = 6                                                         # a signal is judged only after the bot's own age limit plus this
NO_ESTIMATE = {"S4": "trailing exit: not estimated", "S4_BTC": "trailing exit: not estimated", "H4B_BTC": "trailing exit: not estimated"}
MINUTES = {"MA_M1": 1, "MA_M5": 5, "GB4_C": 60, "P6": 15, "P9b": 15, "S4": 240, "S4_BTC": 240, "H4B_BTC": 5, "forward_h4b_native": 5, "forward_h4pb_native": 240}


def utc_of(server) -> datetime:
    return pd.Timestamp(server).to_pydatetime().replace(tzinfo=SERVER_TZ).astimezone(timezone.utc)


def server_of(utc: datetime) -> pd.Timestamp:
    return pd.Timestamp(utc.astimezone(SERVER_TZ).replace(tzinfo=None))


def open_db(path: Path = DB) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(path, timeout=20)
    c.row_factory = sqlite3.Row
    c.execute("""CREATE TABLE IF NOT EXISTS missed (strategy TEXT, bar_time TEXT, direction INTEGER, close_utc TEXT, cause TEXT, found_utc TEXT, entry_ref REAL, sl REAL, tp REAL, sl_dist REAL,
                 rr REAL, note TEXT, est_state TEXT, est_entry REAL, est_pnl REAL, est_exit_utc TEXT, est_rule TEXT, PRIMARY KEY (strategy, bar_time, direction))""")
    c.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT)")
    return c


def get_meta(c, key: str, default=None):
    row = c.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
    return row[0] if row else default


def set_meta(c, key: str, value) -> None:
    c.execute("INSERT INTO meta(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, str(value)))
    c.commit()


def settings(root: Path = ROOT) -> dict:
    """{strategy: max_signal_age_min} of the strategies that are enabled in the demo configurations."""
    import tomllib
    out = {}
    for name in CONFIGS:
        for s, v in tomllib.loads((root / "config" / name).read_text(encoding="utf-8"))["strategies"].items():
            if v.get("enabled") and s in MINUTES:
                out[s] = float(v.get("max_signal_age_min", 10))
    return out


# ------------------------------------------------------------------------------------------------ was it missed, and why (reads the bot's ledger)
# the bot's own deliberate skips: not missed (owner, 11 Dec 2026: the 15-minute ADX "flat_skip" and the trend / pattern "trend_skip" were listed as missed)
SKIP_STEPS = ("safety_limit", "rule_stop", "sr_skip", "one_side_skip", "flat_skip", "trend_skip", "quiet_skip", "position_limit_skip")


def judge(ledger: Path, strategy: str, bar_time: str, direction: int, closed: datetime, max_age_min: float) -> str | None:
    """None when the bot dealt with the signal (order, or a refusal that is not about lateness, or a deliberate skip). Otherwise the reason it was missed, in plain words."""
    if not ledger.exists():
        return "the bot has no record yet (it was not running)"
    c = sqlite3.connect(f"file:{ledger.as_posix()}?mode=ro", uri=True)
    try:
        want = pd.Timestamp(bar_time)
        ids = [r[0] for r in c.execute("SELECT signal_id, bar_time FROM signals_seen WHERE strategy=? AND direction=?", (strategy, direction)) if pd.Timestamp(r[1]) == want]
        for sid in ids:
            rows = c.execute("SELECT decision, reasons FROM decisions WHERE signal_id=? ORDER BY id", (sid,)).fetchall()
            if any(r[0] == "ACCEPT" for r in rows):
                return None
            refused = [str(r[1]) for r in rows if r[0] == "REJECT"]
            if refused:
                return "the bot saw it too late (the signal was too old to trade)" if "signal is fresh" in refused[0] else None
        lo, hi = closed - timedelta(minutes=3), closed + timedelta(minutes=max_age_min + 3)
        events = c.execute("SELECT level, step, message FROM events WHERE ts_utc>=? AND ts_utc<=?", (lo.strftime("%Y-%m-%dT%H:%M:%S"), hi.strftime("%Y-%m-%dT%H:%M:%S"))).fetchall()
    finally:
        c.close()
    from gold_unified.store import signal_id
    try:
        from ma_demo import VERSIONS as now_versions                    # the bot's current versions, so a new version is never missing here
    except Exception:
        now_versions = {}
    own = set(ids) | {signal_id(strategy, v, "GOLD", str(bar_time), direction) for v in ("MA-M1-v1.0", "MA-M5-v1.0", "MA-M1-v1.1", "MA-M5-v1.1", "MA-M1-v1.2", "MA-M5-v1.2", "MA-M1-v1.3", "MA-M1-v1.4", *now_versions.values())}
    if any(step in SKIP_STEPS and any(s in str(msg) for s in own) for _, step, msg in events):
        return None                                                    # skipped on purpose by the bot's own limit
    if any(step == "signal_not_approved" for _, step, _ in events):
        return "the bot was waiting for your approval"
    if any(level in ("ERROR", "CRITICAL") and any(w in str(msg) for w in ("Authorization failed", "IPC timeout", "not reachable", "initialize failed", "No IPC")) for level, _, msg in events):
        return "MT5 connection problem"
    return "the bot did not check it in time (PC asleep or offline, bot paused or not approved, or task not running)"


def record(db, strategy: str, bar_time: str, direction: int, closed: datetime, ages: dict, now: datetime, ledger_dir: Path = ROOT / "data", **fields) -> bool:
    """Judges one signal and saves it when missed. Returns True when a new row was saved."""
    if closed < START_UTC or strategy not in ages or now < closed + timedelta(minutes=ages[strategy] + GRACE_MIN):
        return False
    key = (strategy, str(pd.Timestamp(bar_time)), int(direction))
    if db.execute("SELECT 1 FROM missed WHERE strategy=? AND bar_time=? AND direction=?", key).fetchone():
        return False
    cause = judge(ledger_dir / LEDGERS.get(strategy, "demo_ledger.db"), strategy, bar_time, int(direction), closed, ages[strategy])
    if cause is None:
        return False
    row = dict(strategy=key[0], bar_time=key[1], direction=key[2], close_utc=closed.isoformat(timespec="seconds"), cause=cause, found_utc=now.isoformat(timespec="seconds"),
               est_state="none" if strategy in NO_ESTIMATE else "waiting", est_rule=NO_ESTIMATE.get(strategy), **fields)
    db.execute(f"INSERT INTO missed ({','.join(row)}) VALUES ({','.join('?' * len(row))})", list(row.values()))
    db.commit()
    return True


# ------------------------------------------------------------------------------------------------ estimate of one missed signal alone
def simulate(candles: pd.DataFrame, direction: int, entry_at: pd.Timestamp, stop_dist=None, sl=None, tp=None, rr=None, limit_min=None, arm_h1=False, spread: float = SPREAD, lock: bool = False) -> dict:
    """candles: Standard bid candles (time = open, server time), closed only, ascending. A BUY fills at open + spread and leaves at the bid; a SELL fills at the bid and leaves at the ask
    (bid + spread). The stop is checked first. stop_dist / rr give levels from the fill, otherwise the prices sl / tp are used. arm_h1: GB4 rule C, after an hour closes above +1R the stop moves to +1R.
    lock: the MA profit lock, moved after each candle from that candle's best price (the real bot moves it during the candle, so this is rough)."""
    if not len(candles) or candles.time.iloc[0] > entry_at:
        return dict(state="none", rule="candles no longer available")
    c = candles[candles.time >= entry_at].reset_index(drop=True)
    if not len(c):
        return dict(state="waiting")
    d = int(direction)
    fill = float(c.open.iloc[0]) + (spread if d > 0 else 0.0)
    if stop_dist:
        sl = fill - d * float(stop_dist)
        tp = fill + d * float(stop_dist) * float(rr or 1.0)
    if sl is None or (fill - float(sl)) * d <= 0:
        return dict(state="none", rule="price was already beyond the stop at the entry")
    sl, tp, risk = float(sl), (None if tp is None else float(tp)), abs(fill - float(sl))
    armed, locked, best_seen = False, False, fill
    for i in range(len(c)):
        x, extra = c.iloc[i], 0.0 if d > 0 else spread
        worst = (x.low if d > 0 else x.high) + extra
        best = (x.high if d > 0 else x.low) + extra
        if (worst - sl) * d <= 0:
            return dict(state="closed", entry=fill, sl=sl, tp=tp, pnl=(sl - fill) * d, exit=x.time, rule="stop moved to +1R" if armed else "profit lock" if locked else "stop")
        if tp is not None and (best - tp) * d >= 0:
            return dict(state="closed", entry=fill, sl=sl, tp=tp, pnl=(tp - fill) * d, exit=x.time, rule="target")
        if limit_min and x.time >= entry_at + pd.Timedelta(minutes=limit_min - 1):
            return dict(state="closed", entry=fill, sl=sl, tp=tp, pnl=(x.close + extra - fill) * d, exit=x.time, rule="time limit")
        if lock:
            from ma_demo import sr
            best_seen = max(best_seen, best) if d > 0 else min(best_seen, best)
            new = sr.lock_stop(d, fill, best_seen, sl)
            if new is not None:
                sl, locked = new, True
        if arm_h1 and not armed and x.time.minute == 59 and (x.close - (fill + d * risk)) * d > 0:
            armed, sl = True, fill + d * risk
    last = float(c.close.iloc[-1]) + (0.0 if d > 0 else spread)
    return dict(state="open", entry=fill, sl=sl, tp=tp, pnl=(last - fill) * d, exit=c.time.iloc[-1], rule="not finished")


def estimate(row, candles: dict) -> dict:
    s, minutes = row["strategy"], MINUTES[row["strategy"]]
    entry_at = pd.Timestamp(row["bar_time"]) + pd.Timedelta(minutes=minutes)
    if s in ("forward_h4b_native", "forward_h4pb_native"):                      # the frozen engine of each strategy
        from gold_unified import native_shadow as ns
        frame = candles["M5" if minutes == 5 else "H4"]
        r = ns.replay(s, row["direction"], row["bar_time"], row["sl"], row["sl_dist"], frame, signal_close=row["entry_ref"])
        if r.state in ("rejected", "missing"):
            return dict(state="none", rule=r.rule or "candles no longer available")
        if r.state == "pending":
            return dict(state="waiting")
        risk = float(row["sl_dist"]) if row["sl_dist"] else abs(r.entry_fill - float(row["sl"]))
        return dict(state=r.state, entry=r.entry_fill, pnl=(r.r_net if r.state == "closed" else r.unrealised_r) * risk, exit=pd.Timestamp(r.exit_time) if r.exit_time else None,
                    rule=r.rule or "not finished")
    m1 = candles["M1"]
    if s in ("MA_M1", "MA_M5") and row["sl_dist"] is None:                       # version 3: levels and profit lock
        return simulate(m1, row["direction"], entry_at, sl=row["sl"], tp=row["tp"], limit_min=60 * minutes, lock=True)
    if s in ("MA_M1", "MA_M5"):
        return simulate(m1, row["direction"], entry_at, stop_dist=row["sl_dist"], rr=1.0, limit_min=60 * minutes)
    if s == "GB4_C":
        return simulate(m1, row["direction"], entry_at, stop_dist=row["sl_dist"], rr=row["rr"], limit_min=48 * 60, arm_h1=True)      # the 48-candle limit is counted in clock hours here
    return simulate(m1, row["direction"], entry_at, sl=row["sl"], tp=row["tp"])                                                     # P6, P9b: their own stop and target prices


def update_estimates(db, candles: dict) -> int:
    n = 0
    for row in db.execute("SELECT * FROM missed WHERE est_state IN ('waiting','open')").fetchall():
        try:
            r = estimate(row, candles)
        except Exception as e:
            r = dict(state=row["est_state"], rule=f"estimate failed: {type(e).__name__}")
        exit_utc = utc_of(r["exit"]).isoformat(timespec="seconds") if r.get("exit") is not None else None
        pnl = None if r.get("pnl") is None or not math.isfinite(r["pnl"]) else round(float(r["pnl"]), 2)
        db.execute("UPDATE missed SET est_state=?, est_entry=?, est_pnl=?, est_exit_utc=?, est_rule=?, sl=COALESCE(?, sl), tp=COALESCE(?, tp) WHERE strategy=? AND bar_time=? AND direction=?",
                   (r["state"], r.get("entry"), pnl, exit_utc, r.get("rule"), None if row["strategy"] in ("MA_M1", "MA_M5") and row["sl_dist"] is None else r.get("sl"), r.get("tp"), row["strategy"], row["bar_time"], row["direction"]))
        n += 1
    db.commit()
    return n


# ------------------------------------------------------------------------------------------------ the checks
def since(db, key: str) -> datetime:
    v = get_meta(db, f"done:{key}")
    return datetime.fromisoformat(v) if v else START_UTC


def fetch(db, now: datetime) -> dict:
    """Closed Standard-terminal GOLD candles (read-only)."""
    import MetaTrader5 as mt5
    import momentum_record as mom
    from gold_unified.lock import FileLock
    from ma_demo import rules
    from ma_demo.tick import frame
    gap_min = int((now - min(since(db, "MA_M1"), since(db, "MA_M5"))).total_seconds() // 60) + 600
    with FileLock(ROOT / "work" / "mt5.lock", wait_s=60, ttl_s=300):
        if not mt5.initialize(path=STD_TERMINAL, timeout=20000):
            raise RuntimeError(f"Standard terminal not reachable: {mt5.last_error()}")
        try:
            mt5.symbol_select("GOLD", True)
            raw = {tf: mt5.copy_rates_from_pos("GOLD", code, 0, n) for tf, code, n in (
                ("M1", mt5.TIMEFRAME_M1, min(rules.M1_WINDOW + gap_min, 45000)), ("M5", mt5.TIMEFRAME_M5, rules.M5_WINDOW + min(gap_min // 5, 3000)), ("H4", mt5.TIMEFRAME_H4, 400))}
            h1 = mom.fetch(mt5)[0]
            h4t, d1t = mom.fetch_trend(mt5)
        finally:
            mt5.shutdown()
    if any(v is None or len(v) == 0 for v in raw.values()):
        raise RuntimeError("no candles from the Standard terminal")
    server_now = server_of(now).to_pydatetime()
    out = {tf: frame(raw[tf], m, server_now) for tf, m in (("M1", 1), ("M5", 5))}
    h = pd.DataFrame(raw["H4"])
    h["time"] = pd.to_datetime(h["time"], unit="s")
    out["H4"] = h[h.time + pd.Timedelta(minutes=240) <= server_of(now)][["time", "open", "high", "low", "close", "spread", "tick_volume"]].reset_index(drop=True)
    out["H1"], out["H4T"], out["D1T"] = mom.closed_h1(h1, server_of(now)), h4t, d1t
    return out


def check_ma(db, candles: dict, ages: dict, now: datetime) -> int:
    from ma_demo import rules
    found = 0
    for name, tf, window in (("MA_M1", "M1", rules.M1_WINDOW), ("MA_M5", "M5", rules.M5_WINDOW)):
        if name not in ages:
            continue
        d, minutes = candles[tf], MINUTES[name]
        upto = now - timedelta(minutes=ages[name] + GRACE_MIN)
        closes = d.time + pd.Timedelta(minutes=minutes)
        cross = rules.averages(d, *rules.SPANS[name])[2]
        todo = [i for i in range(len(d)) if cross[i] and server_of(since(db, name)) < closes.iat[i] <= server_of(upto)]
        for i in todo:
            r = rules.DECIDE[name](d.iloc[max(0, i + 1 - window):i + 1])
            closed = utc_of(closes.iat[i])
            signal = r["signal"]
            if name == "MA_M1" and r.get("score") is not None and closed < MA_020_FROM_UTC:
                signal = r["score"] >= OLD_MA_CUT
            if signal:
                levels = dict(sl_dist=r["stop_dist"], rr=1.0)                          # versions 1 and 2: 3 x ATR, 1:1
                if closed >= MA_SR_FROM_UTC:                                          # version 3: no level, no trade, so nothing was missed
                    from ma_demo import sr
                    support, resistance = sr.nearest(*sr.levels(candles["M5"], closes.iat[i]), r["close"])
                    p = sr.plan(r["cross"], r["close"], sr.ASSUMED_SPREAD, support, resistance, r["stop_dist"] / rules.STOP_ATR)
                    levels = dict(sl=p["sl"], tp=p["tp"]) if p["ok"] else None
                if levels:
                    found += record(db, name, str(d.time.iat[i]), r["cross"], closed, ages, now, entry_ref=r["close"],
                                    note=f"score {r['score']:.3f}" if r.get("score") is not None else None, **levels)
            set_meta(db, f"done:{name}", closed.isoformat())                   # saved per cross, so a long catch-up continues where it stopped
        if len(d):
            set_meta(db, f"done:{name}", max(since(db, name), min(upto, utc_of(closes.iat[-1]))).isoformat())
    return found


def check_gb4(db, candles: dict, ages: dict, now: datetime) -> int:
    if "GB4_C" not in ages:
        return 0
    from gb4_demo.tick import signals_from
    done, found = candles["H1"], 0
    upto = now - timedelta(minutes=ages["GB4_C"] + GRACE_MIN)
    for i in range(len(done)):
        closed = utc_of(done.time.iat[i] + pd.Timedelta(hours=1))
        if since(db, "GB4_C") < closed <= upto:
            for s in signals_from(done.iloc[:i + 1].reset_index(drop=True), candles["H4T"], candles["D1T"], "GOLD"):
                found += record(db, "GB4_C", s.bar_time, s.direction, closed, ages, now, entry_ref=s.entry_ref, sl_dist=s.sl_dist, rr=float(s.payload["rr"]))
            set_meta(db, "done:GB4_C", closed.isoformat())
    return found


def hourly(db, key: str, now: datetime) -> bool:
    v = get_meta(db, f"ran:{key}")
    return not v or now - datetime.fromisoformat(v) >= timedelta(minutes=60)


def check_native(db, ages: dict, now: datetime) -> int:
    from gold_unified import adapters_runner as ar
    import tomllib
    from gold_unified.demo.schedule import in_m5_window, market_open
    h4b = tomllib.loads((ROOT / "config" / "demo_execution.toml").read_text(encoding="utf-8"))["strategies"]["forward_h4b_native"]
    long, trail = h4b.get("session_hours") == "long", h4b.get("variant") == "trailing_breakout"
    simple_pb = tomllib.loads((ROOT / "config" / "demo_execution.toml").read_text(encoding="utf-8"))["strategies"]["forward_h4pb_native"].get("variant") == "no_small_checks"
    from gold_unified.lock import FileLock
    found = 0
    for strategy, key, cap in (("forward_h4b_native", "h4b", 1500), ("forward_h4pb_native", "h4pb", 60)):
        if strategy not in ages or not hourly(db, strategy, now) or not market_open(now):
            continue
        if key == "h4b" and trail:                     # the trailing-breakout version has no missed-signal estimate
            continue
        minutes = MINUTES[strategy]
        lookback = min(int((now - since(db, strategy)).total_seconds() // (60 * minutes)) + 14, cap)
        with FileLock(ROOT / "work" / "mt5.lock", wait_s=60, ttl_s=600):
            res = ar.native_signals("h4b_long" if key == "h4b" and long else "h4pb_simple" if key == "h4pb" and simple_pb else key, lookback, timeout=90)
        for x in res["candidates"]:
            closed = utc_of(x["bar_close"])
            if closed <= since(db, strategy) or (strategy == "forward_h4b_native" and not in_m5_window(closed, long)):      # the h4b bot only looks at candles inside its two daily windows
                continue
            if strategy == "forward_h4b_native":
                spread = float(x.get("bar_spread") or 0.25)
                if (spread + 0.20) / max(abs(float(x["close"]) - float(x["sl"])), 1e-9) > 0.15:                          # frozen 15% cost filter: such a signal is not traded
                    continue
            found += record(db, strategy, x["bar_time"], int(x["side"]), closed, ages, now, entry_ref=float(x["close"]), rr=3.0,
                            sl=float(x["sl"]) if x.get("sl") is not None and strategy == "forward_h4b_native" else None, sl_dist=float(x["sl_dist"]) if x.get("sl_dist") is not None else None)
        set_meta(db, f"done:{strategy}", (now - timedelta(minutes=ages[strategy] + GRACE_MIN)).isoformat())
        set_meta(db, f"ran:{strategy}", now.isoformat())
    return found


def check_btc(db, ages: dict, now: datetime) -> int:
    if "S4_BTC" not in ages or not hourly(db, "S4_BTC", now):
        return 0
    from btc_demo import STORE
    from gold_unified.lock import run_child
    lookback = min(int((now - since(db, "S4_BTC")).total_seconds() // 14400) + 2, 200)
    with tempfile.TemporaryDirectory(dir=str(ROOT / "work")) as td:
        out = Path(td) / "s.json"
        r = run_child([sys.executable, "-I", str(ROOT / "btc_demo" / "s4_btc_adapter.py"), "signals", "--store", str(STORE), "--lookback", str(lookback), "--out", str(out)], timeout=90)
        if r.returncode != 0 or not out.exists():
            raise RuntimeError(f"BTC adapter failed (exit {r.returncode})")
        res = json.loads(out.read_text(encoding="utf-8"))
    found = 0
    for x in res["candidates"]:
        closed = pd.Timestamp(x["signal_time_utc"]).to_pydatetime()
        if closed > since(db, "S4_BTC"):
            found += record(db, "S4_BTC", x["bar_open_server"], int(x["sig"]["dir"]), closed, ages, now, entry_ref=float(x["sig"]["entry_price"]), sl=float(x["sig"]["sl"]))
    last = pd.Timestamp(res["last_close_utc"]).to_pydatetime()                    # never past what the BTC store holds: a later top-up is still checked
    set_meta(db, "done:S4_BTC", max(since(db, "S4_BTC"), min(last, now - timedelta(minutes=ages["S4_BTC"] + GRACE_MIN))).isoformat())
    set_meta(db, "ran:S4_BTC", now.isoformat())
    return found


def check_h4b_btc(db, ages: dict, now: datetime) -> int:
    """h4b on BTCUSD, once an hour. The first run only sets the starting point: nothing from before the bot existed is listed."""
    if "H4B_BTC" not in ages or not hourly(db, "H4B_BTC", now):
        return 0
    if not get_meta(db, "done:H4B_BTC"):
        set_meta(db, "done:H4B_BTC", now.isoformat())
        set_meta(db, "ran:H4B_BTC", now.isoformat())
        return 0
    from gold_unified.lock import FileLock, run_child
    lookback = min(int((now - since(db, "H4B_BTC")).total_seconds() // 300) + 14, 1500)
    with tempfile.TemporaryDirectory(dir=str(ROOT / "work")) as td:
        out = Path(td) / "s.json"
        with FileLock(ROOT / "work" / "mt5.lock", wait_s=60, ttl_s=300):
            r = run_child([sys.executable, "-I", str(ROOT / "btc_demo" / "h4b_btc_adapter.py"), "signals", "--lookback", str(lookback), "--out", str(out)], timeout=90)
        if r.returncode != 0 or not out.exists():
            raise RuntimeError(f"BTC h4b adapter failed (exit {r.returncode})")
        res = json.loads(out.read_text(encoding="utf-8"))
    found = 0
    for x in res["candidates"]:
        closed = utc_of(x["bar_close"])
        if closed > since(db, "H4B_BTC"):
            d = int(x["side"])
            found += record(db, "H4B_BTC", x["bar_time"], d, closed, ages, now, entry_ref=float(x["close"]), sl=float(x["close"]) - d * float(x["sl_dist"]), sl_dist=float(x["sl_dist"]))
    set_meta(db, "done:H4B_BTC", max(since(db, "H4B_BTC"), now - timedelta(minutes=ages["H4B_BTC"] + GRACE_MIN)).isoformat())
    set_meta(db, "ran:H4B_BTC", now.isoformat())
    return found


def check_shadow(db, ages: dict, now: datetime, path: Path = SHADOW_DB, ledger_dir: Path = ROOT / "data") -> int:
    if not path.exists():
        return 0
    c = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    c.row_factory = sqlite3.Row
    try:
        rows = c.execute("SELECT strategy, bar_time, direction, entry, stop, status, signal_class, payload FROM signals WHERE strategy IN ('P6','P9b','S4','S4N')").fetchall()
    finally:
        c.close()
    found = 0
    for s in rows:
        if s["status"] == "blocked" or any(w in str(s["signal_class"]).upper() for w in ("BLOCKED", "REJECTED")):
            continue                                                          # the shadow system's own rules refused it
        closed = utc_of(pd.Timestamp(s["bar_time"]) + pd.Timedelta(minutes=MINUTES.get(s["strategy"], 15)))
        tp = None
        if s["strategy"] in ("P6", "P9b"):
            tp = json.loads(s["payload"] or "{}").get("sig", {}).get("tp")
        found += record(db, s["strategy"], s["bar_time"], s["direction"], closed, ages, now, ledger_dir=ledger_dir, entry_ref=s["entry"], sl=s["stop"], tp=tp)
    return found


def run(now: datetime | None = None, db_path: Path = DB) -> dict:
    now = now or datetime.now(timezone.utc)
    db = open_db(db_path)
    ages, errors, found, candles = settings(), [], 0, None

    def step(label, fn):
        nonlocal found
        try:
            found += fn()
        except Exception as e:                                                # one failing check never stops the others; its position is not advanced
            errors.append(f"{label}: {type(e).__name__}: {str(e)[:150]}")

    try:
        candles = fetch(db, now)
    except Exception as e:
        errors.append(f"candles: {type(e).__name__}: {str(e)[:150]}")
    step("P6/P9b/S4", lambda: check_shadow(db, ages, now))
    if candles is not None:
        step("MA", lambda: check_ma(db, candles, ages, now))
        step("GB4-C", lambda: check_gb4(db, candles, ages, now))
    step("BTC", lambda: check_btc(db, ages, now))
    step("BTC h4b", lambda: check_h4b_btc(db, ages, now))
    step("h4b/h4pb", lambda: check_native(db, ages, now))
    if candles is not None:
        step("estimates", lambda: update_estimates(db, candles) * 0)
    set_meta(db, "last_run", now.isoformat(timespec="seconds"))
    set_meta(db, "errors", json.dumps(errors))
    if not errors:
        set_meta(db, "last_ok", now.isoformat(timespec="seconds"))
    total = db.execute("SELECT COUNT(*) FROM missed").fetchone()[0]
    db.close()
    return dict(new=found, total=total, errors=errors)


if __name__ == "__main__":
    print(run())
