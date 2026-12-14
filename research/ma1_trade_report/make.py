"""One CSV of every closed MA 1m demo order, from broker ticks (owner, 4 Dec 2026). Read-only: no order, no ledger write.

Money = price units = USD at 0.01 lot, measured on the closing side (Bid for a BUY, Ask for a SELL). Minutes are counted from the entry.
"""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "dashboard_web")]
import MetaTrader5 as mt5  # noqa: E402

import performance  # noqa: E402
import server as S  # noqa: E402
from extras import DEMO_SYMBOL, DEMO_TERMINAL  # noqa: E402
from gold_unified.lock import FileLock  # noqa: E402

OUT = ROOT / "reports" / "ma1_trades" / "ma1_trade_report.csv"
ZONE = performance.SERVER_TZ


def first(t, mask):
    i = np.flatnonzero(mask)
    return int(i[0]) if len(i) else None


def minute(t, i):
    return None if i is None else round(float(t[i]), 1)


def measure(trade, t, gain, mods, held):
    """t: minutes after entry of each tick; gain: closing-side profit of each tick; mods: (minutes, new stop, reason); held: minutes the order was open."""
    side, entry, sl = (1 if trade["side"] == "BUY" else -1), trade["entry"], trade["sl"]
    out = {}
    live = t <= held
    in_profit = first(t, live & (gain > 0))
    out["min_to_first_profit"] = minute(t, in_profit)
    for level in (3, 5, 10, 15):
        out[f"min_to_plus_{level}"] = minute(t, first(t, live & (gain >= level)))

    peak = int(np.argmax(np.where(live, gain, -np.inf)))
    best = float(gain[peak])
    out["best_while_open"] = round(max(best, 0.0), 2)
    out["min_of_best"] = minute(t, peak) if best > 0 else None
    out["best_price"] = round(entry + side * best, 2) if best > 0 else None
    out["worst_before_best"] = round(float(min(gain[: peak + 1].min(), 0.0)), 2) if best > 0 else round(float(gain[live].min()), 2)
    back = first(t, (np.arange(len(t)) > peak) & (gain <= 0)) if best > 0 else None
    out["min_back_to_entry_after_best"] = minute(t, back)
    out["minutes_from_best_to_entry"] = None if back is None else round(float(t[back] - t[peak]), 1)

    for start in (3, 5):                                              # the deepest fall from a running high before the final high: what a trail had to survive
        at = first(t, live & (gain >= start))
        if at is None or at > peak:
            out[f"biggest_pullback_before_best_after_plus_{start}"] = None
        else:
            part = gain[at: peak + 1]
            out[f"biggest_pullback_before_best_after_plus_{start}"] = round(float((np.maximum.accumulate(part) - part).max()), 2)

    hit = first(t, (t <= 60) & (side * (entry - sl) + gain <= 0))
    window = (t <= 60) & (np.arange(len(t)) <= (hit if hit is not None else len(t)))
    top = int(np.argmax(np.where(window, gain, -np.inf)))
    out["best_in_60min_first_sl_kept"] = round(max(float(gain[top]), 0.0), 2)
    out["min_of_that_best"] = minute(t, top) if gain[top] > 0 else None
    out["first_sl_touched_at_min"] = minute(t, hit)

    steps, previous, first_move = [], sl, None
    for at, new, reason in mods:
        if performance.SET_UP in (reason or "") or new is None or abs(new - previous) <= 0.005:
            continue
        previous = new
        first_move = at if first_move is None else first_move
        by_hand = " by hand" if performance.BY_HAND in (reason or "") else ""
        so_far = float(max(gain[t <= at].max(initial=0.0), 0.0))
        steps.append(f"{at:.1f}m: stop {new:.2f} (locks {side * (new - entry):+.2f}; high so far {so_far:.2f}){by_hand}")
    out["sl_moves"] = len(steps)
    out["min_of_first_sl_move"] = None if first_move is None else round(first_move, 1)
    out["last_sl"] = round(previous, 2)
    out["last_sl_locks"] = round(side * (previous - entry), 2)
    out["sl_history"] = " | ".join(steps)
    return out


def main():
    trades = [x for x in S.demo_trades("MA1") if x["status"] == "closed" and x["entry"] is not None and x["close"]]
    calc = performance.load()["orders"]
    import sqlite3
    db = sqlite3.connect(f"file:{(ROOT / 'data' / 'ma_demo_ledger.db').as_posix()}?mode=ro", uri=True)
    now = datetime.now(timezone.utc)
    label = lambda u: u.astimezone(ZONE).replace(tzinfo=timezone.utc)             # broker wall clock labelled UTC, as MT5 wants it
    rows = []
    with FileLock(ROOT / "work" / "mt5.lock", wait_s=60, ttl_s=300):
        assert mt5.initialize(path=DEMO_TERMINAL, timeout=15000), mt5.last_error()
        try:
            symbol = DEMO_SYMBOL["GOLD"]
            mt5.symbol_select(symbol, True)
            for x in trades:
                opened = datetime.fromisoformat(x["open"]).astimezone(timezone.utc)
                closed = datetime.fromisoformat(x["close"]).astimezone(timezone.utc)
                held = (closed - opened).total_seconds() / 60
                end = min(now, max(closed, opened + timedelta(minutes=60)) + timedelta(minutes=1))
                ticks = mt5.copy_ticks_range(symbol, label(opened), label(end), mt5.COPY_TICKS_ALL)
                side = 1 if x["side"] == "BUY" else -1
                ticket = x["extra"]["ticket"]
                mods = [((datetime.fromisoformat(ts).astimezone(timezone.utc) - opened).total_seconds() / 60, new, reason)
                        for ts, new, reason in db.execute("SELECT ts_utc, new_value, reason FROM modifications WHERE ticket=? AND ok=1 ORDER BY id", (ticket,))]
                c = calc.get(x["id"], {})
                way = lambda v: "" if v is None else "with" if v else "against"
                row = dict(date_ist=x["open"][:10], opened_ist=x["open"][11:19], closed_ist=x["close"][11:19], version=x["extra"]["version"], side=x["side"], trend_15m=way(c.get("trend_15m")), trend_1h=way(c.get("trend_1h")),
                           entry=round(x["entry"], 2), first_sl=x["sl"], first_tp=x["tp"], exit_price=round(x["exit"], 2), result_usd=x["pnl"], minutes_open=round(held, 1),
                           how_closed=x["exit_type"], safety_close="yes" if x["exit_type"] == "protection_failure" else "")
                if ticks is not None and len(ticks):
                    d = pd.DataFrame(ticks)
                    zoned = pd.to_datetime(d["time_msc"], unit="ms").dt.tz_localize(ZONE, ambiguous="NaT", nonexistent="NaT").dt.tz_convert("UTC")
                    price = d["bid" if side > 0 else "ask"].to_numpy(float)
                    keep = (zoned >= opened).to_numpy() & (price > 0)
                    t = ((zoned[keep] - opened).dt.total_seconds() / 60).to_numpy()
                    gain = side * (price[keep] - x["entry"])
                    if len(t) and (t <= held).any():
                        row.update(measure(x, t, gain, mods, held))
                        row["first_60min_complete"] = "yes" if now >= opened + timedelta(minutes=60) else "no"
                        row["given_back_from_best"] = round(row["best_while_open"] - float(x["pnl"]), 2)
                rows.append(row)
        finally:
            mt5.shutdown()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(OUT, index=False, encoding="utf-8-sig")
    return rows


if __name__ == "__main__":
    r = pd.DataFrame(main())
    print(len(r), "orders", r.date_ist.min(), r.date_ist.max(), "no ticks:", int(r.best_while_open.isna().sum()))
    u = r[(r.safety_close != "yes") & r.best_while_open.notna()]
    pb = "biggest_pullback_before_best_after_plus_5"
    for name, m in (("never +3", u.best_while_open < 3), ("+3 to +5", (u.best_while_open >= 3) & (u.best_while_open < 5)), ("+5 to +10", (u.best_while_open >= 5) & (u.best_while_open < 10)), ("+10 up", u.best_while_open >= 10)):
        g = u[m]
        print(name, len(g), "result", round(g.result_usd.sum(), 2), "best med", g.best_while_open.median(), "min of best med", g.min_of_best.median(), "worst before best med", g.worst_before_best.median(),
              "pullback med/75%", g[pb].median(), g[pb].quantile(.75), "kept", round(g.result_usd.sum() / g.best_while_open.sum(), 2), "held med", g.minutes_open.median())
    print("min to +5 median", u.min_to_plus_5.median(), "count", u.min_to_plus_5.count(), "back to entry after best", u.min_back_to_entry_after_best.count(), "median mins from best", u.minutes_from_best_to_entry.median())
    print(len(u), u.result_usd.sum())
    print(u[u.best_while_open >= 10][["date_ist", "opened_ist", "side", "version", "best_while_open", "min_of_best", pb, "result_usd", "sl_moves"]].to_string(index=False))
