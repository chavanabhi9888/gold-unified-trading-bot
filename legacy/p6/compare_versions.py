"""
Compare the strategy versions listed in versions.py (research only - no orders).

  python compare_versions.py --until "2026-11-20 13:15" --spread 0.55 --split 2024-05-02
      --until  : use all M15 history that had fully CLOSED by this time (deterministic data)
      --bars   : alternatively, the last N entry candles
      --spread : pin a fixed spread in $ (default: the symbol's current spread)
      --split  : also report results before / after this date
      --versions A,B : subset      --out folder : where to write results

Every version sees the same data, spread, one-trade-at-a-time simulation and risk rules.
Writes <out>/comparison_report.txt and <out>/trades_<version>.csv
"""
import os
import sys

import numpy as np
import pandas as pd

import backtest
import config
import mt5_data
import strategy
from versions import NAMES, VERSIONS

OUT = "results/compare"
LINES = []
SETUPS = ["BOUNCE", "REJECTION", "BREAKOUT", "BREAKDOWN"]
TFS = ["M15", "H1", "H4", "D1"]


def log(s=""):
    print(s)
    LINES.append(s)


# ---------------- metrics ----------------
def streaks(results):
    bw = bl = w = l = 0
    for r in results:
        w, l = (w + 1, 0) if r == "WIN" else (0, l + 1)
        bw, bl = max(bw, w), max(bl, l)
    return bw, bl


def max_drawdown(R):
    eq = np.concatenate([[0.0], np.cumsum(R)])
    return float((np.maximum.accumulate(eq) - eq).max())


def bootstrap(R, n=10000, seed=0):
    if len(R) == 0:
        return 0.0, 0.0, 0.0
    rng = np.random.default_rng(seed)
    means = rng.choice(R, size=(n, len(R))).mean(axis=1)
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5)), float((means > 0).mean())


def summarize(t):
    if t.empty:
        return dict(trades=0, buys=0, sells=0, win=0.0, net=0.0, pf=0.0, dd=0.0, avg=0.0,
                    buy_net=0.0, sell_net=0.0, max_win=0, max_loss=0, avg_rr=0.0)
    R = t["R"].to_numpy()
    gw, gl = R[R > 0].sum(), -R[R < 0].sum()
    mw, ml = streaks(t["result"])
    return dict(trades=len(t), buys=int((t.side == "BUY").sum()), sells=int((t.side == "SELL").sum()),
                win=100 * (t.result == "WIN").mean(), net=R.sum(), pf=(gw / gl if gl else 99.0),
                dd=max_drawdown(R), avg=R.mean(), avg_rr=t["rr"].mean(),
                buy_net=t.loc[t.side == "BUY", "R"].sum(), sell_net=t.loc[t.side == "SELL", "R"].sum(),
                max_win=mw, max_loss=ml)


def run_version(key, df, levels, spread, h1, htf=None):
    saved = {k: getattr(config, k) for k in VERSIONS[key]}
    for k, v in VERSIONS[key].items():
        setattr(config, k, v)
    try:
        sigs = strategy.find_signals(df, levels, spread, h1, htf)
    finally:
        for k, v in saved.items():
            setattr(config, k, v)
    return sigs, backtest.simulate(df, sigs, spread)


def cell(g):
    return f"{g['R'].sum():+.1f}({len(g)})" if len(g) else "0(0)"


def main():
    global OUT
    a = sys.argv
    arg = lambda name, default=None: a[a.index(name) + 1] if name in a else default
    bars = int(arg("--bars", config.BACKTEST_BARS))
    until = pd.Timestamp(arg("--until")) if "--until" in a else None
    split = pd.Timestamp(arg("--split")) if "--split" in a else None
    OUT = arg("--out", OUT)
    if "--versions" in a:
        sel = arg("--versions").split(",")
        for k in list(VERSIONS):
            if k not in sel:
                del VERSIONS[k]

    symbol = mt5_data.connect()
    spread = float(arg("--spread")) if "--spread" in a else mt5_data.get_spread(symbol)
    if until is not None:
        candles = mt5_data.load_candles_until(symbol, until)
        for tf, d in candles.items():
            assert d["time"].iloc[-1] + pd.Timedelta(minutes=strategy.TF_MINUTES[tf]) <= until, f"{tf} leaks"
    else:
        candles = mt5_data.load_candles(symbol, bars)
    mt5_data.shutdown()
    df, h1 = candles[config.ENTRY_TF], candles[config.TREND_TF]
    levels = strategy.build_levels(candles)
    os.makedirs(OUT, exist_ok=True)

    log(f"Symbol {symbol} | spread {spread:.2f} | {len(df)} {config.ENTRY_TF} candles "
        f"{df.time.iloc[0]} -> {df.time.iloc[-1]}")
    log("Fixed parameters: " + ", ".join(f"{k}={getattr(config, k)}" for k in (
        "SWING_BARS", "MIN_TOUCHES", "ZONE_ATR", "ZONE_MIN", "ZONE_MAX", "IMPULSE_ATR", "VOL_WINDOW",
        "VOL_MULT", "VOL_WEAK", "MIN_RR", "SL_BUFFER", "MIN_SL", "MAX_SL", "TREND_EMA",
        "SIGNAL_COOLDOWN")))
    log(f"Versions: {VERSIONS}")

    sigs, trades, summ = {}, {}, {}
    for key in VERSIONS:
        sigs[key], trades[key] = run_version(key, df, levels, spread, h1, candles.get(config.HTF_TF))
        trades[key].to_csv(f"{OUT}/trades_{key}.csv", index=False)
        summ[key] = summarize(trades[key])

    for key in VERSIONS:
        t, s = trades[key], summ[key]
        lo, hi, p = bootstrap(t["R"].to_numpy())
        log("\n" + "=" * 78)
        log(f" {key}. {NAMES.get(key, key)}   {VERSIONS[key]}")
        log("=" * 78)
        log(f" Trades {s['trades']} (BUY {s['buys']} / SELL {s['sells']})  signals {len(sigs[key])}")
        log(f" Win rate {s['win']:.1f}%  avg reward:risk 1:{s['avg_rr']:.2f}  "
            f"break-even win rate {100 / (1 + s['avg_rr']):.1f}%")
        log(f" Net R {s['net']:+.2f}  Avg R/trade {s['avg']:+.3f} (95% CI {lo:+.2f} to {hi:+.2f}, P(avg>0) {p:.0%})")
        log(f" Profit factor {s['pf']:.2f}  Max drawdown {s['dd']:.1f} R  "
            f"Longest win/loss streak {s['max_win']}/{s['max_loss']}")
        log(f" BUY net R {s['buy_net']:+.2f}   SELL net R {s['sell_net']:+.2f}")
        for col, order in (("mode", sorted(t["mode"].unique()) if len(t) else SETUPS), ("tf", TFS)):
            log(f" {'Setup' if col == 'mode' else 'Timeframe'}-wise (net R, trades, win%):")
            for k in order:
                g = t[t[col] == k]
                log(f"   {k:<10} {g.R.sum():>+8.2f} {len(g):>5}  {100 * (g.result == 'WIN').mean() if len(g) else 0:>5.1f}%")

    log("\n" + "=" * 78)
    log(" CONSOLIDATED COMPARISON")
    log("=" * 78)
    keys = list(VERSIONS)
    rows = [("Trades", lambda s: f"{s['trades']}"), ("BUY/SELL trades", lambda s: f"{s['buys']}/{s['sells']}"),
            ("Win rate %", lambda s: f"{s['win']:.1f}"), ("Avg reward:risk", lambda s: f"1:{s['avg_rr']:.2f}"),
            ("Net R", lambda s: f"{s['net']:+.1f}"), ("Avg R / trade", lambda s: f"{s['avg']:+.3f}"),
            ("Profit factor", lambda s: f"{s['pf']:.2f}"), ("Max drawdown (R)", lambda s: f"{s['dd']:.1f}"),
            ("BUY net R", lambda s: f"{s['buy_net']:+.1f}"), ("SELL net R", lambda s: f"{s['sell_net']:+.1f}"),
            ("Win/loss streak", lambda s: f"{s['max_win']}/{s['max_loss']}")]
    log(f"{'Metric':<20}" + "".join(f"{k:>12}" for k in keys))
    for name, fn in rows:
        log(f"{name:<20}" + "".join(f"{fn(summ[k]):>12}" for k in keys))
    all_modes = sorted({m for k in keys for m in trades[k]["mode"].unique()})
    for label, col, order in (("Setup net R (trades)", "mode", all_modes), ("Timeframe net R (trades)", "tf", TFS)):
        log(f"\n{label}")
        for o in order:
            log(f"  {o:<18}" + "".join(f"{cell(trades[k][trades[k][col] == o]):>12}" for k in keys))

    if split is not None:
        log("\n" + "=" * 78)
        log(f" SPLIT AT {split:%Y-%m-%d}")
        log("=" * 78)
        log(f"{'ver':<5}{'period':<8}{'trades':>7}{'win%':>7}{'netR':>8}{'PF':>6}{'avgR':>8}{'maxDD':>7}")
        for k in keys:
            for name, part in (("before", trades[k][trades[k].time < split]), ("after", trades[k][trades[k].time >= split])):
                s2 = summarize(part)
                log(f"{k:<5}{name:<8}{s2['trades']:>7}{s2['win']:>7.1f}{s2['net']:>+8.1f}{s2['pf']:>6.2f}{s2['avg']:>+8.3f}{s2['dd']:>7.1f}")

    for code, label in (("Q", "QUARTER"), ("M", "MONTH")):
        log("\n" + "=" * 78)
        log(f" NET R BY {label} (trades)")
        log("=" * 78)
        per = {k: pd.to_datetime(trades[k].time).dt.to_period(code).astype(str) for k in keys}
        allp = sorted({p for k in keys for p in per[k]})
        log(f"{label.lower():<9}" + "".join(f"{k:>14}" for k in keys))
        for p in allp:
            log(f"{p:<9}" + "".join(f"{cell(trades[k][per[k] == p]):>14}" for k in keys))
        log("  positive: " + " | ".join(
            f"{k} {int((trades[k].groupby(per[k]).R.sum() > 0).sum())}/{per[k].nunique()}" for k in keys))

    log("\n Concentration: net R with the best 1 / 3 / 5 trades removed")
    for k in keys:
        R = trades[k].R.sort_values(ascending=False).to_numpy()
        log(f"   {k}: net {R.sum():+.1f} | w/o top1 {R[1:].sum():+.1f} | w/o top3 {R[3:].sum():+.1f} | w/o top5 {R[5:].sum():+.1f}")
    log("\n Bootstrap 95% CI of average R per trade (10,000 resamples, fixed seed)")
    for k in keys:
        lo, hi, p = bootstrap(trades[k].R.to_numpy())
        log(f"   {k}: {trades[k].R.mean():+.3f} [{lo:+.3f}, {hi:+.3f}]  P(avg>0) {p:.0%}")

    with open(f"{OUT}/comparison_report.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(LINES))
    log(f"\nSaved: {OUT}/comparison_report.txt and {OUT}/trades_<version>.csv")


if __name__ == "__main__":
    main()
