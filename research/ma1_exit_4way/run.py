"""MA 1m four exits on real ticks (PLAN.md). Research only, no MT5. Writes reports/ma1_exit_4way/REPORT.md."""
import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT)]
OUT = ROOT / "reports" / "ma1_exit_4way"
STOP, QUICK_S, HOLD_S = 6.0, 90.0, 3600.0
LADDER = ((3.0, 0.3), (5.0, 1.5), (7.0, 3.5), (10.0, 6.0))


def ladder(g):
    lock = None
    for level, stop in LADDER:
        if g >= level - 1e-9:
            lock = stop
    if lock is not None and g > 10.0:
        lock = max(lock, 0.6 * g)
    return lock


def run_exit(v, sec, mv):
    """$ and how, for version v on executable profit path mv (from the entry tick)."""
    t0, stop, best = sec[0], -STOP, -1e9
    for k in range(len(sec)):
        m = mv[k]
        if sec[k] - t0 > HOLD_S:
            return mv[k - 1], "60 min"
        if m <= stop + 1e-9:
            return m, ("stop -6" if stop <= -STOP + 1e-9 else "profit lock")
        best = max(best, m)
        if v == "A" and sec[k] - t0 >= QUICK_S and best < 1.0 - 1e-9:
            return m, "quick exit"
        if v == "D" and m >= 5.0 - 1e-9:
            return m, "target +5"
        if v == "C":
            lk = ladder(best)
            if lk is not None and lk > stop:
                stop = lk
                if m <= stop + 1e-9:
                    return m, "profit lock"
    return mv[-1], "data end"


def main():
    x = pd.read_csv(ROOT / "reports" / "ma_any_of_three" / "ticks.csv")
    x = x[x.A.astype(bool)].copy()
    parts = [pd.read_parquet(ROOT / "work" / f"ma_m5_3m_ticks_2026-{m}.parquet") for m in ("09", "10", "11", "12")]
    tk = pd.concat(parts).drop_duplicates("time_msc").sort_values("time_msc")
    tk = tk[(tk.bid > 0) & (tk.ask > 0)]
    TMS, BID, ASK = tk.time_msc.to_numpy(np.int64), tk.bid.to_numpy(float), tk.ask.to_numpy(float)
    x = x[(x.t0 * 1000 >= TMS[0]) & ((x.t0 + HOLD_S) * 1000 <= TMS[-1])].sort_values("t0")
    # reference A2: the bot before the freeze (research/ma_tick_test sim)
    spec = importlib.util.spec_from_file_location("mtt", ROOT / "research" / "ma_tick_test" / "run.py")
    mtt = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mtt)
    m1 = pd.read_parquet(ROOT / "work" / "ma_range2h_tick_m1.parquet")
    MT = m1.time.to_numpy(np.int64)
    rows = []
    for r in x.itertuples():
        k0 = int(np.searchsorted(TMS, r.t0 * 1000))
        k1 = int(np.searchsorted(TMS, (r.t0 + HOLD_S + 60) * 1000))
        if k0 >= len(TMS) - 2 or TMS[k0] - r.t0 * 1000 > 120_000:          # no tick within 2 minutes: skip (gap)
            continue
        e = ASK[k0] if r.s > 0 else BID[k0]
        mv = r.s * ((BID if r.s > 0 else ASK)[k0:k1] - e)
        sec = TMS[k0:k1] / 1000.0
        row = dict(ds=r.ds, t0=r.t0, s=r.s, best60=float(mv[sec - sec[0] <= HOLD_S].max()))
        for v in ("A", "B", "C", "D"):
            row[v], row[v + "_how"] = run_exit(v, sec, mv)
        row["A2"] = mtt.sim(m1, MT, r.s, e, sec, mv, sec[0], True)
        rows.append(row)
    y = pd.DataFrame(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    y.to_csv(OUT / "trades.csv", index=False)
    names = {"A": "A. Live now: quick exit, stop -6, nothing else", "B": "B. No quick exit, stop -6, close at 60 min (owner)",
             "C": "C. B + profit ladder", "D": "D. B + take profit at +5", "A2": "A2. Before the freeze: quick exit + ladder + EMA exit (reference)"}
    dd = lambda p: float((np.maximum.accumulate(np.concatenate([[0], np.cumsum(p)]))[1:] - np.cumsum(p)).max())
    L = ["# MA 1m: four exits on real ticks", "", "Plan and pass rule: research/ma1_exit_4way/PLAN.md (written before this run). Live ADX rule entries only; real bid/ask; 0.01 lot.", "",
         f"Trades: {len(y)} (DEV 1 Sep - 10 Oct: {int((y.ds == 'DEV').sum())}, OOS 11 Oct - 29 Nov: {int((y.ds == 'OOS').sum())}). "
         f"Share of trades that were +$5 or better at some point within 60 min: {100 * (y.best60 >= 5).mean():.0f}%; +$10 or better: {100 * (y.best60 >= 10).mean():.0f}%.", "",
         "| Exit | DEV total $ | OOS total $ | All $ | $ per trade | Win % | Worst trade $ | Max drawdown $ |", "|---|---|---|---|---|---|---|---|"]
    for v in ("A", "B", "C", "D", "A2"):
        d_, o_ = y[y.ds == "DEV"][v], y[y.ds == "OOS"][v]
        L.append(f"| {names[v]} | {d_.sum():+.1f} | {o_.sum():+.1f} | {y[v].sum():+.1f} | {y[v].mean():+.3f} | {100 * (y[v] > 0).mean():.0f} | {y[v].min():.2f} | {dd(y[v].to_numpy()):.1f} |")
    L += ["", "## How trades ended", ""]
    for v in ("A", "B", "C", "D"):
        g = y.groupby(v + "_how")[v].agg(["count", "sum"])
        L.append(f"- {v}: " + ", ".join(f"{k} {int(c)} ({s:+.1f})" for k, (c, s) in g.iterrows()))
    L += ["", "## Verdict (rule in PLAN.md)", ""]
    win = []
    for v in ("B", "C", "D"):
        ok = all(y[y.ds == ds][v].sum() > y[y.ds == ds]["A"].sum() for ds in ("DEV", "OOS"))
        if ok:
            win.append((y[v].sum(), v))
        L.append(f"- {names[v]}: {'BEATS A in both halves' if ok else 'does NOT beat A in both halves'}")
    L.append(f"- **Result: {names[max(win)[1]] + ' is the best' if win else 'keep A (none beats it in both halves)'}**")
    (OUT / "REPORT.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
