"""MA_S1 quick exit on/off on real ticks (PLAN.md). Research only, no MT5. Writes reports/s1_quick_exit/REPORT.md."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports" / "s1_quick_exit"
STOP, TARGET, QUICK_S, HOLD_S = 2.5, 4.0, 42.0, 3600.0


def run_exit(v, sec, mv):
    t0, best = sec[0], -1e9
    for k in range(len(sec)):
        m = mv[k]
        if sec[k] - t0 > HOLD_S:
            return mv[k - 1], "60 min"
        if m <= -STOP + 1e-9:
            return m, "stop -2.5"
        if m >= TARGET - 1e-9:
            return m, "target +4"
        best = max(best, m)
        if v == "A" and sec[k] - t0 >= QUICK_S and best < 1.0 - 1e-9:
            return m, "quick exit"
    return mv[-1], "data end"


def main():
    x = pd.read_csv(ROOT / "reports" / "ma_any_of_three" / "ticks.csv")
    x = x[x.A.astype(bool)].copy()
    tk = pd.concat([pd.read_parquet(ROOT / "work" / f"ma_m5_3m_ticks_2026-{m}.parquet") for m in ("09", "10", "11", "12")])
    tk = tk.drop_duplicates("time_msc").sort_values("time_msc")
    tk = tk[(tk.bid > 0) & (tk.ask > 0)]
    TMS, BID, ASK = tk.time_msc.to_numpy(np.int64), tk.bid.to_numpy(float), tk.ask.to_numpy(float)
    x = x[(x.t0 * 1000 >= TMS[0]) & ((x.t0 + HOLD_S) * 1000 <= TMS[-1])].sort_values("t0")
    rows = []
    for r in x.itertuples():
        k0 = int(np.searchsorted(TMS, r.t0 * 1000))
        k1 = int(np.searchsorted(TMS, (r.t0 + HOLD_S + 60) * 1000))
        if k0 >= len(TMS) - 2 or TMS[k0] - r.t0 * 1000 > 120_000:
            continue
        e = ASK[k0] if r.s > 0 else BID[k0]
        mv = r.s * ((BID if r.s > 0 else ASK)[k0:k1] - e)
        sec = TMS[k0:k1] / 1000.0
        row = dict(ds=r.ds, t0=r.t0, s=r.s)
        for v in ("A", "B"):
            row[v], row[v + "_how"] = run_exit(v, sec, mv)
        rows.append(row)
    y = pd.DataFrame(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    y.to_csv(OUT / "trades.csv", index=False)
    names = {"A": "A. Live now: quick exit 42 s, stop -2.5, target +4, 60 min", "B": "B. No quick exit, stop -2.5, target +4, 60 min"}
    dd = lambda p: float((np.maximum.accumulate(np.concatenate([[0], np.cumsum(p)]))[1:] - np.cumsum(p)).max())
    L = ["# MA scalp 1m: quick exit on or off, real ticks", "", "Plan and pass rule: research/s1_quick_exit/PLAN.md (written before this run). 0.01 lot, real bid/ask.", "",
         f"Trades: {len(y)} (DEV: {int((y.ds == 'DEV').sum())}, OOS: {int((y.ds == 'OOS').sum())})", "",
         "| Version | DEV $ | OOS $ | All $ | $ per trade | Win % | Worst $ | Max drawdown $ |", "|---|---|---|---|---|---|---|---|"]
    for v in ("A", "B"):
        d_, o_ = y[y.ds == "DEV"][v], y[y.ds == "OOS"][v]
        L.append(f"| {names[v]} | {d_.sum():+.1f} | {o_.sum():+.1f} | {y[v].sum():+.1f} | {y[v].mean():+.3f} | {100 * (y[v] > 0).mean():.0f} | {y[v].min():.2f} | {dd(y[v].to_numpy()):.1f} |")
    L += ["", "## How trades ended", ""]
    for v in ("A", "B"):
        g = y.groupby(v + "_how")[v].agg(["count", "sum"])
        L.append(f"- {v}: " + ", ".join(f"{k} {int(c)} ({s:+.1f})" for k, (c, s) in g.iterrows()))
    q = y[y.A_how == "quick exit"]
    L += ["", f"The {len(q)} trades the quick exit closed: {q.A.sum():+.1f} with it, {q.B.sum():+.1f} without it "
          f"(without: target +4 {int((q.B_how == 'target +4').sum())}, stop {int((q.B_how == 'stop -2.5').sum())}, 60 min {int((q.B_how == '60 min').sum())})."]
    ok = all(y[y.ds == ds].B.sum() > y[y.ds == ds].A.sum() for ds in ("DEV", "OOS"))
    L += ["", "## Verdict (rule in PLAN.md)", "", f"- **{'B BEATS A in both halves' if ok else 'B does NOT beat A in both halves: keep the quick exit'}**"]
    (OUT / "REPORT.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
