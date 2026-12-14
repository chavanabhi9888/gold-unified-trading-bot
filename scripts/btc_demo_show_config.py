"""Shows the BTC demo configuration, its SHA-256 and what config\\BTC_DEMO_APPROVAL.txt must contain. READ-ONLY (it never writes the approval file). Also checks the demo account and BTCUSD# via the terminal."""
import sys
from pathlib import Path

ROOT = Path(r"C:\GOLD_UNIFIED")
sys.path.insert(0, str(ROOT))
from btc_demo import APPROVAL, CONFIG  # noqa: E402
from gold_unified.demo.config import check_approval, config_hash, load_config  # noqa: E402

cfg = load_config(CONFIG)
print(f"config: {CONFIG}\nSHA-256: {config_hash(CONFIG)}\naccount: {cfg.account_number} on {cfg.account_server} (demo only), fixed lot {cfg.fixed_lot}")
for n, s in cfg.strategies.items():
    print(f"strategy: {n} {s.timeframe} magic {s.magic} -> {s.symbol_map}, enabled {s.enabled}, max hold {s.max_hold_hours} h, trailing {s.trailing} {s.trail_value} R")
print(f"\napproval file: {APPROVAL}\nstatus: {tuple(str(x).replace('config/DEMO_APPROVAL.txt', 'config/BTC_DEMO_APPROVAL.txt') for x in check_approval(cfg, APPROVAL))}")
print("\nTo approve, create that file yourself with exactly these four lines:\nI APPROVE DEMO ORDER TRADING\nCONFIG SHA256: " + config_hash(CONFIG) + f"\nACCOUNT: {cfg.account_number}\nNO LIVE TRADING")
if "--terminal" in sys.argv:
    import MetaTrader5 as mt5
    from gold_unified.lock import FileLock
    with FileLock(ROOT / "work" / "mt5.lock", wait_s=180, ttl_s=300):
        if mt5.initialize(path=cfg.terminal_path):
            from gold_unified.demo.config import verify_account
            print("\naccount check:", verify_account(mt5, cfg))
            i = mt5.symbol_info("BTCUSD#")
            print("BTCUSD#:", None if i is None else dict(trade_mode=i.trade_mode, volume_min=i.volume_min, spread_points=i.spread, contract=i.trade_contract_size))
            mt5.shutdown()
