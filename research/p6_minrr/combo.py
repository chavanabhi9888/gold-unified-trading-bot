"""PLAN.md addendum 2. Research only, 2015-2022."""
import pandas as pd

from run import OUT, P, blocked


def late(s):
    return abs(s["entry"] - s["level"]) > 0.5 * s["risk"]


def main():
    mods = P.setup()
    config, strategy, cv, mt5_data, bt = mods["config"], mods["strategy"], mods["compare_versions"], mods["mt5_data"], mods["backtest"]
    store = {tf: d[d.time < "2023-01-01"].reset_index(drop=True) for tf, d in P.load_store().items()}
    mt5_data.get_candles = lambda symbol, tf, count: (store[tf][store[tf].time >= "2014-07-01"] if tf == "M15" else store[tf]).reset_index(drop=True)
    candles = mt5_data.load_candles_until("GOLD", store["M15"].time.iat[-1] + pd.Timedelta(minutes=15))
    df = candles[config.ENTRY_TF]
    assert df.time.max() < pd.Timestamp("2023-01-01")
    levels = strategy.build_levels(candles)
    base = dict(cv.VERSIONS["P6"])
    config.MIN_SL_ATR = 0
    found = {}
    for rr in (0.0, 1.0, 1.5):
        cv.VERSIONS["P6"] = {**base, "MIN_SL_ATR": 0, "MIN_RR": rr}
        config.MIN_RR = rr
        found[rr] = cv.run_version("P6", df, levels, P.SPREAD, candles.get(config.TREND_TF), candles.get(config.HTF_TF))[0]
        print("signals", rr, len(found[rr]), flush=True)
    sets = {"R10 (target at least equal to stop)": found[1.0], "LATE (not far from the level)": [s for s in found[0.0] if not late(s)],
            "R10 + SR": [s for s in found[1.0] if not blocked(df, s)], "R15 + SR": [s for s in found[1.5] if not blocked(df, s)],
            "R10 + SR + LATE": [s for s in found[1.0] if not blocked(df, s) and not late(s)], "R15 + SR + LATE": [s for s in found[1.5] if not blocked(df, s) and not late(s)]}
    lines = ["", "# Rules together", "", "| version | trades | win % | average R | total R | R 2015-19 | R 2020-22 | years positive |", "|---|---|---|---|---|---|---|---|"]
    for name, sigs in sets.items():
        t = bt.simulate(df, sigs, P.SPREAD)
        idx = next((c for c in ("index", "entry_index", "i") if c in t.columns), None)
        when = pd.DatetimeIndex(pd.to_datetime(t["time"]) if "time" in t.columns else df.time.iloc[t[idx]])
        keep = when >= pd.Timestamp("2015-01-01")
        r, when = t.R.to_numpy()[keep], when[keep]
        year = pd.Series(r).groupby(when.year).sum()
        lines.append(f"| {name} | {len(r)} | {100 * (r > 0).mean():.0f} | {r.mean():+.3f} | {r.sum():+.0f} | {r[when.year < 2020].sum():+.0f} | {r[when.year >= 2020].sum():+.0f} | {(year > 0).sum()}/{len(year)} |")
        print(lines[-1], flush=True)
    with open(OUT / "REPORT.md", "a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
