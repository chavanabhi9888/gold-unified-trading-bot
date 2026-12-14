"""Watchdog: every 60 s check each configured terminal (read-only) and alert on algo-trading-off / disconnect.
Config in .env:  GOLD_WATCH_TERMINALS=name1=path1;name2=path2   (paths to terminal64.exe)
Telegram: TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_IDS in .env (optional; falls back to the console and the log file).
Writes reports/status/watchdog_heartbeat.json every cycle (the health check reads it) and its own reports/algo_watch.log.
Usage: python algo_watch.py [--once]
"""
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import MetaTrader5 as mt5

ROOT = Path(r"C:\GOLD_UNIFIED")
sys.path.insert(0, str(ROOT))
from gold_unified import atomic  # noqa: E402
from gold_unified.guard import load_env_file  # noqa: E402
from gold_unified.monitor import AlertState, check_and_alert, telegram_notifier  # noqa: E402


class Unavailable:
    terminal_info = staticmethod(lambda: None)
    account_info = staticmethod(lambda: None)


env = load_env_file(ROOT / ".env")
terms = dict(x.split("=", 1) for x in env.get("GOLD_WATCH_TERMINALS", "").split(";") if "=" in x)
assert terms, "set GOLD_WATCH_TERMINALS in .env"
_send = telegram_notifier(env)
LOG = open(ROOT / "reports" / "algo_watch.log", "a", encoding="utf-8", buffering=1)
HB = ROOT / "reports" / "status" / "watchdog_heartbeat.json"
HB.parent.mkdir(parents=True, exist_ok=True)


def notify(text):                      # every alert also goes to the watchdog's own log file
    LOG.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} {text}\n")
    _send(text)


state = AlertState()
once = "--once" in sys.argv
while True:
    for name, path in terms.items():
        if mt5.initialize(path=path):
            check_and_alert(mt5, name, state, notify)
            mt5.shutdown()
        else:
            check_and_alert(Unavailable, name, state, notify)
    atomic.write_text(HB, json.dumps({"utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "terminals": list(terms)}))
    if once:
        break
    time.sleep(60)
