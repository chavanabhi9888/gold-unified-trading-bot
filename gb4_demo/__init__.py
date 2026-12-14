"""GB4 rule C demo trading (research/h1_momentum): H1 breakout BUY on gold. A SEPARATE system from the other demos: own configuration (config/gb4_demo_execution.toml), approval file
(config/GB4_DEMO_APPROVAL.txt, written by the owner only), ledger (data/gb4_demo_ledger.db), magic number 27110301, kill switch, scheduled task and heartbeat. The approval also locks the rule code:
the configuration lists the SHA-256 of every rule file, so a changed rule stops the bot. DEMO ONLY. Live trading is not a supported mode."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config" / "gb4_demo_execution.toml"
APPROVAL = ROOT / "config" / "GB4_DEMO_APPROVAL.txt"
LEDGER = ROOT / "data" / "gb4_demo_ledger.db"
HEARTBEAT = ROOT / "reports" / "status" / "gb4_demo_heartbeat.json"
STRATEGY, VERSION, MARKET = "GB4_C", "GB4C-v1.0", "GOLD"
LOCKED_FILES = ("gb4_demo/__init__.py", "gb4_demo/tick.py", "research/h1_momentum/backtest.py", "research/h1_momentum/backtest_volume10.py",
                "research/h1_momentum/backtest_owner_rule.py", "research/h1_momentum/momentum_record.py")
