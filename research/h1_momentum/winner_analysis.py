"""What is common in the V1 BUY winners? 1H / 4H / 1D, only candles finished when the signal closed. Winners (3R) are compared with stopped losers. Descriptive research only.
Writes reports/h1_momentum/REPORT_winners.md. Chance check: with this many features some differ by luck, so the winner / loser labels are shuffled 5,000 times (whole signals) and the LARGEST gap over all
features is kept each time; a real gap should beat the 95th percentile of that."""
import numpy as np
import pandas as pd

import backtest as b
import backtest_trailing as t
import backtest_volume10 as v

SPAN = {"1H": pd.Timedelta(hours=1), "4H": pd.Timedelta(hours=4), "1D": pd.Timedelta(days=1)}
BREAK_N = {"1H": 24, "4H": 20, "1D": 20}


def features(d, tf):
    """Per candle: yes/no features and numbers, each using that candle and earlier ones only."""
    c, vol = d.close, d.tick_volume.astype(float)
    sma10, sma20 = c.rolling(10).mean(), c.rolling(20).mean()
    ema20, ema50, ema200 = (c.ewm(span=n, adjust=False).mean() for n in (20, 50, 200))
    prev = c.shift()
    atr = pd.concat([d.high - d.low, (d.high - prev).abs(), (d.low - prev).abs()], axis=1).max(axis=1).ewm(alpha=1 / 14, adjust=False).mean()
    n = BREAK_N[tf]
    up_break = c > d.high.rolling(n).max().shift(1)
    down_break = c < d.low.rolling(n).min().shift(1)
    turned_up = (ema20 > ema50) & ~(ema20 > ema50).shift(1, fill_value=False)
    crossed20 = (c > sma20) & ~(c > sma20).shift(1, fill_value=False)
    yes = {
        "close above the 10-candle average": c > sma10,
        "close above the 20-candle average": c > sma20,
        "volume above the 10-candle average": vol > vol.rolling(10).mean().shift(1),
        "volume above the 20-candle average": vol > vol.rolling(20).mean().shift(1),
        "volume rising (last 10 more than the 10 before)": vol.rolling(10).mean() > vol.rolling(10).mean().shift(10),
        "trend up: 20 EMA above 50 EMA": ema20 > ema50,
        "price above the 200 EMA": c > ema200,
        "20-candle average rising": sma20 > sma20.shift(5),
        "trend change: 20 EMA crossed above 50 EMA in last 10": turned_up.astype(float).rolling(10).max() > 0,
        "trend change: price crossed above 20 average in last 10": crossed20.astype(float).rolling(10).max() > 0,
        f"earlier UP breakout ({n}-candle high) in the 20 before": up_break.astype(float).shift(1).rolling(20).max() > 0,
        f"earlier DOWN breakout ({n}-candle low) in the 20 before": down_break.astype(float).shift(1).rolling(20).max() > 0,
        "last 10 candles: 6 or more green": (c > d.open).astype(float).rolling(10).sum() >= 6,
        "quiet before: candle size last 10 smaller than last 20": (d.high - d.low).rolling(10).mean().shift(1) < (d.high - d.low).rolling(20).mean().shift(1),
    }
    numbers = {"volume of last candle / 10-candle average": vol / vol.rolling(10).mean().shift(1), "price change over last 20 candles, in ATR": (c - c.shift(20)) / atr}
    return pd.DataFrame(yes), pd.DataFrame(numbers)


def main():
    read = lambda tf: pd.read_csv(b.RAW / f"{tf}.csv.gz", parse_dates=["time"]).sort_values("time").reset_index(drop=True)
    h1, m5, h4, d1 = read("H1"), read("M5"), read("H4"), read("D1")
    h1 = h1[h1.time >= m5.time.iloc[0]].reset_index(drop=True)
    base = t.run(h1, b.market(h1, m5, b.COSTS[0]), v.signals(h1, "V1")[0], "Keep")
    assert len(base) == 988
    closes = (h1.time.to_numpy()[base.i] + np.timedelta64(1, "h"))
    yes_all, num_all = [], []
    for tf, d in (("1H", h1), ("4H", h4), ("1D", d1)):
        yes, num = features(d, tf)
        ends = (d.time + SPAN[tf]).to_numpy()
        row = np.searchsorted(ends, closes, side="right") - 1          # last candle that had finished when the signal candle closed
        assert (row >= 50).all() and (ends[row] <= closes).all()
        if tf == "1H":
            assert (row == base.i.to_numpy()).all()
        yes_all.append(yes.iloc[row].reset_index(drop=True).rename(columns=lambda k: f"{tf}|{k}"))
        num_all.append(num.iloc[row].reset_index(drop=True).rename(columns=lambda k: f"{tf}|{k}"))
    yes, num = pd.concat(yes_all, axis=1).astype(bool), pd.concat(num_all, axis=1)
    win, loss = (base.rule == "target").to_numpy(), (base.rule == "stop").to_numpy()
    use = win | loss
    X, y = yes[use].to_numpy(float), win[use]
    share_w, share_l = 100 * X[y].mean(0), 100 * X[~y].mean(0)
    rng = np.random.default_rng(20261127)
    largest = []
    for _ in range(5000):
        s = rng.permutation(y)
        largest.append(np.abs(100 * X[s].mean(0) - 100 * X[~s].mean(0)).max())
    needed = float(np.percentile(largest, 95))
    years = base.signal_time.dt.year.to_numpy()[use]
    rows = []
    for k, name in enumerate(yes.columns):
        have, lack = X[:, k] == 1, X[:, k] == 0
        per = []
        for _, a, z in b.PERIODS:
            m = (years >= int(a)) & (years <= int(z))
            per.append(100 * (X[m & y, k].mean() - X[m & ~y, k].mean()))
        rows.append(dict(tf=name.split("|")[0], feature=name.split("|")[1], winners=share_w[k], losers=share_l[k], gap=share_w[k] - share_l[k],
                         with_it=100 * y[have].mean() if have.any() else np.nan, without=100 * y[lack].mean() if lack.any() else np.nan, per=per))
    L = ["# What is common in the winning trades?", "", f"V1 BUY, 2014 to 20 Nov 2026: {win.sum()} winners (3R) against {loss.sum()} stopped losers ({(~use).sum()} time exits left out).",
         f"Of these trades {100 * y.mean():.1f}% were winners. A strategy needs about 25% 3R winners to break even before time exits.",
         f"Chance check: with {len(yes.columns)} features, luck alone gives a largest gap of up to {needed:.1f} points (95% of shuffles).", ""]
    for tf in SPAN:
        L += [f"## {tf}", "", "| Feature | winners with it % | losers with it % | gap | win rate with it % | without % | gap by period 14-17 / 18-22 / 23-26 |", "|---|---|---|---|---|---|---|"]
        for r in sorted((r for r in rows if r["tf"] == tf), key=lambda r: -r["winners"]):
            L.append(f"| {r['feature']} | {r['winners']:.0f} | {r['losers']:.0f} | {r['gap']:+.1f} | {r['with_it']:.0f} | {r['without']:.0f} | {' / '.join(f'{x:+.0f}' for x in r['per'])} |")
        L.append("")
    L += ["## Numbers (median)", "", "| Measure | winners | losers |", "|---|---|---|"]
    L += [f"| {k.replace('|', ': ')} | {num[k][win].median():.2f} | {num[k][loss].median():.2f} |" for k in num.columns]
    best = max(rows, key=lambda r: abs(r["gap"]))
    L += ["", f"Largest gap found: {best['tf']} {best['feature']}: {best['gap']:+.1f} points. Beyond luck (needs more than {needed:.1f}): {'YES' if abs(best['gap']) > needed else 'NO'}.",
          f"Features beyond luck: {', '.join(r['tf'] + ' ' + r['feature'] for r in rows if abs(r['gap']) > needed) or 'none'}.", ""]
    (b.ROOT / "reports" / "h1_momentum" / "REPORT_winners.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
