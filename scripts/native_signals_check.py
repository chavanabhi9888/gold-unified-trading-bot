"""DRY RUN of the native ports of forward_h4b and forward_h4pb: shows the signals of the vendored frozen code on the latest closed candles of the Standard terminal (read-only). Places NO order, writes nothing
to any ledger. Usage: python native_signals_check.py [lookback_h4b_m5_bars] [lookback_h4pb_h4_bars]   (defaults 3000 and 40: about the last 10 days)"""
import sys
from pathlib import Path

ROOT = Path(r"C:\GOLD_UNIFIED")
sys.path.insert(0, str(ROOT))
from gold_unified import adapters_runner as ar  # noqa: E402
from gold_unified.lock import FileLock  # noqa: E402

lb5 = int(sys.argv[1]) if len(sys.argv) > 1 else 3000
lb4 = int(sys.argv[2]) if len(sys.argv) > 2 else 40
with FileLock(ROOT / "work" / "mt5.lock", wait_s=180, ttl_s=1200):
    r4 = ar.native_signals("h4pb", lb4)
    r5 = ar.native_signals("h4b", lb5)
print(f"forward_h4pb (H4): server time {r4['server_now']}, last closed bar {r4['last_closed_bar']}, {len(r4['candidates'])} signal(s) in the last {lb4} bars")
for c in r4["candidates"]:
    print(f"   {c['bar_time']}  {'BUY' if c['side'] > 0 else 'SELL'}  stop distance {c['sl_dist']:.2f}  close {c['close']:.2f}")
print(f"forward_h4b (M5): server time {r5['server_now']}, last closed bar {r5['last_closed_bar']}, {len(r5['candidates'])} signal(s) in the last {lb5} bars")
for c in r5["candidates"]:
    print(f"   {c['bar_time']}  {c['session']:<8} {'BUY' if c['side'] > 0 else 'SELL'}  stop {c['sl']:.2f}  close {c['close']:.2f}  {c['reason']}")
