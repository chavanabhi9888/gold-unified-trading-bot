"""Shadow pipeline. Usage: python run_pipeline.py --preset fast|p6|daily   (or --steps a,b,c)
Every step runs in isolation: a failure is written to the ledger's run_events as ERROR and the next step still runs. No orders are ever sent.

  fast  (every 15 min): gold_store, s4_update, s4, h4b, h4pb, h4b_native, h4pb_native, settle_legacy, settle_native
  p6    (hourly)      : gold_store, p6, settle_legacy
  daily (04:00 IST)   : calendar, health, status, dashboard   (the 04:00 Telegram message was dropped 2026-11-26: the digest (12:00 AM and 12:00 PM IST) replaces it; step 'telegram' still exists for --steps)
"""
import json
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(r"C:\GOLD_UNIFIED")
sys.path.insert(0, str(ROOT))
from gold_unified import adapters_runner as ar  # noqa: E402
from gold_unified import atomic  # noqa: E402
from gold_unified import health as hl  # noqa: E402
from gold_unified import mirror_h4b  # noqa: E402
from gold_unified import native_shadow  # noqa: E402
from gold_unified.guard import load_env_file  # noqa: E402
from gold_unified.lock import FileLock, LockBusy, run_child  # noqa: E402
from gold_unified.monitor import telegram_notifier  # noqa: E402
from gold_unified.newscal import NewsCalendar  # noqa: E402
from gold_unified.shadow_engine import process_candidates  # noqa: E402
from gold_unified.status import build_status  # noqa: E402
from gold_unified.timezone import server_to_utc  # noqa: E402
from gold_unified.store import Ledger  # noqa: E402

PRESETS = {"fast": "gold_store,s4_update,s4,h4b,h4pb,h4b_native,h4pb_native,settle_legacy,settle_native", "p6": "gold_store,p6,settle_legacy", "daily": "calendar,health,status,dashboard"}
PY = sys.executable
EQUITY, RISK = 10_000.0, 0.5
STATUS_DIR = ROOT / "reports" / "status"
STATUS_DIR.mkdir(parents=True, exist_ok=True)
(ROOT / "work").mkdir(exist_ok=True)
led = Ledger(ROOT / "data" / "ledger.db")
cal = NewsCalendar(ROOT / "data" / "calendar")
env = load_env_file(ROOT / ".env")
ctx: dict = {}
TASKS = ["GOLD_UNIFIED_Daily_Shadow", "GOLD_UNIFIED_Fast", "GOLD_UNIFIED_P6_Hourly", "GOLD_UNIFIED_Digest"]


def sub(script: str, *args, timeout=900):
    r = run_child([PY, "-I", str(ROOT / "scripts" / script), *args], timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError(f"{script} exit {r.returncode}: {(r.stdout + r.stderr)[-300:].strip()}")
    return r.stdout.strip().splitlines()[-1] if r.stdout.strip() else ""


def mt5_locked(fn):
    with FileLock(ROOT / "work" / "mt5.lock", wait_s=180, ttl_s=1200):
        return fn()


# ------------------------------------------------------------------------------------------------ steps
def step_gold_store():
    return mt5_locked(lambda: sub("update_gold_store.py"))


def step_s4_update():
    return str(mt5_locked(lambda: ar.run_adapter("s4_adapter.py", "update", timeout=600)))


def step_s4():
    c, gated, res = ar.s4_candidates()
    n_g = ar.apply_gated(led, gated)
    o = process_candidates(native_shadow.AllowConcurrent(led), c, EQUITY, RISK, cal)
    return f"{len(c)} candidates, {len(o.new)} new, {n_g} gated by S4N's frozen guard, {len(o.blocked)} blocked, {len(o.in_position)} in position, {o.duplicates} already logged"


def step_p6():
    from gold_unified.p6_shared import p6_result
    res, how = p6_result(lambda: ar.run_adapter("p6_adapter.py", "signals", timeout=2400), wait_s=1800)     # waits for the demo tick's run and reuses its result; raises (never skips) if the lock is not freed
    c = ar.p6_candidates_from_result(res)
    o = process_candidates(native_shadow.AllowConcurrent(led), c, EQUITY, RISK, cal)
    return f"bars {res['n_bars']} ({how}), {len(c)} candidates, {len(o.new)} new, {len(o.blocked)} blocked, {len(o.in_position)} in position, {o.duplicates} already logged"


def step_h4b():
    out = mirror_h4b.sync(led, cal)
    return json.dumps(out, default=str)


def step_h4pb():
    out = mirror_h4b.sync_h4pb(led, cal)
    return json.dumps(out, default=str)


def _native(strategy):
    return mt5_locked(lambda: native_shadow.collect(led, cal, strategy, EQUITY, RISK))


def step_h4b_native():
    return _native("forward_h4b_native")


def step_h4pb_native():
    return _native("forward_h4pb_native")


def step_settle_native():
    return json.dumps(native_shadow.settle(led))


def step_settle_legacy():
    a, b = ar.settle_p6(led), ar.settle_s4(led)
    return f"P6/P9b {a}; S4/S4N { {k: v for k, v in b.items() if k != 'open_detail'} }"


def step_calendar():
    left = cal.days_left(pd.Timestamp.now())
    bad = {k: v for k, v in left.items() if v < 30}
    if bad:
        led.log_event("calendar", "WARN", f"verified news coverage running out (days left): {bad}")
    return f"days of verified coverage left: {left}"


def step_health():
    checks = hl.check_scheduler(TASKS, max_age_min={"GOLD_UNIFIED_Fast": 60, "GOLD_UNIFIED_P6_Hourly": 240, "GOLD_UNIFIED_Daily_Shadow": 26 * 60, "GOLD_UNIFIED_Digest": 780})
    paths = dict(x.split("=", 1) for x in env.get("GOLD_WATCH_TERMINALS", "").split(";") if "=" in x)
    with FileLock(ROOT / "work" / "mt5.lock", wait_s=180, ttl_s=1200):
        for label, p in paths.items():
            checks.append(hl.check_mt5(label, p, tick_symbol="GOLD" if label.startswith("standard") else None))
    for tf, m in (("M15", 15), ("H4", 240)):
        d = pd.read_parquet(ROOT / "data" / "gold" / f"{tf}.parquet")
        last_utc = server_to_utc(pd.DatetimeIndex([d["time"].iloc[-1]]))[0].tz_localize(None)       # the gold store is in server time
        checks.append(hl.check_store_age(f"gold store {tf}", last_utc, m))
    h4 = pd.read_parquet(ROOT / "data" / "s4store" / "GOLD_H4.parquet")
    checks.append(hl.check_store_age("S4 store H4 (UTC)", h4["time"].iloc[-1].tz_localize(None), 240))
    checks += hl.check_calendar(cal, pd.Timestamp.now())
    checks.append(hl.check_heartbeat("algo-trading watchdog process", STATUS_DIR / "watchdog_heartbeat.json", 5))
    checks.append(hl.check_file_age("dashboard", ROOT / "reports" / "dashboard.html", 30))
    try:
        led.count("signals")
        checks.append(hl.Check("ledger", "OK", f"{led.count('signals')} signals, {led.count('shadow_results')} results"))
    except Exception as e:
        checks.append(hl.Check("ledger", "ERROR", str(e)))
    atomic.write_text(STATUS_DIR / "health_latest.json", json.dumps([c.__dict__ for c in checks], indent=1))
    for c in checks:
        if c.status != "OK":
            led.log_event("health", c.status if c.status in ("WARN", "ERROR") else "WARN", f"{c.name}: {c.detail}")
    ctx["checks"] = checks
    return ", ".join(f"{k} {sum(c.status == k for c in checks)}" for k in ("OK", "WARN", "ERROR"))


def _load_checks():
    if "checks" in ctx:
        return ctx["checks"]
    f = STATUS_DIR / "health_latest.json"
    return [hl.Check(**d) for d in json.loads(f.read_text(encoding="utf-8"))] if f.exists() else []


def step_status():
    last = led.last_event("status", "OK")
    since = pd.Timestamp(last["ts_utc"]).to_pydatetime() if last else None
    text, info = build_status(led, _load_checks(), since_utc=since)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    (STATUS_DIR / f"STATUS_{stamp}.md").write_text(text, encoding="utf-8")
    (STATUS_DIR / "STATUS_latest.md").write_text(text, encoding="utf-8")
    ctx["status_info"] = info
    return json.dumps(info)


def step_dashboard():
    return sub("make_dashboard.py")


def step_telegram():
    notify = telegram_notifier(env)
    i = ctx.get("status_info", {})
    msg = (f"GOLD_UNIFIED shadow status: {i.get('new_signals', 0)} new signals ({i.get('valid', 0)} VALID), {i.get('blocked', 0)} blocked, {i.get('open', 0)} open, "
           f"{i.get('closed_total', 0)} closed total, {i.get('errors', 0)} errors, {i.get('checks_bad', 0)} checks not OK. Shadow only, no orders. Full report: reports/status/STATUS_latest.md")
    notify(msg)
    return "sent" if env.get("TELEGRAM_BOT_TOKEN") and env.get("TELEGRAM_CHAT_IDS") else "Telegram not configured: printed only"


STEPS = {k[5:]: v for k, v in globals().items() if k.startswith("step_")}


LOGF = ROOT / "reports" / "pipeline.log"


def say(msg):
    print(msg, flush=True)
    with open(LOGF, "a", encoding="utf-8") as f:
        f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} {msg}" + chr(10))


def main():
    a = sys.argv[1:]
    names = (a[a.index("--steps") + 1] if "--steps" in a else PRESETS[a[a.index("--preset") + 1]]).split(",")
    rc = 0
    for n in names:
        t0 = time.time()
        try:
            msg = STEPS[n]()
            led.log_event(n, "OK", f"{msg} [{time.time() - t0:.0f}s]")
            say(f"OK    {n}: {msg}")
        except LockBusy as e:
            led.log_event(n, "ERROR", f"NOT RUN, lock not freed in time: {e}")
            say(f"SKIP  {n}: {e}")
        except Exception as e:
            led.log_event(n, "ERROR", f"{type(e).__name__}: {e}")
            print(f"ERROR {n}: {type(e).__name__}: {e}\n{traceback.format_exc(limit=2)}", flush=True)
            if led.error_streak(n) >= 2:                  # one transient failure (for example a refused MT5 login) is logged but does not turn the whole run, and the task's last result, into a failure; the same step failing twice in a row does
                rc = 1
    sys.exit(rc)


if __name__ == "__main__":
    main()
