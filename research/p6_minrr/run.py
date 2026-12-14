"""PLAN.md. Research only, 2015-2022."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "adapters"))
import p6_adapter as P  # noqa: E402

OUT = ROOT / "reports" / "p6_minrr"


def blocked(df, s):
    """A recent confirmed swing between entry and target."""
    i, buy = s["index"], s["side"] == "BUY"
    v = (df.high if buy else -df.low).to_numpy()
    for k in range(max(i - 48, 2), i - 1):                                             # k + 2 <= i: confirmed
        if v[k] > v[k - 1] and v[k] > v[k - 2] and v[k] >= v[k + 1] and v[k] >= v[k + 2]:
            level = v[k] if buy else -v[k]
            if min(s["entry"], s["tp"]) < level < max(s["entry"], s["tp"]):
                return True
    return False


def main():
    mods = P.setup()
    config, strategy, cv, mt5_data, bt = mods["config"], mods["strategy"], mods["compare_versions"], mods["mt5_data"], mods["backtest"]
    store = {tf: d[d.time < "2023-01-01"].reset_index(drop=True) for tf, d in P.load_store().items()}

    def get_candles(symbol, tf, count):
        d = store[tf]
        return (d[d.time >= "2014-07-01"] if tf == "M15" else d).reset_index(drop=True)

    mt5_data.get_candles = get_candles
    candles = mt5_data.load_candles_until("GOLD", store["M15"].time.iat[-1] + pd.Timedelta(minutes=15))
    df = candles[config.ENTRY_TF]
    assert df.time.max() < pd.Timestamp("2023-01-01")
    print("M15 candles", len(df), df.time.min(), df.time.max(), flush=True)
    levels = strategy.build_levels(candles)
    base = dict(cv.VERSIONS["P6"])
    config.MIN_SL_ATR = 0
    found = {}
    for rr in (0.0, 1.5):
        cv.VERSIONS["P6"] = {**base, "MIN_SL_ATR": 0, "MIN_RR": rr}
        config.MIN_RR = rr
        found[rr] = cv.run_version("P6", df, levels, P.SPREAD, candles.get(config.TREND_TF), candles.get(config.HTF_TF))[0]
        print("MIN_RR", rr, "signals", len(found[rr]), flush=True)
    sets = {"A now (no minimum)": found[0.0], "B minimum 1.5": found[1.5], "C skip if support/resistance in the way": [s for s in found[0.0] if not blocked(df, s)]}
    lines = ["# P6 demo rules, 2015-2022", "", "| version | trades | win % | average reward/risk | average R | total R | R 2015-19 | R 2020-22 | years positive |", "|---|---|---|---|---|---|---|---|---|"]
    for name, sigs in sets.items():
        t = bt.simulate(df, sigs, P.SPREAD)
        by_index = {s["index"]: s for s in sigs}
        idx_col = next((c for c in ("index", "entry_index", "i") if c in t.columns), None)
        t_time = pd.to_datetime(t["time"]) if "time" in t.columns else df.time.iloc[t[idx_col]].reset_index(drop=True)
        keep = (t_time >= "2015-01-01").to_numpy()
        r, when = t.R.to_numpy()[keep], pd.DatetimeIndex(t_time[keep])
        year = pd.Series(r).groupby(when.year).sum()
        rr = np.mean([s["rr"] for s in sigs])
        lines.append(f"| {name} | {len(r)} | {100 * (r > 0).mean():.0f} | {rr:.2f} | {r.mean():+.3f} | {r.sum():+.0f} | {r[when.year < 2020].sum():+.0f} | {r[when.year >= 2020].sum():+.0f} | {(year > 0).sum()}/{len(year)} |")
        print(lines[-1], flush=True)
    (OUT / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
