"""Demo execution tick: the single entry point run by the scheduler every few minutes.

Sleep behaviour (low RAM and CPU): the first part uses only the standard library. If demo execution is not approved, or no demo position is open and no strategy bar has just
closed, the tick records a heartbeat and exits without importing pandas, MetaTrader5 or matplotlib. Only when there is work does it wake up:
  1. refresh data and run the frozen strategies (no broker connection needed),
  2. take the MT5 lock, connect, verify the approved DEMO account, honour the kill switch, sync fills/exits, move trailing stops, then decide and place orders,
  3. send Telegram messages, record everything, disconnect.
"""
from __future__ import annotations

import json
import sys
import time
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .. import atomic
from ..lock import LockBusy, run_child

ROOT = Path(__file__).resolve().parents[2]


def _heartbeat(state: str, extra: dict | None = None) -> None:
    extra = dict(extra or {})
    f = ROOT / "reports" / "status" / extra.pop("file", "demo_heartbeat.json")
    f.parent.mkdir(parents=True, exist_ok=True)
    atomic.write_text(f, json.dumps({"utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "state": state, **(extra or {})}))


def _sub(script: str, *args, timeout=900) -> str:
    r = run_child([sys.executable, "-I", str(ROOT / "scripts" / script), *args], timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError(f"{script} exit {r.returncode}: {(r.stdout + r.stderr)[-300:].strip()}")
    return r.stdout.strip().splitlines()[-1] if r.stdout.strip() else ""


NATIVE_BY_TF = {"M5": ("forward_h4b_native", "h4b"), "H4": ("forward_h4pb_native", "h4pb")}


def _collect_native(tf: str, cfg, cal) -> list:
    """Signals of the vendored frozen forward_h4b (M5) / forward_h4pb (H4) code on the closed candles of the Standard terminal (read-only), for the last two closed bars; the freshness gate drops stale ones."""
    from .. import adapters_runner as ar
    from ..lock import FileLock
    from .signals import from_native
    if tf not in NATIVE_BY_TF:
        return []
    strategy, key = NATIVE_BY_TF[tf]
    if strategy not in cfg.strategies or not cfg.strategies[strategy].enabled:
        return []
    if key == "h4pb" and cfg.strategies[strategy].variant == "no_small_checks":
        key = "h4pb_simple"
    if key == "h4b" and cfg.strategies[strategy].variant == "trailing_breakout":
        key = "h4b_trail"
    elif key == "h4b" and cfg.strategies[strategy].session_hours == "long":
        key = "h4b_long"
    with FileLock(ROOT / "work" / "mt5.lock", wait_s=180, ttl_s=1200):
        res = ar.native_signals(key, 2)
    return [s for s in (from_native(cfg, strategy, c, cal) for c in res["candidates"]) if s is not None]


P6_WAIT_S = 540.0                      # P6 signals go stale after 10 min; never wait longer than that for the shadow run's lock
RETRY_S = {"M5": 30, "M15": 30, "H4": 60}     # pause between retries of a collection that failed
GIVE_UP_S = {"M5": 240, "M15": 540, "H4": 1200}   # after this long the bar's signals would be stale / the bar is abandoned loudly


class DataNotReady(RuntimeError):
    """The newly closed bar is not in the data yet (broker/terminal late): retry, never mark the bar processed."""


def _retry_wait(led, tf: str, now) -> bool:
    v = led.get_state(f"retry_after:{tf}")
    try:
        return bool(v) and now < datetime.fromisoformat(v)
    except ValueError:
        return False


def _collect(tf: str, cfg, cal, led, now_utc=None) -> list:
    """Run the frozen strategies for the timeframe that just closed and convert their candidates to demo signals."""
    from .. import adapters_runner as ar
    from ..lock import FileLock
    from .signals import from_candidate
    out = []
    if tf == "M15":
        with FileLock(ROOT / "work" / "mt5.lock", wait_s=180, ttl_s=1200):
            _sub("update_gold_store.py")
        from ..p6_shared import p6_result
        wanted = {n for n in ("P6", "P9b") if n in cfg.strategies and cfg.strategies[n].enabled}
        simple = {n for n in wanted if cfg.strategies[n].variant.startswith("no_min_atr_stop")}
        no_rr = sorted(n for n in simple if cfg.strategies[n].variant.endswith("_no_min_rr"))
        cands = []
        if wanted - simple:
            res, _how = p6_result(lambda: ar.run_adapter("p6_adapter.py", "signals", timeout=1500), wait_s=P6_WAIT_S)     # shares the shadow run's result; raises LockBusy (collection retried next tick) instead of returning nothing
            cands += [c for c in ar.p6_candidates_from_result(res) if c.strategy in wanted - simple]
        if simple:                                                  # the demo's own run without the minimum ATR stop; the shadow keeps the frozen rules
            blocked = sorted(n for n in simple if cfg.strategies[n].level_in_way_block)
            weak = sorted(n for n in simple if cfg.strategies[n].weak_volume_bounce)
            args = tuple(x for flag, names in (("--no-min-rr", no_rr), ("--level-block", blocked), ("--weak-bounce", weak)) if names for x in (flag, ",".join(names)))
            res = ar.run_adapter("p6_simple_adapter.py", "signals", timeout=1500, args=args)
            owner = set(blocked) | set(weak)
            cands += [replace(c, version="legacy-no-min-atr-rr" if c.strategy in no_rr else "legacy-no-min-atr-sr" if c.strategy in owner else "legacy-no-min-atr") for c in ar.p6_candidates_from_result(res) if c.strategy in simple]
        out = [from_candidate(cfg, c, cal) for c in cands if c.strategy in cfg.strategies and cfg.strategies[c.strategy].enabled]
    elif tf == "H4":
        with FileLock(ROOT / "work" / "mt5.lock", wait_s=180, ttl_s=1200):
            ar.run_adapter("s4_adapter.py", "update", timeout=600)
            _sub("update_gold_store.py")
        simple = "S4" in cfg.strategies and cfg.strategies["S4"].variant == "simple_breakout"
        cands, _gated, _ = ar.s4_candidates(script="s4_simple.py") if simple else ar.s4_candidates()
        if simple:
            cands = [replace(c, version="v1.0-simple") if c.strategy == "S4" else c for c in cands]
        out = [from_candidate(cfg, c, cal) for c in cands if c.strategy in cfg.strategies and cfg.strategies[c.strategy].enabled]
    out += _collect_native(tf, cfg, cal)
    return [s for s in out if s is not None]


def run_tick(now_utc: datetime | None = None, force_tfs: list | None = None, config_path=None, approval_path=None, ledger_path=None, follower_ledgers: dict | None = None, lane: str | None = None) -> dict:
    """lane (owner, 3 Dec 2026): "h4b" = only the M5 strategy (its own scheduled task, so it never waits for the slow ones); "main" = everything else; None = all in one run."""
    t0 = time.time()
    state_key = "last_processed_m5" if lane == "h4b" else "last_processed"       # separate keys: two tasks never overwrite each other's progress

    def beat(state: str, extra: dict | None = None) -> None:
        _heartbeat(state, dict(extra or {}, **({"file": "h4b_demo_heartbeat.json"} if lane == "h4b" else {})))
    now = now_utc or datetime.now(timezone.utc)
    from .config import DEFAULT_APPROVAL, DEFAULT_CONFIG, check_approval, load_config
    from .ledger import DemoLedger
    from .schedule import due_timeframes
    cfg = load_config(config_path or DEFAULT_CONFIG)
    led = DemoLedger(ledger_path or ROOT / "data" / "demo_ledger.db")
    ok, why = check_approval(cfg, approval_path or DEFAULT_APPROVAL)
    if not ok:
        beat("idle_not_approved", {"why": why})
        return {"state": "idle", "reason": why}
    enabled = {s.timeframe for s in cfg.strategies.values() if s.enabled and s.timeframe in ("M5", "M15", "H4")}
    if lane == "h4b":
        enabled &= {"M5"}
    elif lane == "main":
        enabled -= {"M5"}
    last = json.loads(led.get_state(state_key) or "{}")
    h4b_cfg = cfg.strategies.get("forward_h4b_native")
    due = list(force_tfs) if force_tfs else due_timeframes(enabled, now, last, bool(h4b_cfg and h4b_cfg.session_hours == "long"))
    due = [tf for tf in due if force_tfs or not _retry_wait(led, tf, now)]      # a failed collection is retried after a short pause, not every minute
    first = None
    if not force_tfs and "M5" in due and len(due) > 1:          # h4b moves fast: check and place its M5 order BEFORE the slower strategies are collected
        first = run_tick(now_utc, ["M5"], config_path, approval_path, ledger_path, follower_ledgers, lane)
        due = [tf for tf in due if tf != "M5"]
        last = json.loads(led.get_state(state_key) or "{}")
        now = now_utc or datetime.now(timezone.utc)
    open_n = len([t for t in led.open_trades() if lane != "h4b" or t["strategy"] == "forward_h4b_native"])
    killed = cfg.kill_file.exists() or bool(led.get_state("kill"))
    h4b_rows = []                                                   # (strategy, ORDER row) of the frozen forward bots
    from .follow_h4b import LEDGERS as _REAL_LEDGERS, TAGS, pending_orders
    LEDGERS = _REAL_LEDGERS if follower_ledgers is None else follower_ledgers      # tests point the followers at temporary ledgers
    for fname in (() if lane == "h4b" else ("forward_h4b", "forward_h4pb")):
        if fname in cfg.strategies and cfg.strategies[fname].enabled and fname in LEDGERS:
            h4b_rows += [(fname, r) for r in pending_orders(led, LEDGERS[fname], TAGS[fname])]      # one os.stat() when the frozen bot's ledger has not changed
    if not due and open_n == 0 and not killed and not h4b_rows:
        beat("sleeping", {"enabled_timeframes": sorted(enabled)})
        return {"state": "sleeping", "seconds": round(time.time() - t0, 3)}
    # ------------------------------------------------------------- awake: heavy imports only from here on
    import MetaTrader5 as mt5
    from ..guard import load_env_file
    from ..lock import FileLock
    from ..newscal import NewsCalendar
    from . import executor as ex
    from .signals import LiveData, from_h4b_row
    from .telegram_trade import IST, Notifier, candle_chart, entry_messages, exit_chart, exit_messages, ist_now, send_once_per_chat
    env = load_env_file(ROOT / ".env")
    notifier = Notifier(env)
    cal = NewsCalendar(ROOT / "data" / "calendar")
    summary = {"state": "awake", "due": due, "orders": list((first or {}).get("orders", [])), "rejections": (first or {}).get("rejections", 0)}
    signals = []
    done = set()                                                    # timeframes whose collection really completed; only these are marked processed
    for tf in due:
        try:
            got = _collect(tf, cfg, cal, led, now)
            signals += got
            done.add(tf)
            led.set_state(f"retry_after:{tf}", "")
            led.log("INFO", f"collect_{tf}", f"{len(got)} signal(s) from the frozen strategies")
        except Exception as e:
            from .schedule import last_close
            age_s = (now - last_close(now, tf)).total_seconds()
            if age_s > GIVE_UP_S.get(tf, 900):                      # too late to act on this bar: abandon it LOUDLY so the next bar is not blocked
                done.add(tf)
                led.log("ERROR", f"collect_{tf}", f"GAVE UP on the {tf} bar closed at {last_close(now, tf).isoformat()} after {age_s / 60:.0f} min: {type(e).__name__}: {e}")
            else:
                led.set_state(f"retry_after:{tf}", (now + timedelta(seconds=RETRY_S.get(tf, 60))).isoformat())
                led.log("WARN" if isinstance(e, (DataNotReady, LockBusy)) else "ERROR", f"collect_{tf}", f"{type(e).__name__}: {e} (bar NOT marked processed; retry in {RETRY_S.get(tf, 60)} s)")
    h4b_signals = [x for x in (from_h4b_row(cfg, r, cal, fname) for fname, r in h4b_rows) if x is not None]
    with FileLock(ROOT / "work" / "mt5.lock", wait_s=180, ttl_s=1200):
        if not mt5.initialize(path=cfg.terminal_path):
            led.log("ERROR", "mt5", f"initialize failed {mt5.last_error()}")
            beat("mt5_error")
            return {**summary, "state": "mt5_error"}
        try:
            ex.guard(mt5, cfg, led)                                          # approval + the verified demo account; raises otherwise
            kill = ex.enforce_kill(mt5, cfg, led)
            sync = ex.sync_trades(mt5, cfg, led)
            data = LiveData(ROOT, mt5)
            moved = ex.manage_trailing(mt5, cfg, led, data) if not kill["killed"] else 0
            stopped = ex.enforce_time_stops(mt5, cfg, led, now) if not kill["killed"] else 0
            native_exits = ex.manage_native_exits(mt5, cfg, led, now) if not kill["killed"] else 0
            summary.update(sync=sync, trailing_moves=moved, time_stops=stopped, native_rule_exits=native_exits, kill=kill)
            acct3 = str(mt5.account_info().login)[-3:]

            def notify(sig, out):
                df = data.chart_frame(sig.strategy, sig.market)
                plan = out["plan"]
                png = None
                if df is not None:
                    png = candle_chart(df, out["fill"], out["sl"], out["tp"], f"{sig.strategy} {sig.symbol} {sig.timeframe}", sig.direction, signal_time=sig.bar_time,
                                       tp_label="TP (protective)" if plan["protective_tp"] else "TP")
                row = led.rows("SELECT checks FROM decisions WHERE signal_id=? ORDER BY id DESC LIMIT 1", (sig.signal_id,))
                n_checks = len(json.loads(row[0]["checks"])) if row else 0
                sig_ist = datetime.fromisoformat(sig.signal_time_utc).astimezone(IST).strftime("%Y-%m-%d %H:%M")
                cap, det = entry_messages(strategy=sig.strategy, version=sig.version, symbol=sig.symbol, timeframe=sig.timeframe, direction=sig.direction, reason=sig.reason, signal_bar=sig.bar_time,
                                          signal_closed_ist=sig_ist, fill=out["fill"], sl=out["sl"], tp=out["tp"], protective_tp=plan["protective_tp"], lots=out["lots"], risk_usd=plan["risk_usd"],
                                          risk_price_usd=plan["risk_price_usd"], risk_costs_usd=plan["risk_slippage_usd"] + plan["risk_commission_usd"], conversion_rate=plan["conversion_rate"],
                                          reference_equity=plan["reference_equity"], real_equity=plan["equity"], spread=plan["spread"], slippage=(out["fill"] - plan["price"]) * sig.direction,
                                          account_last3=acct3, checks_passed=n_checks, experimental=cfg.strategies[sig.strategy].experimental, now_ist=ist_now(), feed_offset=plan.get("feed_offset"))
                notifier.send(cap, png, details=det)

            if not kill["killed"]:
                for s in sorted(signals + h4b_signals, key=lambda x: x.signal_time_utc):
                    try:
                        r = ex.process_signal(mt5, cfg, led, s, now_utc=now, notify=notify)
                        if r.get("order_ok"):
                            summary["orders"].append(f"{s.strategy} {s.symbol}")
                        elif r["decision"] == "REJECT":
                            summary["rejections"] += 1
                        if s.strategy in TAGS:
                            from .follow_h4b import mark_followed
                            mark_followed(led, str(s.payload.get("ticket")), TAGS[s.strategy], s.signal_id)
                    except (ex.NotApproved, ex.AccountBlocked) as e:
                        led.log("CRITICAL", "guard", str(e))
                        break
            if not kill["killed"]:                                           # exits the frozen bots made by their own rules (time stop, max hold, rollover) are mirrored on the copy
                from .follow_h4b import mark_exit_done, pending_exits
                for fname in ("forward_h4b", "forward_h4pb"):
                    if fname in cfg.strategies and cfg.strategies[fname].enabled and fname in LEDGERS and led.open_trades():
                        for e in pending_exits(led, LEDGERS[fname], TAGS[fname]):
                            res = ex.mirror_bot_exit(mt5, cfg, led, e["signal_id"], e["ticket"], e["reason"], fname)
                            if res is not False:                                  # closed, or nothing to close; retry next tick only if the close failed
                                mark_exit_done(led, e["ticket"], TAGS[fname])
                            summary.setdefault("mirrored_exits", []).append(f"{fname} {e['ticket']} {e['reason']}")
            sync2 = ex.sync_trades(mt5, cfg, led)                            # pick up fills immediately
            for t in led.closed_trades():                                    # exit notifications (once per trade)
                if led.get_state(f"exit_notified:{t['ticket']}") is None and notifier.configured:
                    cap, det = exit_messages(t, acct3)
                    try:                                                         # the chart screenshot of the finished trade; a missing chart never changes the message or the trading
                        df = data.chart_frame(t["strategy"], t["market"])
                        png = exit_chart(df, t, f"{t['strategy']} {t['symbol']} {t['timeframe']}") if df is not None else None
                    except Exception:
                        png = None
                    if send_once_per_chat(notifier, led, f"exit_notified:{t['ticket']}", cap, png, det):      # per chat: one chat failing never repeats it to the other or hides it from that chat
                        led.set_state(f"exit_notified:{t['ticket']}", "1")
        finally:
            mt5.shutdown()
    for tf in due:
        from .schedule import last_close
        if tf not in done:
            continue
        last[tf] = last_close(now, tf).isoformat()
    led.set_state(state_key, json.dumps(last))
    led.log("INFO", "tick", json.dumps({k: v for k, v in summary.items() if k != "state"}, default=str)[:900])
    beat("awake_done", {"seconds": round(time.time() - t0, 1)})
    return {**summary, "seconds": round(time.time() - t0, 1)}
