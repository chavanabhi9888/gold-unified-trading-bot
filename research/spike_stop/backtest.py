"""Spike stop test (PLAN.md). Research only. Writes reports/spike_stop/REPORT.md."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(r"C:\GOLD_UNIFIED")
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research" / "h4pb_concurrency"))
from compare import RAW, month_bootstrap, signals, table  # noqa: E402
from gold_unified.native_shadow import _spread_eff  # noqa: E402

ARMS = ("Keep", "A behind spike", "B half distance", "C close")
THRESHOLDS = (2.5, 2.0, 3.0)


def prepare(m5):
    o, h, l, c = (m5[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    avg = pd.Series(h - l).rolling(20).mean().shift(1).to_numpy()
    with np.errstate(invalid="ignore", divide="ignore"):
        ratio = (h - l) / avg
    return dict(t=m5.time.to_numpy(), o=o, h=h, l=l, c=c, ratio=np.nan_to_num(ratio), up=c > o, down=c < o, spread=_spread_eff(m5, 0.01).to_numpy(float))


def simulate(M, i0, i1, d, dist, arm, k):
    """One trade on M5 candles i0 (entry candle) .. i1-1. Returns (R, exit index, rule, number of stop actions)."""
    fill = M["o"][i0] + d * M["spread"][i0]
    sl, tp = fill - d * dist, fill + d * 3 * dist
    against = M["down"] if d > 0 else M["up"]
    close_next, moved, check_open = False, 0, False
    for i in range(i0, i1):
        o, h, l, c = M["o"][i], M["h"][i], M["l"][i], M["c"][i]
        if close_next:
            return d * (o - fill) / dist, i, "spike close", moved
        if (i > i0 or check_open) and d * (o - sl) <= 0:                                   # gap through the stop (or already past a new one): filled at the open
            return d * (o - fill) / dist, i, "stop", moved
        if (l <= sl) if d > 0 else (h >= sl):
            return d * (sl - fill) / dist, i, "stop", moved
        if (h >= tp) if d > 0 else (l <= tp):
            return 3.0, i, "target", moved
        if arm != "Keep" and against[i] and M["ratio"][i] >= k:
            if arm == "C close":
                close_next, moved = True, moved + 1
            else:
                new = (l if d > 0 else h) if arm == "A behind spike" else (c + sl) / 2
                if d * (new - sl) > 0:
                    sl, moved = new, moved + 1
    return d * (M["c"][i1 - 1] - fill) / dist, i1 - 1, "time", moved


def drawdown(r):
    eq = np.concatenate([[0.0], np.cumsum(r)])
    return float((np.maximum.accumulate(eq) - eq).max())


def main():
    h4 = pd.read_csv(RAW / "H4.csv.gz", parse_dates=["time"]).sort_values("time").reset_index(drop=True)
    m5 = pd.read_csv(RAW / "M5.csv.gz", parse_dates=["time"]).sort_values("time").reset_index(drop=True)
    M = prepare(m5)
    pos = {t: i for i, t in enumerate(h4.time)}
    jobs, skipped = [], 0
    for c in signals():
        i = pos[pd.Timestamp(c["bar_time"])]
        if i + 30 >= len(h4):
            skipped += 1
            continue
        entry, end = h4.time.iloc[i + 1], h4.time.iloc[i + 30] + pd.Timedelta(hours=4)
        i0, i1 = np.searchsorted(M["t"], np.datetime64(entry)), np.searchsorted(M["t"], np.datetime64(end))
        if i0 >= len(M["t"]) or pd.Timestamp(M["t"][i0]) - entry > pd.Timedelta(minutes=15) or i1 - i0 < 100:
            skipped += 1
            continue
        jobs.append((pd.Timestamp(c["bar_time"]), int(i0), int(i1), int(c["side"]), float(c["sl_dist"])))
    spikes = (M["ratio"] >= 2.5).sum()
    days = pd.Series(M["t"]).dt.normalize().nunique()
    L = ["# Tighten the stop on a 5-minute spike? (forward_h4pb)", "", "Plan and decision rule: `research/spike_stop/PLAN.md`.", "",
         f"{len(jobs)} trades followed on M5 ({skipped} signals skipped: unfinished or no M5 data). Spikes of 2.5x or more (either direction): {spikes / days:.1f} per trading day on average.", ""]
    verdicts = {}
    for k in THRESHOLDS:
        res = {a: [simulate(M, i0, i1, d, dist, a, k) for _, i0, i1, d, dist in jobs] for a in ARMS}
        keep = np.array([x[0] for x in res["Keep"]])
        cols = {}
        notes = []
        for a in ARMS:
            r = np.array([x[0] for x in res[a]])
            order = np.argsort([x[1] for x in res[a]], kind="stable")
            winners = np.array([x[2] == "target" for x in res["Keep"]])
            cols[a] = {"average R": round(r.mean(), 3), "total R": round(r.sum(), 1), "profitable %": round(100 * (r > 0).mean(), 1), "average losing trade R": round(r[r < 0].mean(), 2),
                       "largest drawdown R (closed trades)": round(drawdown(r[order]), 1), "trades with a spike action": int(sum(x[3] > 0 for x in res[a])),
                       "trades better than Keep": int((r > keep + 1e-9).sum()), "trades worse than Keep": int((r < keep - 1e-9).sum()),
                       "3R winners reached": int(sum(x[2] == "target" for x in res[a])), "of Keep's winners, lost": int(sum(w and x[2] != "target" for w, x in zip(winners, res[a])))}
            if a != "Keep":
                diff = pd.DataFrame(dict(signal_time=[j[0] for j in jobs], r=r - keep))
                lo, hi = month_bootstrap(diff)
                notes.append(f"- {a}: average difference from Keep {diff.r.mean():+.3f}R per trade, 95% range {lo:+.3f} to {hi:+.3f}.")
                if k == 2.5:
                    verdicts[a] = diff.r.mean() > 0 and lo > 0
        L += [f"## Spike = {k}x" + ("  (primary)" if k == 2.5 else "  (information only)"), ""] + table(cols) + [""] + notes + [""]
        if k == 2.5:
            per = {}
            for p, a0, a1 in (("2014-2017", 2014, 2017), ("2018-2022", 2018, 2022), ("2023-2026", 2023, 2026)):
                m = np.array([a0 <= j[0].year <= a1 for j in jobs])
                per[p] = {a: round(float(np.array([x[0] for x in res[a]])[m].sum()), 1) for a in ARMS}
            L += ["### Total R by period (2.5x)", ""] + table(per) + [""]
    good = [a for a, v in verdicts.items() if v]
    L += ["## Verdict under the pre-written rule: " + (", ".join(good) + " supported" if good else "NO spike rule is supported"), ""]
    out = ROOT / "reports" / "spike_stop"
    out.mkdir(parents=True, exist_ok=True)
    (out / "REPORT.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
