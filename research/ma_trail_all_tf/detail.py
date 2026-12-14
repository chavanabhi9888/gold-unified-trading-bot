"""Robustness of the choices that passed PLAN.md (descriptive, 2015-2022)."""
import numpy as np
import pandas as pd

import run as R

PICKS = [("M15", (4.0, 0.0, ("be", 0.5))), ("M30", (1.5, 0.0, ("be", 0.5))), ("M30", (2.0, 0.0, ("be", 0.5))), ("H4", (3.0, 0.0, ("be", 1.0)))]
SWAP = {1: -0.695, -1: 0.15}                                                           # $ per night per 0.01 lot, from the broker today


def main():
    m1 = R.load()
    R.init()
    lines = ["", "## Robustness of the passing choices", "",
             "| tf, stop ATR | trades | per year | win % | $ per trade | after swap | 95% range (after swap) | total | total without 10 best | BUY $ | SELL $ | worst fall | losses in a row | held (days, median) |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    rng = np.random.default_rng(1)
    for tf, g in PICKS:
        x = R.A[tf]
        R.KEEP = []
        R.run((tf, g))
        rows = R.KEEP
        times = m1.time if tf == "M1" else pd.Series(sorted(m1.time.dt.floor(f"{R.TFS[tf]}min").unique()))
        start = times.iloc[[i + 1 for i, k, r, s in rows]].reset_index(drop=True)
        end = times.iloc[[k for i, k, r, s in rows]].reset_index(drop=True)
        usd = np.array([r for i, k, r, s in rows]) * x["today_atr"]
        side = np.array([s for i, k, r, s in rows])
        nights = np.maximum((end.dt.normalize() - start.dt.normalize()).dt.days.to_numpy(), 0)    # calendar nights, close to the triple-swap rule
        net = usd + nights * np.where(side > 0, SWAP[1], SWAP[-1])
        boot = [rng.choice(net, len(net)).mean() for _ in range(4000)]
        curve = np.cumsum(net)
        streak = run = 0
        for v in net:
            run = run + 1 if v <= 0 else 0
            streak = max(streak, run)
        lines.append(f"| {tf}, {g[0]:g} | {len(net)} | {len(net) / 8:.0f} | {100 * (net > 0).mean():.0f} | {usd.mean():+.2f} | {net.mean():+.2f} | {np.percentile(boot, 2.5):+.2f} to {np.percentile(boot, 97.5):+.2f} | "
                     f"{net.sum():+.0f} | {net.sum() - np.sort(net)[-10:].sum():+.0f} | {net[side > 0].mean():+.2f} | {net[side < 0].mean():+.2f} | {(curve - np.maximum.accumulate(np.maximum(curve, 0))).min():.0f} | {streak} | {np.median((end - start).dt.total_seconds()) / 86400:.2f} |")
        years = pd.Series(net).groupby(start.dt.year).sum().round().astype(int).to_dict()
        lines_year = f"{tf} {g[0]:g} ATR by year: {years}"
        print(lines_year)
    with open(R.OUT / "REPORT.md", "a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
