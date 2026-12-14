"""PLAN.md addendum 3. Research only, 2015-2022. Uses the demo adapter's own functions."""
import pandas as pd

from run import OUT, P

import p6_simple_adapter as S  # noqa: E402  (run.py put adapters/ on the path)


def main():
    mods = P.setup()
    config, strategy, cv, mt5_data, bt = mods["config"], mods["strategy"], mods["compare_versions"], mods["mt5_data"], mods["backtest"]
    store = {tf: d[d.time < "2023-01-01"].reset_index(drop=True) for tf, d in P.load_store().items()}
    mt5_data.get_candles = lambda symbol, tf, count: (store[tf][store[tf].time >= "2014-07-01"] if tf == "M15" else store[tf]).reset_index(drop=True)
    candles = mt5_data.load_candles_until("GOLD", store["M15"].time.iat[-1] + pd.Timedelta(minutes=15))
    df = candles[config.ENTRY_TF]
    assert df.time.max() < pd.Timestamp("2023-01-01")
    levels = strategy.build_levels(candles)
    cv.VERSIONS["P6"] = {**cv.VERSIONS["P6"], "MIN_SL_ATR": 0, "MIN_RR": 1.5}
    config.MIN_SL_ATR, config.MIN_RR = 0, 1.5
    frozen = strategy._setup
    lines = ["", "# The new demo rules", "", "| version | trades | win % | average R | total R | R 2015-19 | R 2020-22 | years positive | bounce buys: trades, average R |", "|---|---|---|---|---|---|---|---|---|"]
    for name, block, weak in (("1.5 only", False, False), ("1.5 + support/resistance block", True, False), ("the demo now: 1.5 + block + weak bounce", True, True)):
        strategy._setup = S.weak_bounce_setup(strategy) if weak else frozen
        sigs = cv.run_version("P6", df, levels, P.SPREAD, candles.get(config.TREND_TF), candles.get(config.HTF_TF))[0]
        if block:
            sigs = [s for s in sigs if not S.level_in_way(df, s)]
        t = bt.simulate(df, sigs, P.SPREAD)
        idx = next((c for c in ("index", "entry_index", "i") if c in t.columns), None)
        when = pd.DatetimeIndex(pd.to_datetime(t["time"]) if "time" in t.columns else df.time.iloc[t[idx]])
        keep = when >= pd.Timestamp("2015-01-01")
        r, when = t.R.to_numpy()[keep], when[keep]
        year = pd.Series(r).groupby(when.year).sum()
        b = [bt.simulate(df, [s], P.SPREAD) for s in sigs if s["mode"] == "BOUNCE" and df.time.iat[s["index"]] >= pd.Timestamp("2015-01-01")]
        br = [float(x.R.iat[0]) for x in b if len(x)]
        lines.append(f"| {name} | {len(r)} | {100 * (r > 0).mean():.0f} | {r.mean():+.3f} | {r.sum():+.0f} | {r[when.year < 2020].sum():+.0f} | {r[when.year >= 2020].sum():+.0f} | {(year > 0).sum()}/{len(year)} | {len(br)}, {sum(br) / max(len(br), 1):+.3f} |")
        print(lines[-1], flush=True)
    with open(OUT / "REPORT.md", "a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
