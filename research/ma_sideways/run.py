"""PLAN.md. Research only. `python run.py history` = 2015-2022; `python run.py recent` = what each filter says about the recent demo trades (read-only, description only)."""
import sys
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "research" / "ma_dynamic_exit"), str(ROOT / "dashboard_web")]
from run import load, prepare  # noqa: E402
from switch import trade  # noqa: E402

OUT = ROOT / "reports" / "ma_sideways"
NAMES = ("GAP15", "QUIET20", "TRENDY", "WIDE", "SLOPE", "BREAKOUT")


def context(d):
    a = prepare(d)
    c = d.close
    a["er"] = np.nan_to_num(((c - c.shift(20)) / c.diff().abs().rolling(20).sum()).to_numpy())          # the two the exit replay reads (as in ma_entry_filters)
    a["atrmed"] = np.nan_to_num(pd.Series(a["atr"]).rolling(240).median().to_numpy(), nan=np.inf)
    crossed = a["cross"] != 0
    at = np.where(crossed, np.arange(len(c)), np.nan)
    since = np.arange(len(c)) - pd.Series(at).ffill().shift(1).to_numpy()                      # candles since the previous cross
    others = pd.Series(crossed.astype(float)).rolling(20).sum().shift(1).to_numpy()
    er = np.nan_to_num(((c - c.shift(20)).abs() / c.diff().abs().rolling(20).sum()).to_numpy())
    span = (d.high.rolling(30).max() - d.low.rolling(30).min()).to_numpy()
    ema21 = c.ewm(span=21, adjust=False).mean()
    slope = (ema21 - ema21.shift(10)).to_numpy()
    top, bottom = d.high.rolling(20).max().shift(1).to_numpy(), d.low.rolling(20).min().shift(1).to_numpy()

    def passes(i, s):
        atr, price = a["atr"][i], a["c"][i]
        return dict(GAP15=bool(not since[i] < 15), QUIET20=bool(others[i] == 0), TRENDY=bool(er[i] >= 0.30), WIDE=bool(span[i] >= 5 * atr), SLOPE=bool(s * slope[i] >= 0.5 * atr),
                    BREAKOUT=bool(price > top[i] if s > 0 else price < bottom[i]))

    return a, passes


def history():
    a, passes = context(load())
    rows = []
    for i in np.flatnonzero(a["cross"]):
        if i + 2 >= len(a["c"]) or a["time"][i] < np.datetime64("2015-01-01"):
            continue
        s = int(a["cross"][i])
        rows.append(dict(passes(i, s), time=a["time"][i], r=trade(a, i, s, "S1", "today")[1]))
    x = pd.DataFrame(rows)
    assert x.time.max() < pd.Timestamp("2023-01-01")
    new = x.time >= "2020-01-01"
    lines = ["# MA_M1 sideways filters, 2015-2022", "", "Rules: research/ma_sideways/PLAN.md. $ per trade at ATR $1.8, today-like cost, 0.01 lot.", "",
             "| filter | trades taken | kept % | win % | $ per trade | 2015-19 | 2020-22 | total $ |", "|---|---|---|---|---|---|---|---|"]
    every = pd.Series(True, index=x.index)
    for label, m in [("no filter", every)] + [(f"{n}{suffix}", x[n] if not suffix else ~x[n]) for n in NAMES for suffix in ("", " skipped ones")]:
        t = x[m]
        lines.append(f"| {label} | {len(t)} | {100 * len(t) / len(x):.0f} | {100 * (t.r > 0).mean():.1f} | {t.r.mean() * 1.8:+.3f} | {x.r[m & ~new].mean() * 1.8:+.3f} | {x.r[m & new].mean() * 1.8:+.3f} | "
                     f"{t.r.sum() * 1.8:+,.0f} |")
    good = [n for n in NAMES if x.r[x[n] & ~new].mean() > 0 and x.r[x[n] & new].mean() > 0]
    lines += ["", f"## Verdict: {'PASS: ' + ', '.join(good) if good else 'FAIL (no filter is above 0 in both periods)'}"]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


def recent(count=8):
    import sqlite3

    import MetaTrader5 as mt5
    import performance
    from extras import DEMO_SYMBOL, DEMO_TERMINAL
    from gold_unified.lock import FileLock

    db = sqlite3.connect(f"file:{(ROOT / 'data' / 'ma_demo_ledger.db').as_posix()}?mode=ro", uri=True)
    trades = db.execute("SELECT open_time, direction, net_pnl, status FROM trades WHERE strategy='MA_M1' ORDER BY open_time DESC LIMIT ?", (count,)).fetchall()
    with FileLock(ROOT / "work" / "mt5.lock", wait_s=30, ttl_s=200):
        assert mt5.initialize(path=DEMO_TERMINAL, timeout=15000), mt5.last_error()
        try:
            rates = mt5.copy_rates_from_pos(DEMO_SYMBOL["GOLD"], mt5.TIMEFRAME_M1, 1, 12000)          # noqa: bar-limit (prepare() ignores the first 3000)
            point = mt5.symbol_info(DEMO_SYMBOL["GOLD"]).point
        finally:
            mt5.shutdown()
    d = pd.DataFrame(rates).rename(columns={"tick_volume": "volume"})
    d["time"] = pd.to_datetime(d["time"], unit="s")
    d["spread"] = d.spread * point
    a, passes = context(d[["time", "open", "high", "low", "close", "volume", "spread"]])
    for opened, s, pnl, status in reversed(trades):
        when = datetime.fromisoformat(opened).astimezone(performance.SERVER_TZ).replace(tzinfo=None, second=0, microsecond=0)
        i = int(np.searchsorted(a["time"], np.datetime64(when - timedelta(minutes=1)), side="right")) - 1
        ist = (datetime.fromisoformat(opened) + timedelta(hours=5, minutes=30)).strftime("%H:%M")
        blocked = [n for n, ok in passes(i, s).items() if not ok]
        print(ist, "BUY " if s > 0 else "SELL", "open" if status == "OPEN" else f"{pnl:+.2f}", "| would be skipped by:", ", ".join(blocked) or "none")


if __name__ == "__main__":
    history() if sys.argv[1] == "history" else recent()
