"""Shadow adapter for P6 and P9b. Runs the FROZEN code in legacy/p6 (byte-identical copies, hash-checked on every run) on the local gold store.
Runs in its own process because the legacy modules (config, strategy, backtest ...) collide with other projects' module names.

  python p6_adapter.py signals --out file.json [--end "YYYY-MM-DD HH:MM"]   # signals on the LAST closed M15 bar (replay: as of --end)
  python p6_adapter.py settle  --in open.json --out file.json                # outcomes of logged signals using the frozen simulate()
  python p6_adapter.py replay  --in times.json --out file.json               # equivalence test: signals as of many past instants

Cost convention is the legacy one used by its backtests: flat spread 0.55 USD, R = rr on target, -1 on stop (no swap, no slippage).
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
LEGACY = ROOT / "legacy" / "p6"
STORE = ROOT / "data" / "gold"
SPREAD = 0.55
VERSIONS = ("P6", "P9b")
TFMIN = {"M15": 15, "H1": 60, "H4": 240, "D1": 1440}
import os
WINDOW_START = pd.Timestamp(os.environ.get("GOLD_P6_START", "2025-01-01 00:00"))   # explicit window start. Measured: 8/8 stored P6 and 8/8 stored P9b signals reproduced (2025-09..2026-11); the legacy 600-bar window matched only 77% / 67%
CATCHUP_BARS = 96                                  # re-offer signals of the last 96 M15 bars (24 h) after a missed run; ledger ids dedupe


def verify_frozen():
    man = json.loads((LEGACY / "MANIFEST.json").read_text(encoding="utf-8"))["files"]
    for name, h in man.items():
        if hashlib.sha256((LEGACY / name).read_bytes()).hexdigest() != h:
            raise SystemExit(f"FROZEN CODE CHANGED: {name} does not match its manifest hash - refusing to run")
    extra = {p.name for p in LEGACY.glob("*.py")} - set(man)
    if extra:
        raise SystemExit(f"unexpected files in legacy/p6: {sorted(extra)}")


def setup():
    verify_frozen()
    stub = type(sys)("MetaTrader5")
    for n, v in dict(TIMEFRAME_M1=1, TIMEFRAME_M5=5, TIMEFRAME_M15=15, TIMEFRAME_M30=30, TIMEFRAME_H1=60, TIMEFRAME_H4=240, TIMEFRAME_D1=1440).items():
        setattr(stub, n, v)
    sys.modules["MetaTrader5"] = stub
    sys.path.insert(0, str(LEGACY))
    import backtest, compare_versions, config, mt5_data, strategy  # noqa: E402,F401  (frozen modules)
    return dict(backtest=backtest, compare_versions=compare_versions, config=config, mt5_data=mt5_data, strategy=strategy)


def load_store(end=None):
    out = {}
    for tf, m in TFMIN.items():
        d = pd.read_parquet(STORE / f"{tf}.parquet")
        if end is not None:
            d = d[d["time"] + pd.Timedelta(minutes=m) <= pd.Timestamp(end)]
        out[tf] = d.reset_index(drop=True)
    return out


def js(x):
    if isinstance(x, (pd.Timestamp, np.datetime64)):
        return str(pd.Timestamp(x))
    if isinstance(x, (np.floating, float)):
        return float(x)
    if isinstance(x, (np.integer, int)):
        return int(x)
    return x


def analyse(mods, store, end_time):
    """The reproduction path: frozen load_candles_until(symbol, end) on the explicit window, frozen build_levels, frozen version runner.
    (The legacy LIVE path used only the last 600 candles, which does NOT reproduce its own backtest: level touch counts depend on the whole window.)"""
    mt5_data, strategy, config, cv = mods["mt5_data"], mods["strategy"], mods["config"], mods["compare_versions"]

    def get_candles(symbol, tf, count):
        d = store[tf]
        if tf == "M15":
            d = d[d["time"] >= WINDOW_START]
        return d.reset_index(drop=True)

    mt5_data.get_candles = get_candles
    candles = mt5_data.load_candles_until("GOLD", pd.Timestamp(end_time))
    df = candles[config.ENTRY_TF]
    levels = strategy.build_levels(candles)
    res = {}
    for key in VERSIONS:
        sigs, _ = cv.run_version(key, df, levels, SPREAD, candles.get(config.TREND_TF), candles.get(config.HTF_TF))
        recent = sorted([s for s in sigs if s["index"] >= len(df) - CATCHUP_BARS], key=lambda s: s["index"])
        res[key] = one_at_a_time(mods, df, recent)
    return df, res


def one_at_a_time(mods, df, sigs):
    """The frozen backtest's rule (one trade at a time, next signal only after the previous exit), applied with the frozen simulate():
    a signal still open at the end of data keeps the book busy; a closed one frees it at index + bars_held."""
    bt, taken, busy_until = mods["backtest"], [], -1
    for s in sigs:
        if s["index"] <= busy_until:
            continue
        taken.append(s)
        tr = bt.simulate(df, [s], SPREAD)
        if len(tr) == 0:
            break                                   # still open: nothing later can be taken
        busy_until = s["index"] + int(tr.iloc[0]["bars_held"])
    return taken


def cmd_signals(mods, end):
    store = load_store(end)
    last = store["M15"]["time"].iloc[-1] + pd.Timedelta(minutes=15)
    df, res = analyse(mods, store, end or last)
    out = []
    for key, sigs in res.items():
        for s in sigs:
            sig = {k: js(v) for k, v in s.items()}
            out.append(dict(version_key=key, bar_time=str(s["time"]), sig=sig))
    return dict(last_bar=str(df["time"].iloc[-1]), n_bars=len(df), candidates=out)


def cmd_settle(mods, items):
    bt = mods["backtest"]
    df = pd.read_parquet(STORE / "M15.parquet").iloc[-9000:].reset_index(drop=True)
    results = []
    for it in items:
        sig = dict(it["sig"])
        hit = np.flatnonzero(df["time"].to_numpy() == np.datetime64(pd.Timestamp(sig["time"])))
        if len(hit) == 0:
            results.append(dict(signal_id=it["signal_id"], state="missing_bar"))
            continue
        sig["index"] = int(hit[0])
        sig["time"] = pd.Timestamp(sig["time"])
        tr = bt.simulate(df, [sig], SPREAD)
        if len(tr) == 0:
            results.append(dict(signal_id=it["signal_id"], state="open"))
            continue
        r = tr.iloc[0]
        results.append(dict(signal_id=it["signal_id"], state="closed", result=str(r["result"]), r_net=float(r["R"]), exit_time=str(r["exit_time"]),
                            entry_fill=float(sig["entry"]), exit_fill=float(sig["tp"] if r["result"] == "WIN" else sig["sl"]), bars_held=int(r["bars_held"])))
    return dict(results=results, last_bar=str(df["time"].iloc[-1]))


def cmd_replay(mods, times):
    out = {}
    for t in times:
        df, res = analyse(mods, load_store(t), t)
        out[t] = {k: [{kk: js(vv) for kk, vv in s.items()} for s in v] for k, v in res.items()}
    return out


def main():
    args = sys.argv[1:]
    mode = args[0]
    arg = lambda k, d=None: args[args.index(k) + 1] if k in args else d
    mods = setup()
    if mode == "signals":
        res = cmd_signals(mods, arg("--end"))
    elif mode == "settle":
        res = cmd_settle(mods, json.loads(Path(arg("--in")).read_text(encoding="utf-8")))
    elif mode == "replay":
        res = cmd_replay(mods, json.loads(Path(arg("--in")).read_text(encoding="utf-8")))
    else:
        raise SystemExit("unknown mode")
    Path(arg("--out")).write_text(json.dumps(res, default=js), encoding="utf-8")


if __name__ == "__main__":
    main()
