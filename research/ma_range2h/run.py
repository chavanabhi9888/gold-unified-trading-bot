"""2-hour range check on top of ADX for MA 1m (PLAN.md). Research only. Writes reports/ma_range2h/REPORT.md."""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "reports" / "ma_any_of_three"
OUT = ROOT / "reports" / "ma_range2h" / "REPORT.md"
CACHE = ROOT / "work" / "ma_range2h_tick_m1.parquet"


def mod(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def range_pct(high, low, close):
    hi = pd.Series(high).rolling(120).max().to_numpy()
    lo = pd.Series(low).rolling(120).min().to_numpy()
    return 100 * (hi - lo) / np.asarray(close)


def tick_part():
    T = mod("tick_test", ROOT / "research" / "ma_tick_test" / "run.py")
    if CACHE.exists():
        m1 = pd.read_parquet(CACHE)
    else:
        m1 = T.candles()
        m1.to_parquet(CACHE)
    rp = pd.Series(range_pct(m1.high, m1.low, m1.close), index=m1.time.to_numpy(np.int64))
    x = pd.read_csv(SRC / "ticks.csv")
    x["rng"] = rp.reindex(x.t0 - 60 - T.DELAY).to_numpy()
    return x


def history_part():
    base = mod("ma_sideways_run", ROOT / "research" / "ma_sideways" / "run.py")
    d = base.load()
    rp = pd.Series(range_pct(d.high.to_numpy(), d.low.to_numpy(), d.close.to_numpy()), index=pd.to_datetime(d.time).to_numpy())
    x = pd.read_csv(SRC / "history.csv", parse_dates=["time"])
    x["rng"] = rp.reindex(x.time.to_numpy()).to_numpy()
    x["ds"] = np.where(x.time.dt.year <= 2019, "2015-19", "2020-22")
    return x[x.time < "2023-01-01"]


def main():
    tk, hs = tick_part(), history_part()
    print("missing range:", int(tk.rng.isna().sum()), "of", len(tk), "|", int(hs.rng.isna().sum()), "of", len(hs), flush=True)
    data = {"ticks DEV": tk[tk.ds == "DEV"], "ticks OOS": tk[tk.ds == "OOS"], "2015-19": hs[hs.ds == "2015-19"], "2020-22": hs[hs.ds == "2020-22"]}
    rules = {"ALL every crossover": lambda x: np.ones(len(x), bool), "A ADX15 >= 25 (live)": lambda x: x.A.to_numpy(bool),
             "A+R30 range >= 0.30%": lambda x: x.A.to_numpy(bool) & (x.rng.to_numpy() >= 0.30), "A+R40 range >= 0.40%": lambda x: x.A.to_numpy(bool) & (x.rng.to_numpy() >= 0.40)}
    res = {r: {c: (x.usd[f(x)].mean(), x.usd[f(x)].sum(), int(f(x).sum())) for c, x in data.items()} for r, f in rules.items()}
    cols = list(data)
    L = ["# MA 1m: 2-hour range check on top of ADX", "", "Plan and pass rule: research/ma_range2h/PLAN.md (written before this run). Same trades and exits as research/ma_any_of_three.", "",
         "## $ per trade", "", "| Rule | " + " | ".join(cols) + " |", "|---|" + "---|" * len(cols)]
    for r in rules:
        L.append(f"| {r} | " + " | ".join(f"{res[r][c][0]:+.2f}" for c in cols) + " |")
    L += ["", "## Total $ (trades)", "", "| Rule | " + " | ".join(cols) + " |", "|---|" + "---|" * len(cols)]
    for r in rules:
        L.append(f"| {r} | " + " | ".join(f"{res[r][c][1]:+.0f} ({res[r][c][2]})" for c in cols) + " |")
    base = "A ADX15 >= 25 (live)"
    L += ["", "## Verdict", ""]
    win = []
    for r in ("A+R30 range >= 0.30%", "A+R40 range >= 0.40%"):
        per = all(res[r][c][0] > res[base][c][0] for c in cols)
        tot = sum(res[r][c][1] >= res[base][c][1] for c in cols)
        ok = per and tot >= 3
        if ok:
            win.append((np.mean([res[r][c][0] for c in cols]), r))
        L.append(f"- {r}: $ per trade better than A in {sum(res[r][c][0] > res[base][c][0] for c in cols)} of 4 columns, total not lower in {tot} of 4 -> {'HELPS' if ok else 'NOT BETTER'}.")
    L.append(f"- **Result: {max(win)[1] + ' HELPS' if win else 'NOT BETTER'}.**")
    shown = tk.assign(t=pd.to_datetime(tk.t0, unit="s"))
    L += ["", f"Share of tick-period crossovers with a 2-hour range under 0.30%: {(tk.rng < 0.30).mean() * 100:.0f}%; under 0.40%: {(tk.rng < 0.40).mean() * 100:.0f}%. "
          f"In 2015-22: {(hs.rng < 0.30).mean() * 100:.0f}% and {(hs.rng < 0.40).mean() * 100:.0f}%."]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
