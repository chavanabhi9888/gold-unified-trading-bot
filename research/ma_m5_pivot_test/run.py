"""PLAN.md. READ-ONLY. Reuses research/ma_m5_stop_lock (Run, select) with the pivot-side rule on / off."""
import importlib.util, sys, types
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
src = (ROOT / "research" / "ma_m5_stop_lock" / "run.py").read_text(encoding="utf-8")
engine = src.split('\nd = pd.read_parquet(W / "ma_m5_3m_candles.parquet")')[0]          # classes and select only, not its report
M = types.ModuleType("m5lock"); M.__file__ = str(ROOT / "research" / "ma_m5_stop_lock" / "run.py")
exec(compile(engine, M.__file__, "exec"), M.__dict__)
R, W, PER = M.R, M.W, M.PER
OUT = ROOT / "reports" / "ma_m5_pivot_test"
CASES = {"A LIVE (pivot rule on)": dict(M.LIVE, half=10.0), "B NO PIVOT RULE": dict(M.LIVE, half=10.0, pivside=False)}

d = pd.read_parquet(W / "ma_m5_3m_candles.parquet")
res = {}
for pname, (a, b, off) in PER.items():
    R.UTC_OFFSET = off
    t0, t1 = int(pd.Timestamp(a).timestamp()), int(pd.Timestamp(b).timestamp())
    months = sorted({f"{x:%Y-%m}" for x in pd.date_range(pd.Timestamp(a) - pd.Timedelta(days=2), pd.Timestamp(b) + pd.Timedelta(days=3), freq="D") if x <= pd.Timestamp("2026-12-31")})
    tk = pd.concat([pd.read_parquet(W / f"ma_m5_3m_ticks_{m}.parquet") for m in months if (W / f"ma_m5_3m_ticks_{m}.parquet").exists()])
    tk = tk[(tk.time_msc >= (t0 - 3 * 86400) * 1000) & (tk.time_msc <= (t1 + 4 * 86400) * 1000)]
    TT = tk.time_msc.to_numpy() / 1000.0
    paths = {1: (TT, tk.bid.to_numpy(float), tk.ask.to_numpy(float))}; paths[-1] = paths[1]
    dd = d[d.time < t1 + 4 * 86400]
    run = M.Run(pname, R.to_frame(dd), paths, t0, min(t1, int(dd.time.iloc[-1]) + 60))
    for cname, case in CASES.items():
        for slip in R.SLIPS:
            res[(pname, cname, slip)] = M.select(run, case, slip)
    del tk, paths, run

OUT.mkdir(parents=True, exist_ok=True)
L = ["# MA 5m: daily pivot rule on or off, real ticks", "", "Plan: research/ma_m5_pivot_test/PLAN.md (written before any result). Read-only. 0.01 lot, $.", ""]
for slip in R.SLIPS:
    L += [f"## Slippage {slip}", "", "| Case | Period | Trades | Win % | Avg $ | Total $ | Worst day $ | Max drawdown $ |", "|---|---|---|---|---|---|---|---|"]
    for cname in CASES:
        for pname in PER:
            x = R.stats(res[(pname, cname, slip)])
            L.append(f"| {cname} | {pname} | {x['n']} | {x['win']*100:.0f} | {x['avg']:.2f} | {x['total']:.1f} | {x['worst']:.1f} | {x['dd']:.1f} |")
    L.append("")
a = pd.concat([res[(p, "A LIVE (pivot rule on)", 0.12)] for p in PER]); b = pd.concat([res[(p, "B NO PIVOT RULE", 0.12)] for p in PER])
extra = b[~b.tfill.isin(a.tfill)]
L += [f"Trades only B takes (slippage 0.12): {len(extra)}, won {int((extra.pnl > 0).sum())}, total {extra.pnl.sum():.1f}. "
      "(Not exact: taking them can also block or move later trades, one trade at a time.)", ""]
pd.concat([a.assign(case="A"), b.assign(case="B")]).to_csv(OUT / "trades.csv", index=False)
ok = all(R.stats(res[(p, "B NO PIVOT RULE", s)])["total"] > R.stats(res[(p, "A LIVE (pivot rule on)", s)])["total"] for p in PER for s in R.SLIPS)
L += ["## Verdict (rule in PLAN.md)", "", f"- **B NO PIVOT RULE: {'BETTER - beats live in both periods at both slippages' if ok else 'NOT BETTER - keep the pivot rule'}**", "",
      "Limits: daily loss stop, broker minimum stop distance and health checks not simulated; one 3-month window."]
(OUT / "REPORT.md").write_text("\n".join(L) + "\n", encoding="utf-8")
print("\n".join(L))
