"""Supervisor health checks. Alerts (once per outage, plus a recovery notice) when a bot's terminal has
algo trading OFF (terminal_info().trade_allowed == False), is disconnected, or the account does not allow trading.
Telegram credentials come from the environment only; nothing secret is logged."""
from __future__ import annotations

import json
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass
class AlertState:
    """Remembers which problems are already alerted so a 60-second loop does not spam."""
    open_problems: dict = field(default_factory=dict)   # (bot, problem) -> since


def terminal_problems(mt5) -> list[str]:
    ti = mt5.terminal_info()
    if ti is None:
        return ["terminal_info_unavailable"]
    out = []
    if not ti.connected:
        out.append("terminal_disconnected")
    if not ti.trade_allowed:
        out.append("algo_trading_off")
    a = mt5.account_info()
    if a is not None and not a.trade_allowed:
        out.append("account_trading_not_allowed")
    return out


MESSAGES = {
    "algo_trading_off": "ALGO TRADING IS OFF in the terminal: the bot cannot place orders. Click the Algo Trading button (it must be green).",
    "terminal_disconnected": "Terminal is DISCONNECTED from the broker.",
    "account_trading_not_allowed": "The account does not allow trading.",
    "terminal_info_unavailable": "Terminal info unavailable (terminal not running or API blocked).",
}


def check_and_alert(mt5, bot_id: str, state: AlertState, notify, now: datetime | None = None) -> list[str]:
    """Run one check. Returns the current problem list. Alerts on new problems and on recovery."""
    now = now or datetime.now(timezone.utc)
    current = set(terminal_problems(mt5))
    for p in sorted(current):
        key = (bot_id, p)
        if key not in state.open_problems:
            state.open_problems[key] = now
            notify(f"[{bot_id}] {MESSAGES.get(p, p)} (since {now:%Y-%m-%d %H:%M:%S} UTC)")
    for key in [k for k in state.open_problems if k[0] == bot_id and k[1] not in current]:
        since = state.open_problems.pop(key)
        mins = (now - since).total_seconds() / 60
        notify(f"[{bot_id}] RECOVERED: {key[1]} cleared after {mins:.1f} min (gap {since:%H:%M:%S}-{now:%H:%M:%S} UTC)")
    return sorted(current)


def telegram_notifier(env: dict):
    """Returns notify(text). Sends to every chat id in TELEGRAM_CHAT_IDS (comma separated). Falls back to print."""
    token = env.get("TELEGRAM_BOT_TOKEN", "")
    chats = [c.strip() for c in env.get("TELEGRAM_CHAT_IDS", env.get("TELEGRAM_CHAT_ID", "")).split(",") if c.strip()]

    def notify(text: str) -> None:
        print(text, flush=True)
        if not token or not chats:
            return
        for c in chats:
            try:
                data = urllib.parse.urlencode({"chat_id": c, "text": text}).encode()
                urllib.request.urlopen(urllib.request.Request(f"https://api.telegram.org/bot{token}/sendMessage", data=data), timeout=10).read()
            except Exception as e:  # never include the URL (it contains the token)
                print(f"telegram send failed: {type(e).__name__}", flush=True)
    return notify
