"""Telegram digest at 12:00 AM and 12:00 PM IST of all strategies (signal / why / why not now / when) with one explanatory chart. Read-only: no order, no ledger write.
Usage: python digest.py [--dry]     --dry prints the text, saves the chart and sends nothing.
Always writes reports/status/digest_latest.txt and digest_latest.png. Credentials: .env only (never printed)."""
import sys
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(r"C:\GOLD_UNIFIED")
sys.path.insert(0, str(ROOT))
from gold_unified import atomic, digest  # noqa: E402
from gold_unified.guard import load_env_file  # noqa: E402
from gold_unified.demo.telegram_trade import Notifier  # noqa: E402

OUT = ROOT / "reports" / "status"


def m5_if_needed(now: datetime):
    """The M5 candles matter only while a session breakout window is open; otherwise no terminal access is needed."""
    st = digest.h4b_state(None, now, set())
    if st["phase"] != "window":
        return None
    try:
        from gold_unified.native_shadow import fetch_candles
        d, _ = fetch_candles("M5", 400)
        return d
    except Exception as e:
        print(f"M5 unavailable: {type(e).__name__}")
        return None


def refresh_health(max_age_h: float = 2.0) -> None:
    """The digest reports the system health, which is otherwise refreshed only by the 04:00 daily run: an old file shows problems that are long gone. Re-run the health step when it is older than max_age_h."""
    import subprocess
    import time
    f = OUT / "health_latest.json"
    if f.exists() and (time.time() - f.stat().st_mtime) / 3600 <= max_age_h:
        return
    try:
        subprocess.run([sys.executable, "-I", str(ROOT / "scripts" / "run_pipeline.py"), "--steps", "health"], timeout=240, capture_output=True, check=False)
    except Exception as e:
        print(f"health refresh failed: {type(e).__name__}")


def main():
    dry = "--dry" in sys.argv
    if not dry:
        refresh_health()
    now = datetime.now(timezone.utc)
    try:
        parts, png, cap = digest.build(now, m5_if_needed(now))
    except Exception as e:
        # A digest that cannot be built must not fail silently: tell the owner (a short text only) and exit with an error so the task shows a failure.
        msg = f"⚠️ <b>GOLD digest could not be built</b> at {now:%H:%M} UTC: {type(e).__name__}. The trading tasks are not affected; see the logs."
        print(msg)
        if not dry:
            n = Notifier(load_env_file(ROOT / ".env"))
            if n.configured:
                n.send(msg)
        raise SystemExit(1)
    sep = "\n\n-----\n\n"
    OUT.mkdir(parents=True, exist_ok=True)
    atomic.write_text(OUT / "digest_latest.txt", sep.join(parts) + sep + cap)
    atomic.write_bytes(OUT / "digest_latest.png", png)
    if dry:
        print(sep.join(parts) + sep + cap)
        return
    n = Notifier(load_env_file(ROOT / ".env"))
    if not n.configured:
        print("Telegram not configured: nothing sent")
        return
    a = min(n.send(p) for p in parts)                              # the smallest count over the parts: a part that reached fewer chats is visible in the log
    b = min(n.send(cap, img) for img in digest.unique_images([png]))      # one chart image per digest, never a duplicate
    print(f"digest sent: {len(parts)} message part(s) to {a} chat(s), chart to {b}")


if __name__ == "__main__":
    main()
