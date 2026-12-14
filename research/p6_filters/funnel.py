"""READ-ONLY: why P6 / P9b give no signal. Counts signals of the last 10 trading days with one filter removed at a time. Runs the FROZEN code (legacy/p6, unchanged on disk;
only its settings are replaced in memory). No order, no ledger.  Usage: python -I funnel.py"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "adapters"))
import p6_adapter as P  # noqa: E402

REMOVE = {"none (as now)": {},
          "max stop $15": dict(MAX_SL=1e9),
          "daily trend (D1 EMA200)": dict(HTF_FILTER=False),
          "hour trend (H1 EMA200)": dict(TREND_FILTER=False),
          "H1-level block": dict(BLOCK_ENTRY_TFS=[]),
          "min reward 1.5R": dict(MIN_RR=0.0),
          "min stop 1.5 / 2.5 ATR": dict(MIN_SL_ATR=0),
          "volume rules": dict(VOL_MULT=0.0, VOL_WEAK=1e9)}


def main():
    mods = P.setup()
    config, strategy, cv, mt5_data, bt = mods["config"], mods["strategy"], mods["compare_versions"], mods["mt5_data"], mods["backtest"]
    store = P.load_store()

    def get_candles(symbol, tf, count):
        d = store[tf]
        return (d[d["time"] >= P.WINDOW_START] if tf == "M15" else d).reset_index(drop=True)

    mt5_data.get_candles = get_candles
    end = store["M15"]["time"].iloc[-1] + pd.Timedelta(minutes=15)
    candles = mt5_data.load_candles_until("GOLD", end)
    df = candles[config.ENTRY_TF]
    levels = strategy.build_levels(candles)
    days = sorted(set(df.time.dt.date))[-10:]
    first = int(np.flatnonzero(df.time.dt.date.to_numpy() >= days[0])[0])
    pc = df.close.shift(1)
    atr = pd.concat([df.high - df.low, (df.high - pc).abs(), (df.low - pc).abs()], axis=1).max(axis=1).ewm(alpha=1 / 14, adjust=False).mean()
    a = atr.iloc[first:]
    print(f"M15 {days[0]} to {days[-1]} | ATR(14): typical ${a.median():.2f}, smallest ${a.min():.2f}, largest ${a.max():.2f}")
    print(f"candles where 1.5 x ATR is already over $15 (P6 cannot trade): {100 * (1.5 * a > 15).mean():.0f}% | where 2.5 x ATR is over $15 (P9b cannot): {100 * (2.5 * a > 15).mean():.0f}%\n")
    base = {k: dict(cv.VERSIONS[k]) for k in ("P6", "P9b")}

    def count(version, change):
        saved = {k: getattr(config, k) for k in change}
        cv.VERSIONS[version] = {**base[version], **change}
        extra = {k: v for k, v in change.items() if k not in base[version]}
        for k, v in extra.items():
            setattr(config, k, v)
        try:
            sigs, _ = cv.run_version(version, df, levels, P.SPREAD, candles.get(config.TREND_TF), candles.get(config.HTF_TF))
        finally:
            for k, v in saved.items():
                setattr(config, k, v)
            cv.VERSIONS[version] = dict(base[version])
        recent = [s for s in sigs if s["index"] >= first]
        res = [float(bt.simulate(df, [s], P.SPREAD).R.sum()) for s in recent if len(bt.simulate(df, [s], P.SPREAD))]
        return len(recent), len(res), sum(r > 0 for r in res), sum(res)

    every = {k: v for d in REMOVE.values() for k, v in d.items()}
    print(f"{'filter removed':26} | P6 signals  finished  winners  total R | P9b signals  finished  winners  total R")
    for name, change in list(REMOVE.items()) + [("ALL of the above", every)]:
        out = [count(v, change) for v in ("P6", "P9b")]
        print(f"{name:26} | " + " | ".join(f"{n:10d} {f:9d} {w:8d} {r:+8.1f}" for n, f, w, r in out))


if __name__ == "__main__":
    main()
