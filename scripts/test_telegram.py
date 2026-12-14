"""Sends ONE test message to Telegram, only if both TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_IDS are filled in C:\GOLD_UNIFIED\.env.
Refuses (and sends nothing) otherwise. Never prints the token."""
import sys
from pathlib import Path
ROOT = Path(r"C:\GOLD_UNIFIED"); sys.path.insert(0, str(ROOT))
from gold_unified.guard import load_env_file
from gold_unified.monitor import telegram_notifier
env = load_env_file(ROOT / ".env")
missing = [k for k in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_IDS") if not env.get(k)]
if missing:
    print("Telegram NOT configured; nothing sent. Fill in:", ", ".join(missing), "in C:\GOLD_UNIFIED\.env"); sys.exit(2)
telegram_notifier(env)("GOLD_UNIFIED test message: shadow mode, no orders. If you can read this, Telegram alerts are configured.")
print("test message sent to", len([c for c in env["TELEGRAM_CHAT_IDS"].split(",") if c.strip()]), "chat(s)")
