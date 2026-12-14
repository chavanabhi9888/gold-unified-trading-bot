"""forward_h4pb: one open trade or several? Rules in PLAN.md. Research only. Writes reports/h4pb_concurrency/."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(r"C:\GOLD_UNIFIED")
sys.path.insert(0, str(ROOT))
from gold_unified.native_shadow import replay  # noqa: E402

RAW = Path.home() / "OneDrive" / "Desktop" / "gold_edge_scanner" / "data" / "raw"
OUT = ROOT / "reports" / "h4pb_concurrency"
PERIODS = [("2014-2017", "2014", "2017"), ("2018-2022", "2018", "2022"), ("2023-2026", "2023", "2026")]


def signals():
    with tempfile.TemporaryDirectory(dir=str(ROOT / "work")) as td:
        out = Path(td) / "o.json"
        r = subprocess.run([sys.executable, "-I", str(ROOT / "adapters" / "h4pb_adapter.py"), "history", "--raw", str(RAW), "--out", str(out)], capture_output=True, text=True, timeout=3600)
        if r.returncode != 0:
            raise SystemExit(r.stderr[-600:])
        return json.loads(out.read_text(encoding="utf-8"))["candidates"]


def settle(cands, h4):
    pos = {t: i for i, t in enumerate(h4.time)}
    rows = []
    for c in cands:
        i = pos[pd.Timestamp(c["bar_time"])]
        x = replay("forward_h4pb_native", int(c["side"]), c["bar_time"], None, c["sl_dist"], h4.iloc[: i + 40])
        if x.state == "closed":
            rows.append(dict(signal_time=pd.Timestamp(c["bar_time"]), side=int(c["side"]), entry_time=pd.Timestamp(x.entry_time), exit_time=pd.Timestamp(x.exit_time), fill=x.entry_fill,
                             d0=float(c["sl_dist"]), r=x.r_net, rule=x.rule, bars=x.bars_held))
    return pd.DataFrame(rows).sort_values("signal_time").reset_index(drop=True)


def one_at_a_time(df):
    keep, free = [], pd.Timestamp.min
    for r in df.itertuples():
        if r.entry_time >= free:
            keep.append(r.Index)
            free = r.exit_time
    return df.loc[keep]


def curve(df, h4):
    """Open + closed result at every H4 close, in R and in dollars at 0.01 lot."""
    close, pos = h4.close.to_numpy(), {t: i for i, t in enumerate(h4.time)}
    step_r, step_usd, open_n = np.zeros((3, len(h4)))
    for t in df.itertuples():
        i = pos[t.entry_time]
        last = i + int(t.bars) - 1
        marks = t.side * (close[i:last + 1] - t.fill) / t.d0
        marks[-1] = t.r
        delta = np.diff(marks, prepend=0.0)
        step_r[i:last + 1] += delta
        step_usd[i:last + 1] += delta * t.d0
        open_n[i:last + 1] += 1
    return pd.DataFrame(dict(r=step_r.cumsum(), usd=step_usd.cumsum(), open=open_n), index=pd.DatetimeIndex(h4.time))


def worst_window(s, span):
    """Largest fall between a value and any later value no more than `span` later."""
    return float((s - s.rolling(span, closed="both").max()).min())


def drawdown(s):
    return float((np.maximum.accumulate(np.maximum(s.to_numpy(), 0.0)) - s.to_numpy()).max())


def streak(df):
    best = run = 0
    for r in df.sort_values(["exit_time", "signal_time"]).r:
        run = run + 1 if r < 0 else 0
        best = max(best, run)
    return best


def stats(df, h4):
    c = curve(df, h4)
    dd, total = drawdown(c.r), float(df.r.sum())
    return {"trades": len(df), "win %": round(100 * (df.r > 0).mean(), 1), "average R": round(df.r.mean(), 3), "total R": round(total, 1), "largest drawdown R": round(dd, 1),
            "total R per R of drawdown": round(total / dd, 2), "longest losing streak": streak(df), "most open at once": int(c.open.max()),
            "worst 24 hours R": round(worst_window(c.r, pd.Timedelta(hours=24)), 1), "worst 7 days R": round(worst_window(c.r, pd.Timedelta(days=7)), 1),
            "total $ (0.01 lot)": round(float((df.r * df.d0).sum())), "largest drawdown $": round(drawdown(c.usd))}


def month_bootstrap(df, n=10000):
    rng = np.random.default_rng(20261127)
    g = df.groupby(df.signal_time.dt.to_period("M")).r.agg(["sum", "size"]).to_numpy()
    pick = rng.integers(0, len(g), (n, len(g)))
    means = g[:, 0][pick].sum(1) / g[:, 1][pick].sum(1)
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def table(d):
    cols = list(d)
    keys = list(d[cols[0]])
    return ["| Measure | " + " | ".join(cols) + " |", "|---" * (len(cols) + 1) + "|"] + [f"| {k} | " + " | ".join(str(d[c][k]) for c in cols) + " |" for k in keys]


def main():
    h4 = pd.read_csv(RAW / "H4.csv.gz", parse_dates=["time"]).sort_values("time").reset_index(drop=True)
    cands = signals()
    OUT.mkdir(parents=True, exist_ok=True)
    L = ["# forward_h4pb: one open trade or several?", "", "Plan and decision rule: `research/h4pb_concurrency/PLAN.md`.", ""]
    for label, frame in (("Primary: recorded spread", h4), ("Stress: fixed $0.55 spread", h4.assign(spread=55))):
        every = settle(cands, frame)
        if label.startswith("Primary"):
            ref = pd.read_csv(ROOT / "tests" / "data" / "h4pb_frozen_outcomes.csv", parse_dates=["bar_time"])
            m = every.merge(ref[["bar_time", "R"]], left_on="signal_time", right_on="bar_time")
            check = f"Check against the frozen engine's saved results: {len(m)} trades matched, largest difference {np.abs(m.r - m.R).max():.1e} R. Data: {h4.time.iloc[0]:%d %b %Y} to {h4.time.iloc[-1]:%d %b %Y}, {len(cands)} signals, {len(every)} finished."
            L += [check, ""]
            assert len(m) >= 970 and np.abs(m.r - m.R).max() < 1e-9
        one = one_at_a_time(every)
        extra = every.drop(one.index)
        res = {"Several": stats(every, frame), "One": stats(one, frame)}
        L += [f"## {label}", ""] + table(res) + [""]
        lo, hi = month_bootstrap(extra)
        for name, d in (("Several", every), ("One", one), ("Extra trades only", extra)):
            a, b = month_bootstrap(d)
            L.append(f"- {name}: {len(d)} trades, average {d.r.mean():+.3f}R, 95% range {a:+.3f} to {b:+.3f}.")
        L.append("")
        per = {}
        for p, a, b in PERIODS:
            for name, d in (("Several", every), ("One", one)):
                x = d[(d.signal_time.dt.year >= int(a)) & (d.signal_time.dt.year <= int(b))]
                s = stats(x, frame)
                per[f"{p} {name}"] = {k: s[k] for k in ("trades", "average R", "total R", "largest drawdown R", "total R per R of drawdown")}
        L += ["### By period", ""] + table(per) + [""]
        if label.startswith("Primary"):
            s_ratio, o_ratio = res["Several"]["total R per R of drawdown"], res["One"]["total R per R of drawdown"]
            if extra.r.mean() > 0 and lo > 0 and s_ratio >= o_ratio:
                verdict = "SEVERAL ADDS VALUE"
            elif o_ratio >= s_ratio:
                verdict = "ONE IS PREFERRED"
            else:
                verdict = "NO CLEAR WINNER"
            every.assign(taken_by_one=every.index.isin(one.index)).to_csv(OUT / "trades.csv", index=False)
    L += [f"## Verdict under the pre-written rule: {verdict}", ""]
    (OUT / "REPORT.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
