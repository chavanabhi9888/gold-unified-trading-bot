"""Shows the GB4 demo configuration, its SHA-256 and what config/GB4_DEMO_APPROVAL.txt must contain. READ-ONLY (it never writes the approval file). --terminal also checks the demo account (read-only)."""
import sys
from pathlib import Path

ROOT = Path(r"C:\GOLD_UNIFIED")
sys.path.insert(0, str(ROOT))
from gb4_demo import APPROVAL, CONFIG, STRATEGY  # noqa: E402
from gb4_demo.tick import approval_state, check_lock  # noqa: E402
from gold_unified.demo.config import config_hash, load_config  # noqa: E402

cfg = load_config(CONFIG)
s = cfg.strategies[STRATEGY]
print(f"config: {CONFIG}\nSHA-256: {config_hash(CONFIG)}\naccount: {cfg.account_number} on {cfg.account_server} (demo only)\nstrategy: {STRATEGY} {s.timeframe} BUY only, magic {s.magic} -> {s.symbol_map}, fixed lot {cfg.fixed_lot}")
print(f"rule files: {check_lock(cfg)[1]}\nstatus: {approval_state(cfg)}")
print(f"\nTo approve, create {APPROVAL} yourself with exactly these four lines:\nI APPROVE DEMO ORDER TRADING\nCONFIG SHA256: {config_hash(CONFIG)}\nACCOUNT: {cfg.account_number}\nNO LIVE TRADING")
if "--terminal" in sys.argv:
    import MetaTrader5 as mt5
    from gold_unified.demo.config import verify_account
    from gold_unified.lock import FileLock
    with FileLock(ROOT / "work" / "mt5.lock", wait_s=180, ttl_s=300):
        if mt5.initialize(path=cfg.terminal_path):
            a = mt5.account_info()
            print("\naccount check:", verify_account(mt5, cfg), "| margin mode:", a.margin_mode, "(2 = hedging) | equity:", round(a.equity, 2))
            print("open positions (magic, type 0=BUY 1=SELL, lots, profit):", [(p.magic, p.type, p.volume, round(p.profit, 2)) for p in mt5.positions_get() or []])
            mt5.shutdown()
