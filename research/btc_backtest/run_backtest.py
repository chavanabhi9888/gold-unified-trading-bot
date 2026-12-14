"""BTCUSD backtest of the frozen strategies (protocol: PROTOCOL.md). Research only: nothing is sent anywhere, no existing file is modified.
Usage: python run_backtest.py h4pb|h4b|s4|p6|all      Outputs: reports/btc/trades_<name>.csv, reports/btc/p6_check.json
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(r"C:\GOLD_UNIFIED")
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "adapters"))
from gold_unified.native_shadow import replay  # noqa: E402  (verified equal to the frozen engines on gold)

WORK, REP = ROOT / "work" / "btc_bt", ROOT / "reports" / "btc"
START = pd.Timestamp("2018-01-01")
STRESS_BP = 2.0                    # basis points of price per adverse fill (stress line)


GROSS = "--gross" in sys.argv       # sensitivity line (post-hoc, see the report): the recorded spread is replaced by zero (the frozen code then uses its own tiny fallback of $0.25 / $0.40), the slippage constants stay
SUF = "_gross" if GROSS else ""


def raw_dir():
    d = WORK / ("raw_gross" if GROSS else "raw")
    if GROSS and not d.exists():
        d.mkdir()
        for tf in ("D1", "H4", "H1", "M5"):
            x = pd.read_csv(WORK / "raw" / f"{tf}.csv.gz")
            x["spread"] = 0
            x.to_csv(d / f"{tf}.csv.gz", index=False)
    return d


def raw(tf):
    d = pd.read_csv(raw_dir() / f"{tf}.csv.gz", parse_dates=["time"]).sort_values("time").reset_index(drop=True)
    return d


def adapter_history(script):
    with tempfile.TemporaryDirectory(dir=str(ROOT / "work")) as td:
        out = Path(td) / "o.json"
        r = subprocess.run([sys.executable, "-I", str(ROOT / "adapters" / script), "history", "--raw", str(raw_dir()), "--out", str(out)], capture_output=True, text=True, timeout=7200)
        if r.returncode != 0 or not out.exists():
            raise SystemExit(f"{script} failed: {(r.stderr or r.stdout)[-600:]}")
        return json.loads(out.read_text(encoding="utf-8"))["candidates"]


def stress(r_base, fill, d0, rule):
    """Extra cost of STRESS_BP per adverse fill, in R of the signal's own stop distance: the entry, plus the exit unless it was a limit-type target."""
    fills = 1 + (0 if rule == "target" else 1)
    return r_base - fills * STRESS_BP * 1e-4 * fill / d0


def one_at_a_time(df):
    """Greedy: a signal is taken only if the previous taken trade has exited (exit time <= signal bar close)."""
    keep, free = [], pd.Timestamp.min
    for r in df.sort_values("signal_time").itertuples():
        if pd.Timestamp(r.entry_time) >= free:
            keep.append(r.Index)
            free = pd.Timestamp(r.exit_time)
    return df.loc[keep]


def run_h4pb():
    cands = [c for c in adapter_history("h4pb_adapter.py") if pd.Timestamp(c["bar_time"]) >= START]
    h4 = raw("H4")
    pos = {t: i for i, t in enumerate(h4.time)}
    rows = []
    for c in cands:
        i = pos.get(pd.Timestamp(c["bar_time"]))
        if i is None:
            continue
        x = replay("forward_h4pb_native", int(c["side"]), c["bar_time"], None, c["sl_dist"], h4.iloc[: i + 40])          # the frame ends 40 bars after: the horizon is 30
        if x.state != "closed":
            continue
        rows.append(dict(signal_time=c["bar_time"], side=int(c["side"]), entry_time=x.entry_time, exit_time=x.exit_time, entry=x.entry_fill, exit=x.exit_fill, rule=x.rule, bars=x.bars_held,
                         d0=c["sl_dist"], r=x.r_net, r_stress=stress(x.r_net, x.entry_fill, c["sl_dist"], x.rule)))
    df = pd.DataFrame(rows)
    df.to_csv(REP / f"trades_h4pb_all{SUF}.csv", index=False)
    one_at_a_time(df).to_csv(REP / f"trades_h4pb{SUF}.csv", index=False)
    print("h4pb: signals", len(cands), "settled", len(df), "one-at-a-time", len(one_at_a_time(df)))


def run_h4b():
    cands = [c for c in adapter_history("h4b_adapter.py") if pd.Timestamp(c["bar_time"]) >= START]
    m5 = raw("M5")
    pos = {t: i for i, t in enumerate(m5.time)}
    rows, rejected = [], {}
    for c in cands:
        i = pos.get(pd.Timestamp(c["bar_time"]))
        if i is None:
            continue
        x = replay("forward_h4b_native", int(c["side"]), c["bar_time"], c["sl"], None, m5.iloc[max(0, i - 50): i + 200].reset_index(drop=True), 0.01, c["close"], c["atr"])
        if x.state == "rejected":
            k = "cost filter" if "cost" in x.rule else x.rule[:40]
            rejected[k] = rejected.get(k, 0) + 1
            continue
        if x.state != "closed":
            continue
        d0 = abs(c["close"] - c["sl"])
        rows.append(dict(signal_time=c["bar_time"], side=int(c["side"]), entry_time=x.entry_time, exit_time=x.exit_time, entry=x.entry_fill, exit=x.exit_fill, rule=x.rule, bars=x.bars_held, d0=d0,
                         session=c.get("session"), r=x.r_net, r_stress=stress(x.r_net, x.entry_fill, d0, x.rule)))
    df = pd.DataFrame(rows)
    df.to_csv(REP / f"trades_h4b_all{SUF}.csv", index=False)
    one_at_a_time(df).to_csv(REP / f"trades_h4b{SUF}.csv", index=False)
    json.dump(dict(signals=len(cands), rejected=rejected, settled=len(df)), open(REP / f"h4b_funnel{SUF}.json", "w"))
    print("h4b: signals", len(cands), "rejected", rejected, "settled", len(df), "one-at-a-time", len(one_at_a_time(df)))


def run_s4():
    import s4_adapter as s4
    mods = s4.load()
    bt = mods["bt"]
    h4 = pd.read_parquet(WORK / "BTC_H4_utc.parquet")
    md = s4.make_market_data(mods, h4)
    reg = mods["cand"].REGISTRY
    sigs = {"S4": reg["S4_TSMOM_H4"](**s4.PARAMS).generate(md), "S4N": reg["S4N_TSMOM_H4_NEWS"](calendar=s4.make_provider(mods), **s4.PARAMS).generate(md)}
    m1 = pd.read_parquet(WORK / "BTC_M1_utc.parquet")
    if GROSS:
        m1["spread"] = 0
    md1 = bt.M1Data(m1)
    spec = reg["S4_TSMOM_H4"](**s4.PARAMS).exit_spec()
    cm = bt.CostModel(spread_cap=1e9)                       # INPUT only: the recorded BTC spread is used instead of being replaced by $0.40 above the gold-era cap of $3
    for name, df in sigs.items():
        df = df[pd.to_datetime(df["time"], utc=True) >= START.tz_localize("UTC")].copy()
        tr = bt.run_backtest(df, md1, spec, cm, bt.RiskRules(max_trades_per_day=99, max_daily_loss_r=99, max_consecutive_losses=99))
        tr = tr.copy()
        tr["signal_time"] = pd.to_datetime(tr["signal_time"]).dt.tz_convert("UTC").dt.tz_localize(None)
        out = pd.DataFrame(dict(signal_time=tr["signal_time"], side=tr["direction"], entry_time=pd.to_datetime(tr["entry_time"]).dt.tz_convert("UTC").dt.tz_localize(None),
                                exit_time=pd.to_datetime(tr["exit_time"]).dt.tz_convert("UTC").dt.tz_localize(None), entry=tr["entry"], rule=tr["exit_reason"], bars=(tr["hold_min"] / 240).round(1),
                                d0=tr["risk"], r=tr["r"], spread=tr["spread_at_entry"]))
        out["r_stress"] = [stress(r, e, d, "stop") for r, e, d in zip(out.r, out.entry, out.d0)]
        out.to_csv(REP / f"trades_{name.lower()}{SUF}.csv", index=False)
        print(f"{name}: signals {len(df)}, trades {len(out)}")


def run_p6():
    import p6_adapter as p6
    p6.SPREAD = 0.55
    mods = p6.setup()
    mt5_data, strategy, config, cv = mods["mt5_data"], mods["strategy"], mods["config"], mods["compare_versions"]
    out = {}
    for label, a, b in (("calmest year-start window 2019-01..2019-07", "2019-01-01", "2019-07-01"), ("recent window 2025-09..2026-11", "2025-09-01", "2026-11-26")):
        store = {}
        for tf, m in p6.TFMIN.items():
            d = pd.read_parquet(ROOT / "data" / "btc" / f"BTCUSD_{tf}.parquet")
            d = d[["time", "open", "high", "low", "close", "tick_volume"]]
            d = d[d["time"] + pd.Timedelta(minutes=m) <= pd.Timestamp(b)]
            store[tf] = d.reset_index(drop=True)
        start = pd.Timestamp(a)

        def get_candles(symbol, tf, count, store=store, start=start):
            d = store[tf]
            return (d[d["time"] >= start] if tf == "M15" else d).reset_index(drop=True)
        mt5_data.get_candles = get_candles
        candles = mt5_data.load_candles_until("BTCUSD", pd.Timestamp(b))
        df = candles[config.ENTRY_TF]
        levels = strategy.build_levels(candles)
        res = {}
        for key in p6.VERSIONS:
            sigs, _ = cv.run_version(key, df, levels, 0.55, candles.get(config.TREND_TF), candles.get(config.HTF_TF))
            res[key] = len(sigs)
        tr = pd.concat([df.high - df.low, (df.high - df.close.shift()).abs(), (df.low - df.close.shift()).abs()], axis=1).max(axis=1)
        atr = tr.ewm(alpha=1 / 14, adjust=False).mean()
        out[label] = dict(m15_bars=len(df), signals=res, median_atr14_usd=round(float(atr.median()), 1), min_atr14_usd=round(float(atr.min()), 1), p5_atr14_usd=round(float(atr.quantile(0.05)), 1))
        print(label, out[label])
    out["frozen_limits"] = dict(MIN_SL=config.MIN_SL, MAX_SL=config.MAX_SL, ZONE_MIN=config.ZONE_MIN, ZONE_MAX=config.ZONE_MAX, SL_BUFFER=config.SL_BUFFER)
    (REP / "p6_check.json").write_text(json.dumps(out, indent=1), encoding="utf-8")


def run_p6_full():
    """Amendment 1 of the protocol: the frozen P6 / P9b run over the whole window (one M15 window from 2017-10 so levels have history; only signals from 2018-01-01 are counted).
    Frozen `bt.simulate` with the recorded spread of the signal bar as its `spread` input; its legacy convention charges the spread only on SELL fills, so a BUY entry (at the ask) is charged here too."""
    import p6_adapter as p6
    mods = p6.setup()
    bt, mt5_data, strategy, config, cv = mods["backtest"], mods["mt5_data"], mods["strategy"], mods["config"], mods["compare_versions"]
    store = {}
    for tf, m in p6.TFMIN.items():
        d = pd.read_parquet(ROOT / "data" / "btc" / f"BTCUSD_{tf}.parquet")
        d = d[d["time"] >= pd.Timestamp("2017-04-01")]
        store[tf] = d[["time", "open", "high", "low", "close", "tick_volume", "spread"]].reset_index(drop=True)
    m15_start = pd.Timestamp("2017-10-01")

    def get_candles(symbol, tf, count):
        d = store[tf]
        return (d[d["time"] >= m15_start] if tf == "M15" else d).reset_index(drop=True)
    mt5_data.get_candles = get_candles
    end = store["M15"]["time"].iloc[-1] + pd.Timedelta(minutes=15)
    candles = mt5_data.load_candles_until("BTCUSD", end)
    df = candles[config.ENTRY_TF].reset_index(drop=True)
    print("P6 window bars", len(df), flush=True)
    levels = strategy.build_levels(candles)
    print("levels built", flush=True)
    for key in p6.VERSIONS:
        sigs, _ = cv.run_version(key, df, levels, 0.55, candles.get(config.TREND_TF), candles.get(config.HTF_TF))
        sigs = sorted([x for x in sigs if pd.Timestamp(x["time"]) >= START], key=lambda x: x["index"])
        for gross in (False, True):                             # Base (recorded spread) and the post-hoc gross sensitivity (spread 0, no entry spread)
            rows, busy = [], -1
            for x in sigs:
                if x["index"] <= busy:
                    continue
                spr = 0.0 if gross else float(df["spread"].iloc[x["index"]]) * 0.01
                tr = bt.simulate(df, [x], spr)
                if len(tr) == 0:
                    break                                       # still open at the end of the data
                t = tr.iloc[0]
                busy = x["index"] + int(t["bars_held"])
                r_legacy = float(t["R"])
                r = r_legacy - (spr / x["risk"] if x["side"] == "BUY" else 0.0)
                rule = "target" if t["result"] == "WIN" else "stop"
                rows.append(dict(signal_time=str(x["time"]), side=1 if x["side"] == "BUY" else -1, entry_time=str(x["time"]), exit_time=str(t["exit_time"]), entry=x["entry"], rule=rule, bars=int(t["bars_held"]),
                                 d0=x["risk"], mode=x["mode"], tf=x["tf"], r_legacy=r_legacy, r=r, r_stress=stress(r, x["entry"], x["risk"], rule)))
            out = pd.DataFrame(rows)
            out.to_csv(REP / f"trades_{key.lower()}{'_gross' if gross else ''}.csv", index=False)
            print(key, "gross" if gross else "base", "signals", len(sigs), "trades", len(out), flush=True)


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    for name, fn in (("h4pb", run_h4pb), ("h4b", run_h4b), ("s4", run_s4), ("p6", run_p6), ("p6full", run_p6_full)):
        if what in (name, "all"):
            fn()
