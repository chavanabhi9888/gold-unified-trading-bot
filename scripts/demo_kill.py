"""EMERGENCY KILL SWITCH for demo execution.
  python demo_kill.py            -> creates config\\KILL_DEMO. The next tick (or run `python demo_tick.py` now) closes every demo position of the bot and blocks all new orders.
  python demo_kill.py --now      -> creates the file AND closes the bot's positions immediately (needs the terminal; only the approved demo account).
  python demo_kill.py --clear    -> removes the kill file and the tripped state so trading may resume (it never bypasses the approval or the account guard)."""
import sys
from pathlib import Path

ROOT = Path(r"C:\GOLD_UNIFIED")
sys.path.insert(0, str(ROOT))
from gold_unified.demo.config import load_config  # noqa: E402
from gold_unified.demo.ledger import DemoLedger  # noqa: E402

cfg = load_config()
led = DemoLedger(ROOT / "data" / "demo_ledger.db")
if "--clear" in sys.argv:
    cfg.kill_file.unlink(missing_ok=True)
    led.set_state("kill", "")
    led.log("INFO", "kill_switch", "kill switch cleared by the owner")
    print("kill switch cleared")
    sys.exit(0)
cfg.kill_file.write_text("kill switch set by the owner\n", encoding="utf-8")
led.log("CRITICAL", "kill_switch", "kill switch file created by the owner")
print("kill switch set:", cfg.kill_file)
if "--now" in sys.argv:
    import MetaTrader5 as mt5
    from gold_unified.demo.executor import enforce_kill
    if not mt5.initialize(path=cfg.terminal_path):
        sys.exit(f"terminal not reachable: {mt5.last_error()}")
    try:
        print(enforce_kill(mt5, cfg, led))
    finally:
        mt5.shutdown()
