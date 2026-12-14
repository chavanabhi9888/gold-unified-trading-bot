"""PLAN.md. Research only. python research/ma_tick_test/run.py"""
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "dashboard_web"), str(ROOT / "scripts")]
import MetaTrader5 as mt5  # noqa: E402
from extras import DEMO_TERMINAL  # noqa: E402
from gold_unified.lock import FileLock  # noqa: E402
from ma_demo import rules, sr  # noqa: E402

SYM, OUT = "GOLD.i#", ROOT / "reports" / "ma_tick_test"
PERIODS = {"DEV": ("2026-08-26", "2026-10-11"), "OOS": ("2026-10-11", "2026-11-30")}
LADDER = ((3.0, 0.3), (5.0, 1.5), (7.0, 3.5), (10.0, 6.0))
STOP, QUICK_S, HOLD_S, DELAY = 6.0, 90.0, 3600.0, 5


def mt5_call(fn):
    for _ in range(5):
        with FileLock(ROOT / "work" / "mt5.lock", wait_s=120, ttl_s=300):
            if mt5.initialize(path=DEMO_TERMINAL, timeout=15000):
                try:
                    return fn()
                finally:
                    mt5.shutdown()
        time.sleep(3)
    raise RuntimeError("MT5 not reachable")


def candles():
    parts, start = [], datetime(2026, 8, 1, tzinfo=timezone.utc)
    while start < datetime(2026, 12, 1, tzinfo=timezone.utc):
        end = start + timedelta(days=20)
        r = mt5_call(lambda: mt5.copy_rates_range(SYM, mt5.TIMEFRAME_M1, start, end))
        if r is not None and len(r):
            parts.append(pd.DataFrame(r))
        start = end
    d = pd.concat(parts).drop_duplicates("time").sort_values("time").reset_index(drop=True)
    return d[["time", "open", "high", "low", "close", "tick_volume"]]


def ladder(g):
    lock = None
    for level, stop in LADDER:
        if g >= level - 1e-9:
            lock = stop
    if lock is not None and g > 10.0:
        lock = max(lock, 0.6 * g)
    return lock


def sim(m1, MT, s, e, sec, mv, t0, quick):
    """$ result of one trade on ticks (mv = executable profit per tick, sec = server seconds)."""
    stop, best, armed_bar, last_bar = -STOP, -1e9, None, None
    for k in range(len(sec)):
        m = mv[k]
        if sec[k] > t0 + HOLD_S:
            return mv[k - 1]
        if m <= stop + 1e-9:
            return m
        best = max(best, m)
        if quick and sec[k] - t0 >= QUICK_S and best < 1.0 - 1e-9:
            return m
        new = stop
        lk = ladder(best)
        if lk is not None:
            new = max(new, lk)
        if best >= 5.0 - 1e-9:
            new = max(new, 1.0)
            bar = int(sec[k] // 60 * 60) - 60
            if armed_bar is None:
                armed_bar = bar
            elif bar != last_bar and bar > armed_bar:
                last_bar = bar
                i = int(np.searchsorted(MT, bar, side="right"))
                st = sr.m1_exit_step(m1.iloc[max(0, i - 500):i], s, e, e + s * best)
                if st["exit"]:
                    return m
                cand = s * (st["stop"] - e)
                if new < cand < m:
                    new = cand
        if new > stop:
            if m <= new:
                return m
            stop = new
    return mv[-1]


def main():
    m1 = candles()
    MT = m1.time.to_numpy(np.int64)
    O, H, L, C = (m1[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    cross = np.asarray(rules.averages(m1.assign(time=pd.to_datetime(m1.time, unit="s")), 9, 21)[2]).copy()
    cross[:3000] = 0
    when = pd.to_datetime(MT, unit="s")
    entries = []                                                    # (dataset, deciding candle index, side, rule)
    for i in np.flatnonzero(cross):
        if i + 3 >= len(C):
            continue
        ds = next((n for n, (a, b) in PERIODS.items() if pd.Timestamp(a) <= when[i] < pd.Timestamp(b)), None)
        if ds is None:
            continue
        s = int(cross[i])
        entries.append((ds, i, s, "now", i))
        if s * (C[i + 1] - O[i + 1]) > 0:
            entries.append((ds, i, s, "C1", i + 1))
        if (C[i + 1] > H[i]) if s > 0 else (C[i + 1] < L[i]):
            entries.append((ds, i, s, "C2", i + 1))
    x = pd.DataFrame(entries, columns=["ds", "i", "s", "rule", "decide"])
    x["T"] = MT[x.decide] + 60 + DELAY
    x["day"] = pd.to_datetime(x["T"], unit="s").dt.date
    res, t0 = [], time.time()
    days = sorted(x.day.unique())
    for n, day in enumerate(days):
        a = datetime.combine(day, datetime.min.time(), tzinfo=timezone.utc)
        tk = mt5_call(lambda: mt5.copy_ticks_range(SYM, a, a + timedelta(hours=26), mt5.COPY_TICKS_ALL))
        if tk is None or not len(tk):
            continue
        tk = tk[(tk["bid"] > 0) & (tk["ask"] > 0)]
        TMS, BID, ASK = tk["time_msc"].astype(np.int64), tk["bid"].astype(float), tk["ask"].astype(float)
        for r in x[x.day == day].itertuples():
            k0 = int(np.searchsorted(TMS, r.T * 1000))
            k1 = int(np.searchsorted(TMS, (r.T + HOLD_S + 60) * 1000))
            if k0 >= len(TMS) - 2:
                continue
            e = ASK[k0] if r.s > 0 else BID[k0]
            mv = r.s * ((BID if r.s > 0 else ASK)[k0:k1] - e)
            sec = TMS[k0:k1] / 1000.0
            for quick in (True, False):
                res.append(dict(ds=r.ds, rule=r.rule, quick=quick, day=str(day), usd=sim(m1, MT, r.s, e, sec, mv, sec[0], quick)))
        if (n + 1) % 5 == 0:
            print(f"day {n + 1}/{len(days)} ({time.time() - t0:.0f}s), results {len(res)}", flush=True)
    y = pd.DataFrame(res)
    y.to_csv(OUT / "results.csv", index=False)
    lines = ["# MA_M1 on real ticks, 26 Aug - 29 Nov 2026", "", "Plan: research/ma_tick_test/PLAN.md. $ at 0.01 lot, real bid/ask, every cross judged alone.", "",
             "| entry | quick exit | DEV trades | DEV $/trade | DEV total | OOS trades | OOS $/trade | OOS total | win % (all) |", "|---|---|---|---|---|---|---|---|---|"]
    per = lambda rule, q, ds: y[(y.rule == rule) & (y.quick == q) & (y.ds == ds)].usd
    for rule, label in (("now", "at once (today)"), ("C1", "C1 next candle its way"), ("C2", "C2 next candle beyond the signal candle")):
        for q in (True, False):
            dv, oo = per(rule, q, "DEV"), per(rule, q, "OOS")
            al = pd.concat([dv, oo])
            lines.append(f"| {label} | {'on' if q else 'off'} | {len(dv)} | {dv.mean():+.3f} | {dv.sum():+.1f} | {len(oo)} | {oo.mean():+.3f} | {oo.sum():+.1f} | {100 * (al > 0).mean():.1f} |")
    q1 = all(per("now", True, ds).mean() > per("now", False, ds).mean() for ds in PERIODS)
    q2 = all(per("C2", True, ds).mean() > per("now", True, ds).mean() for ds in PERIODS)
    lines += ["", f"## Q1 keep the quick exit: {'YES' if q1 else 'NO'}", f"## Q2 add C2: {'YES' if q2 else 'NO'}"]
    (OUT / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    main()
