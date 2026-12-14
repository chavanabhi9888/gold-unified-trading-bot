r"""WHY WAS THERE NO TRADE? Lists every EMA crossover of an MA strategy and what the bot recorded about it. READ-ONLY: no order, no change to any bot file.

Usage:  python scripts\why_no_trade.py MA_M5 3        (strategy MA_M5 or MA_M1, number of trading days including today)
Times are IST. The crossovers use the same EMA lines as the bot; the time shown is the candle CLOSE (your MT5 chart labels a candle by its open)."""
import re
import sqlite3
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import pandas as pd  # noqa: E402
import MetaTrader5 as mt5  # noqa: E402
from gold_unified.lock import FileLock  # noqa: E402
from ma_demo import LEDGER, MINUTES, rules  # noqa: E402
from ma_demo.tick import STD_TERMINAL, frame, to_server, to_utc  # noqa: E402

IST = ZoneInfo("Asia/Kolkata")


def main(name: str = "MA_M5", days: int = 3) -> None:
    minutes, (fast, slow) = MINUTES[name], rules.SPANS[name]
    with FileLock(ROOT / "work" / "mt5.lock", wait_s=180, ttl_s=300):
        if not mt5.initialize(path=STD_TERMINAL, timeout=30000):
            raise SystemExit(f"Standard MT5 not reachable: {mt5.last_error()}")
        try:
            raw = mt5.copy_rates_from_pos("GOLD", mt5.TIMEFRAME_M1 if minutes == 1 else mt5.TIMEFRAME_M5, 0, 1500 * days + 2000 if minutes == 1 else 300 * days + 1000)
        finally:
            mt5.shutdown()
    d = frame(raw, minutes, to_server(datetime.now(timezone.utc)))
    cross = rules.averages(d, fast, slow)[2]
    wanted = sorted(set(d.time.dt.date))[-days:]
    c = sqlite3.connect(f"file:{LEDGER.as_posix()}?mode=ro", uri=True)
    c.row_factory = sqlite3.Row
    events = [(datetime.fromisoformat(r["ts_utc"]), r["level"], r["step"], r["message"]) for r in c.execute("SELECT * FROM events ORDER BY ts_utc")]
    seen = c.execute("SELECT signal_id, bar_time, direction FROM signals_seen WHERE strategy=?", (name,)).fetchall()
    trades = c.execute("SELECT open_time, close_time FROM trades WHERE strategy=?", (name,)).fetchall()
    print(f"{name}: EMA {fast}/{slow} crossovers on the last {days} trading days (IST, candle close)\n")
    totals = Counter()
    for i in range(len(d)):
        if not cross[i] or d.time.iat[i].date() not in wanted:
            continue
        bar, side = d.time.iat[i], int(cross[i])
        closed = to_utc((bar + timedelta(minutes=minutes)).to_pydatetime())
        kind, detail = None, ""
        ids = [r["signal_id"] for r in seen if r["direction"] == side and pd.Timestamp(r["bar_time"]) == bar]
        for sid in ids:
            row = c.execute("SELECT decision, reasons FROM decisions WHERE signal_id=? ORDER BY id DESC LIMIT 1", (sid,)).fetchone()
            if row and row["decision"] == "ACCEPT":
                kind, detail = "TRADED", ""
            elif row:
                kind, detail = "REFUSED at the order checks", str(row["reasons"]).strip('[]"')[:170]
        if kind is None:
            for t, level, step, msg in events:
                about_this = str(bar) in msg or any(sid in msg for sid in ids)
                near = closed - timedelta(seconds=30) <= t <= closed + timedelta(minutes=4)
                if step == "sr_skip" and about_this and name in msg:
                    kind, detail = "SKIPPED by the stop/target rule", re.sub(r"; signal \w+.*", "", msg.split(": ", 1)[-1])[:170]
                elif step == "stale_signal" and about_this:
                    kind, detail = "TOO LATE", msg[:170]
                elif step == "safety_limit" and near and name in msg:
                    kind, detail = "STOPPED by a daily limit", msg.split(";")[0][:170]
                elif step == "signal_not_approved" and near and name in msg:
                    kind, detail = "NOT APPROVED at that time", ""
                elif level in ("ERROR", "CRITICAL") and near and kind is None:
                    kind, detail = "ERROR near that time", msg.replace("\n", " ")[:170]
        if kind is None:
            held = any(datetime.fromisoformat(o) <= closed and (x is None or datetime.fromisoformat(x) > closed) for o, x in trades)
            if name == "MA_M5" and held:
                kind = "A TRADE WAS ALREADY OPEN (only one at a time)"
            elif minutes == 5 and not 0 < (bar + timedelta(minutes=5)).hour * 60 + (bar + timedelta(minutes=5)).minute < rules.LATE_MINUTE:
                kind = "TOO LATE IN THE DAY (23:12 server time rule)"
            else:
                kind = "NO RECORD (bot not checking: PC asleep/off, paused, not approved, or MT5 problem)"
        totals[kind.split(" (")[0]] += 1
        print(f"{closed.astimezone(IST):%d-%b %H:%M}  {'BUY ' if side > 0 else 'SELL'}  {kind}" + (f"\n                      -> {detail}" if detail else ""))
    print("\nTOTAL:", sum(totals.values()), "crossovers")
    for k, n in totals.most_common():
        print(f"  {n:3d}  {k}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "MA_M5", int(sys.argv[2]) if len(sys.argv) > 2 else 3)
