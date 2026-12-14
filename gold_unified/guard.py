"""Demo-only guard with a per-bot expected ACCOUNT NUMBER (adapted from scalp_system/execution/safety.py).

A bot may send orders only if ALL hold, checked at startup and before EVERY order:
  1. the MT5 account is a DEMO account (unless live is approved by file, which this project never enables);
  2. the logged-in account number equals the account number configured for THAT bot id
     (so a bot can never trade on another bot's account, e.g. the forward_h4b account).
Exit code 78 = not demo, 79 = wrong or unconfigured account, 80 = account info unavailable.
Account numbers are read from the environment / .env (GOLD_BOT_<ID>_ACCOUNT), never hard-coded or logged in full.
"""
from __future__ import annotations

import os
from pathlib import Path

EXIT_NOT_DEMO = 78
EXIT_WRONG_ACCOUNT = 79
EXIT_NO_ACCOUNT = 80


class GuardRefusal(SystemExit):
    def __init__(self, code: int, reason: str):
        super().__init__(code)
        self.code_, self.reason = code, reason


def _mask(login) -> str:
    s = str(login)
    return "***" + s[-3:] if len(s) > 3 else "***"


def expected_account(bot_id: str, env: dict | None = None) -> int | None:
    key = f"GOLD_BOT_{bot_id.upper()}_ACCOUNT"
    env = os.environ if env is None else env
    v = str(env.get(key, "")).strip()
    return int(v) if v.isdigit() else None


def load_env_file(path: str | Path) -> dict:
    out = {}
    p = Path(path)
    if p.exists():
        for ln in p.read_text(encoding="utf-8-sig").splitlines():
            if "=" in ln and not ln.lstrip().startswith("#"):
                k, v = ln.split("=", 1)
                out[k.strip()] = v.strip()
    return out


def require_demo_account(mt5, bot_id: str, env: dict | None = None, notify=lambda t: None, where: str = "startup") -> bool:
    """Returns True only when the demo + account-number checks pass; otherwise notifies and raises GuardRefusal."""
    a = mt5.account_info()

    def refuse(code: int, why: str):
        msg = f"REFUSING TO TRADE [{bot_id}] ({where}): {why}"
        try:
            notify(msg)
        finally:
            raise GuardRefusal(code, msg)

    if a is None:
        refuse(EXIT_NO_ACCOUNT, "no MT5 account information available")
    if a.trade_mode != mt5.ACCOUNT_TRADE_MODE_DEMO:
        refuse(EXIT_NOT_DEMO, f"account {_mask(a.login)} is not a demo account (trade_mode={a.trade_mode})")
    want = expected_account(bot_id, env)
    if want is None:
        refuse(EXIT_WRONG_ACCOUNT, f"no expected account number configured for bot '{bot_id}' (GOLD_BOT_{bot_id.upper()}_ACCOUNT)")
    if int(a.login) != want:
        refuse(EXIT_WRONG_ACCOUNT, f"logged in to account {_mask(a.login)} but bot '{bot_id}' is bound to {_mask(want)}")
    return True
