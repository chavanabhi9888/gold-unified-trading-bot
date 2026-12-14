"""Owner's entry checks on LIQ_M5 (PLAN.md). Research only. Writes reports/liquidity_entry_check/REPORT.md."""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("lb", ROOT / "research" / "liquidity_breaks" / "run.py")
lb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(lb)
ls = lb.ls
OUT = ROOT / "reports" / "liquidity_entry_check" / "REPORT.md"


def levels(d):
    """Per day: resistance / support candidates from earlier days only."""
    day = d.groupby("day").agg(H=("high", "max"), L=("low", "min"), C=("close", "last"))
    H, L, C = day.H.to_numpy(), day.L.to_numpy(), day.C.to_numpy()
    out = {}
    for n in range(1, len(day)):
        h, l, p = H[n - 1], L[n - 1], (H[n - 1] + L[n - 1] + C[n - 1]) / 3
        piv = [2 * p - l, p + (h - l), h + 2 * (p - l), 2 * p - h, p - (h - l), l - 2 * (h - p)]
        out[day.index[n]] = piv + list(H[max(0, n - 5):n]) + list(L[max(0, n - 5):n])
    return out


def trade(d, m15=False, follow=0, resist=False):
    O, C, day = d.open.to_numpy(), d.close.to_numpy(), d.day.to_numpy()
    closes15 = (d.time.dt.minute % 15 == 10).to_numpy()
    lv = levels(d)
    rows, seen, busy = [], set(), -1
    for i in np.flatnonzero(d.ok.to_numpy()):
        if m15 and not closes15[i]:
            continue
        for s, name in ((1, "PDH"), (-1, "PDL")):
            key = (day[i], s)
            if key in seen:
                continue
            lvl, atrd, do = d[name].iat[i], d.ATRD.iat[i], d.DO.iat[i]
            if np.isnan(lvl) or np.isnan(atrd) or s * (do - lvl) >= 0 or s * (C[i] - lvl) <= 0:
                continue
            seen.add(key)
            j = i + 1 + follow
            if j >= len(d) or day[j] != day[i] or j - 1 < busy:
                continue
            if any(s * (C[k] - O[k]) <= 0 or s * (C[k] - lvl) <= 0 for k in range(i + 1, j)):
                continue
            stop = lvl - s * 0.25 * atrd
            if s * (O[j] - stop) > 0.75 * atrd:
                continue
            fill = O[j] + s * ls.SLIP + (ls.SPREAD if s > 0 else 0.0)
            tp = fill + s * 1.5 * s * (fill - stop)
            if resist and any(s * (x - fill) > 0 and s * (tp - x) > 0 for x in lv.get(pd.Timestamp(day[i]), [])):
                continue
            res = ls.simulate(d, j, s, stop, [(tp, 1.0)])
            if res is None:
                continue
            res.update(bar=d.time.iat[i], side=s)
            rows.append(res)
            busy = lb.exit_index(d, j, s, stop, tp)
    return pd.DataFrame(rows)


RUNS = [("Live rule (5m close)", {}), ("A: 15m close", dict(m15=True)), ("A+B: + next 5m candle agrees", dict(m15=True, follow=1)),
        ("A+B2: + next two agree", dict(m15=True, follow=2)), ("C: resistance check only", dict(resist=True)),
        ("A+B+C: your full idea", dict(m15=True, follow=1, resist=True))]


def main():
    import learn
    news = set()
    m1 = learn.load()
    m1 = m1[(m1.time >= "2014-11-01") & (m1.time < "2023-01-01")]
    h5 = lb.prep(ls.bars(m1, "5min"), news)
    r5 = lb.prep(pd.read_parquet(ROOT / "work" / "h4b_rt_m5.parquet"), news)
    start = r5.time.iloc[0] + pd.Timedelta(days=3)
    L = ["# LIQ_M5: your three entry checks", "", "Rules: research/liquidity_entry_check/PLAN.md (written before the run). 0.01 lot, costs included.", "",
         "| Version | Period | Trades | Win % | Net $ | $ per trade |", "|---|---|---|---|---|---|"]
    for name, kw in RUNS:
        h, r = trade(h5, **kw), trade(r5, **kw)
        for per, x in (("2015-19", h[(h.bar >= "2015-01-01") & (h.bar < "2020-01-01")]), ("2020-22", h[h.bar >= "2020-01-01"]), ("Jul-Dec 2026", r[r.bar >= start])):
            L.append(f"| {name} | {per} | {len(x)} | {100 * (x.pnl > 0).mean():.0f} | {x.pnl.sum():+.0f} | {x.pnl.mean():+.2f} |")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
