"""PLAN.md addendum. Research only, 2015-2022."""
import pandas as pd

from run import OUT, P


def main():
    mods = P.setup()
    config, strategy, cv, mt5_data, bt = mods["config"], mods["strategy"], mods["compare_versions"], mods["mt5_data"], mods["backtest"]
    store = {tf: d[d.time < "2023-01-01"].reset_index(drop=True) for tf, d in P.load_store().items()}
    mt5_data.get_candles = lambda symbol, tf, count: (store[tf][store[tf].time >= "2014-07-01"] if tf == "M15" else store[tf]).reset_index(drop=True)
    candles = mt5_data.load_candles_until("GOLD", store["M15"].time.iat[-1] + pd.Timedelta(minutes=15))
    df = candles[config.ENTRY_TF]
    assert df.time.max() < pd.Timestamp("2023-01-01")
    levels = strategy.build_levels(candles)
    cv.VERSIONS["P6"] = {**cv.VERSIONS["P6"], "MIN_SL_ATR": 0, "MIN_RR": 0.0, "VOL_WEAK": 1e9}
    config.MIN_SL_ATR, config.MIN_RR, config.VOL_WEAK = 0, 0.0, 1e9
    sigs = cv.run_version("P6", df, levels, P.SPREAD, candles.get(config.TREND_TF), candles.get(config.HTF_TF))[0]
    rows = []
    for s in sigs:
        if s["mode"] != "REJECTION" or df.time.iat[s["index"]] < pd.Timestamp("2015-01-01"):
            continue
        t = bt.simulate(df, [s], P.SPREAD)
        if len(t):
            rows.append((df.time.iat[s["index"]], s["vol_x"], float(t.R.iat[0]), s["rr"]))
    x = pd.DataFrame(rows, columns=["time", "vol", "r", "rr"])
    lines = ["", "# Rejection sells by volume of the signal candle", "", "| volume vs average | signals | win % | average reward/risk | average R | 2015-19 | 2020-22 |", "|---|---|---|---|---|---|---|"]
    for name, m in (("under 1.0 (the rule)", x.vol < 1.0), ("1.0 to 1.2", (x.vol >= 1.0) & (x.vol < 1.2)), ("1.2 or more", x.vol >= 1.2), ("all", x.vol >= 0)):
        g = x[m]
        new = g.time >= "2020-01-01"
        lines.append(f"| {name} | {len(g)} | {100 * (g.r > 0).mean():.0f} | {g.rr.mean():.2f} | {g.r.mean():+.3f} | {g.r[~new].mean():+.3f} | {g.r[new].mean():+.3f} |")
    with open(OUT / "REPORT.md", "a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
