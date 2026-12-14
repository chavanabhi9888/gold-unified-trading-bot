"""Health checks for the shadow pipeline: scheduler, MT5 terminals, data freshness, calendar coverage, ledger, dashboard. Read-only.
Every check returns a Check(name, status, detail) with status OK | WARN | ERROR."""
from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd


@dataclass
class Check:
    name: str
    status: str
    detail: str


def check_scheduler(task_names: list[str], max_age_min: dict | None = None) -> list[Check]:
    out = []
    now = datetime.now()
    for t in task_names:
        r = subprocess.run(["schtasks", "/Query", "/TN", t, "/FO", "LIST", "/V"], capture_output=True, text=True)
        if r.returncode != 0:
            out.append(Check(f"task {t}", "ERROR", "not registered"))
            continue
        kv = {k.strip(): v.strip() for k, v in (ln.split(":", 1) for ln in r.stdout.splitlines() if ":" in ln)}
        last_res, last_run, status = kv.get("Last Result", "?"), kv.get("Last Run Time", "?"), kv.get("Status", "?")
        st = "OK"
        detail = f"status {status}; last run {last_run}; last result {last_res}; next {kv.get('Next Run Time', '?')}"
        if status.lower() == "disabled":
            st = "ERROR"
        elif last_res not in ("0", "267009", "267011"):          # 267009 = running, 267011 = not yet run
            st = "WARN"
            detail += " (non-zero last result)"
        never_run = "1999" in last_run                       # Task Scheduler's sentinel for "has not run yet"
        if never_run:
            detail += " (first scheduled run still pending)"
            out.append(Check(f"task {t}", "OK" if re.match(r"\d", kv.get("Next Run Time", "")) else "WARN", detail))
            continue
        limit = (max_age_min or {}).get(t)
        if limit and re.match(r"\d", last_run):
            try:
                age = (now - pd.to_datetime(last_run, dayfirst=True)).total_seconds() / 60
                if age > limit:
                    st = "ERROR" if st == "OK" else st
                    detail += f" (last run {age:.0f} min ago, expected within {limit})"
            except Exception:
                pass
        out.append(Check(f"task {t}", st, detail))
    return out


def check_mt5(label: str, path: str, expect_demo: bool = True, tick_symbol: str | None = None) -> Check:
    import MetaTrader5 as mt5
    try:
        if not mt5.initialize(path=path, timeout=30000):
            return Check(f"MT5 {label}", "ERROR", f"initialize failed {mt5.last_error()}")
        ti, a = mt5.terminal_info(), mt5.account_info()
        if ti is None or a is None:
            return Check(f"MT5 {label}", "ERROR", "terminal or account info unavailable")
        problems = []
        if not ti.connected:
            problems.append("terminal not connected to the broker")
        if expect_demo and a.trade_mode != 0:
            problems.append("ACCOUNT IS NOT DEMO")
        detail = f"account ...{str(a.login)[-3:]} {a.server}, connected {ti.connected}, algo trading {'ON' if ti.trade_allowed else 'off'}"
        if tick_symbol:
            mt5.symbol_select(tick_symbol, True)
            t = mt5.symbol_info_tick(tick_symbol)
            if t is None:
                problems.append(f"no tick for {tick_symbol}")
            else:
                detail += f", {tick_symbol} tick available (bid {t.bid})"
        return Check(f"MT5 {label}", "ERROR" if problems else "OK", detail + ("; " + "; ".join(problems) if problems else ""))
    except Exception as e:
        return Check(f"MT5 {label}", "ERROR", f"{type(e).__name__}: {e}")
    finally:
        try:
            mt5.shutdown()
        except Exception:
            pass


def _market_open(now_utc: pd.Timestamp) -> bool:
    d, h = now_utc.weekday(), now_utc.hour
    return not (d == 5 or (d == 4 and h >= 22) or (d == 6 and h < 22))


def check_store_age(name: str, last_bar_utc_naive: pd.Timestamp, bar_minutes: int, now_utc: pd.Timestamp | None = None, slack_min: int = 45) -> Check:
    """Stale only if a NEWER closed bar should already exist: the next bar closes at last_open + 2 x bar length. Weekend gaps are expected."""
    n = pd.Timestamp(now_utc) if now_utc is not None else pd.Timestamp.now(tz="UTC")
    now = n.tz_convert("UTC").tz_localize(None) if n.tzinfo else n
    if not _market_open(now):
        return Check(name, "OK", f"market closed; last closed bar opened {last_bar_utc_naive}")
    lag = (now - (last_bar_utc_naive + pd.Timedelta(minutes=2 * bar_minutes))).total_seconds() / 60
    st = "OK" if lag <= slack_min else ("WARN" if lag <= 3 * bar_minutes + slack_min else "ERROR")
    return Check(name, st, f"last closed bar opened {last_bar_utc_naive} UTC; " + ("a newer bar is not yet due" if lag <= 0 else f"a newer bar was due {lag:.0f} min ago"))


def check_calendar(cal, today: pd.Timestamp, warn_days: int = 30) -> list[Check]:
    out = []
    for fam, days in cal.days_left(today).items():
        st = "OK" if days >= warn_days else ("WARN" if days >= 0 else "ERROR")
        out.append(Check(f"news calendar {fam}", st, f"{days} days of verified coverage left" + ("" if st == "OK" else ": extend from the official schedule")))
    return out


def check_file_age(name: str, path: Path, max_hours: float) -> Check:
    if not Path(path).exists():
        return Check(name, "ERROR", f"{path} does not exist")
    age = (datetime.now().timestamp() - Path(path).stat().st_mtime) / 3600
    return Check(name, "OK" if age <= max_hours else "WARN", f"updated {age:.1f} h ago")


def check_heartbeat(name: str, path: Path, max_minutes: float) -> Check:
    import json
    if not Path(path).exists():
        return Check(name, "ERROR", "no heartbeat file: the process has never run")
    t = pd.Timestamp(json.loads(Path(path).read_text(encoding="utf-8"))["utc"]).tz_convert("UTC").tz_localize(None)
    age = (pd.Timestamp.now(tz="UTC").tz_localize(None) - t).total_seconds() / 60
    return Check(name, "OK" if age <= max_minutes else "ERROR", f"last heartbeat {age:.1f} min ago (limit {max_minutes:.0f})")
