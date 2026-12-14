"""BTCUSD demo trading of S4 (frozen Donchian-80 on H4). A SEPARATE system from the gold demo: own configuration (config/btc_demo_execution.toml), approval file (config/BTC_DEMO_APPROVAL.txt),
ledger (data/btc_demo_ledger.db), data store (data/btc_live), magic number (27110201), scheduled task and logs. It never reads or writes any gold file; it only re-uses the generic, instrument-agnostic
demo execution functions of gold_unified.demo (account block, gates, order, protection check, trailing, kill switch) by calling them with BTC's own configuration and ledger.
DEMO ONLY. Live trading is not a supported mode."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config" / "btc_demo_execution.toml"
APPROVAL = ROOT / "config" / "BTC_DEMO_APPROVAL.txt"
LEDGER = ROOT / "data" / "btc_demo_ledger.db"
STORE_DIR = ROOT / "data" / "btc_live"
STORE = STORE_DIR / "BTC_H4_utc.parquet"
HEARTBEAT = ROOT / "reports" / "status" / "btc_demo_heartbeat.json"
STRATEGY, VERSION, MARKET, FEED_SYMBOL = "S4_BTC", "S4-BTC-v1.0", "BTCUSD", "BTCUSD"      # FEED_SYMBOL = the Standard terminal's symbol the frozen strategy reads
