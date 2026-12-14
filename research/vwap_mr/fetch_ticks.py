"""READ-ONLY download of XM Standard GOLD Bid/Ask ticks into work/vwap_mr_ticks/ (broker server time). No order functions. The shared MT5 lock is held for one day of data at a time."""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import MetaTrader5 as mt5  # noqa: E402
import numpy as np  # noqa: E402

from gold_unified.lock import FileLock  # noqa: E402

TERMINAL, SYMBOL = "C:/Program Files/XMTrading MT5/terminal64.exe", "GOLD"
OUT = ROOT / "work" / "vwap_mr_ticks"
START, END = datetime(2023, 1, 1, tzinfo=timezone.utc), datetime(2026, 11, 28, tzinfo=timezone.utc)


def one_day(day):
    with FileLock(ROOT / "work" / "mt5.lock", wait_s=120, ttl_s=600):
        if not mt5.initialize(path=TERMINAL, timeout=60000):
            raise SystemExit(f"terminal not reachable: {mt5.last_error()}")
        try:
            a = mt5.account_info()
            if a is None or a.trade_mode != mt5.ACCOUNT_TRADE_MODE_DEMO:
                raise SystemExit("the Standard terminal is not on a demo account")
            mt5.symbol_select(SYMBOL, True)
            return mt5.copy_ticks_range(SYMBOL, day, day + timedelta(days=1) - timedelta(milliseconds=1), mt5.COPY_TICKS_INFO)
        finally:
            mt5.shutdown()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    month = START
    while month < END:
        after = (month + timedelta(days=32)).replace(day=1)
        path = OUT / f"{month:%Y-%m}.npz"
        if not path.exists():
            parts, day = [], month
            while day < min(after, END):
                if day.weekday() < 5:
                    t = one_day(day)
                    if t is not None and len(t):
                        t = t[(t["bid"] > 0) & (t["ask"] >= t["bid"])]
                        parts.append((t["time_msc"].astype(np.int64), np.round(t["bid"] * 100).astype(np.int32), np.round(t["ask"] * 100).astype(np.int32)))
                day += timedelta(days=1)
            if parts:
                ms, bid, ask = (np.concatenate([p[i] for p in parts]) for i in range(3))
                order = np.argsort(ms, kind="stable")
                np.savez_compressed(path, ms=ms[order], bid=bid[order], ask=ask[order])
                print(f"{month:%Y-%m}: {len(ms):,} ticks on {len(parts)} days", flush=True)
            else:
                print(f"{month:%Y-%m}: no ticks", flush=True)
        month = after


if __name__ == "__main__":
    main()
