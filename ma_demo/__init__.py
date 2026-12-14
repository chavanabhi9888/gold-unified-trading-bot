"""Moving-average demo bot: MA_M1 (EMA 9/21 cross filtered by the model of research/ma_learn_m1) and MA_M5 (EMA 20/50 cross). A SEPARATE system from the other demos: own configuration
(config/ma_demo_execution.toml), approval file (config/MA_DEMO_APPROVAL.txt, written by the owner only), ledger (data/ma_demo_ledger.db), magic numbers 27110401 / 27110402, kill switch,
scheduled task and heartbeat. The approval also locks the rule files. DEMO ONLY. Neither strategy has shown an edge: the M1 study failed its final check, the M5 rules lost in their history check."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config" / "ma_demo_execution.toml"
APPROVAL = ROOT / "config" / "MA_DEMO_APPROVAL.txt"
LEDGER = ROOT / "data" / "ma_demo_ledger.db"
HEARTBEAT = ROOT / "reports" / "status" / "ma_demo_heartbeat.json"
SNAPSHOT = ROOT / "reports" / "status" / "ma_demo_snapshot.json"
MARKET = "GOLD"
NAMES = {"MA_M1": "MA 1m", "MA_M5": "MA 5m", "MA_S1": "MA 1m scalp", "SR_M15": "Level bounce 15m", "LIQ_M5": "Liquidity break 5m"}
VERSIONS = {"MA_M1": "MA-M1-v1.4", "MA_M5": "MA-M5-v1.2", "MA_S1": "MA-S1-v1.0", "SR_M15": "SR-M15-v1.0", "LIQ_M5": "LIQ-M5-v1.1"}
MINUTES = {"MA_M1": 1, "MA_M5": 5, "MA_S1": 1, "SR_M15": 15, "LIQ_M5": 5}
M1_FAMILY = ("MA_M1", "MA_S1")                      # the two EMA 9/21 strategies; MA_S1 is the scalp copy (stop 2, target 4)
LOCKED_FILES = ("ma_demo/__init__.py", "ma_demo/rules.py", "ma_demo/sr.py", "ma_demo/bounce.py", "ma_demo/liquidity.py", "ma_demo/tick.py", "ma_demo/reliability.py", "ma_demo/alerts.py", "ma_demo/health.py", "ma_demo/experiments.py", "ma_demo/model.json", "research/ma_learn_m1/learn.py")
