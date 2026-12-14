"""Shows the MA demo configuration, its SHA-256 and what config/MA_DEMO_APPROVAL.txt must contain. READ-ONLY (it never writes the approval file)."""
import sys
from pathlib import Path

ROOT = Path(r"C:\GOLD_UNIFIED")
sys.path.insert(0, str(ROOT))
from ma_demo import APPROVAL, CONFIG  # noqa: E402
from ma_demo.tick import approval_state, check_lock  # noqa: E402
from gold_unified.demo.config import config_hash, load_config  # noqa: E402

cfg = load_config(CONFIG)
print(f"config: {CONFIG}\nSHA-256: {config_hash(CONFIG)}\naccount: {cfg.account_number} on {cfg.account_server} (demo only), fixed lot {cfg.fixed_lot}")
for n, s in cfg.strategies.items():
    print(f"strategy: {n} {s.timeframe} BUY and SELL, magic {s.magic} -> {s.symbol_map}, at most {cfg.raw['rule']['max_trades_per_day'][n]} trades a day")
print(f"bot limits: daily loss stop ${cfg.raw['rule']['daily_loss_stop_usd']}, kill at own loss {cfg.risk['kill_on_drawdown_pct']}% of the starting balance, kill file {cfg.kill_file}")
print(f"rule files: {check_lock(cfg)[1]}\nstatus: {approval_state(cfg)}")
print(f"\nTo approve, create {APPROVAL} yourself with exactly these four lines:\nI APPROVE DEMO ORDER TRADING\nCONFIG SHA256: {config_hash(CONFIG)}\nACCOUNT: {cfg.account_number}\nNO LIVE TRADING")
