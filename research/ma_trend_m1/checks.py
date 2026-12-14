"""Random trades of the MAIN version rebuilt with separate code, and example charts picked at random (not by result)."""
import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

import backtest as bt  # noqa: E402  (only load() is used)

m1 = bt.load()
T, O, H, L, C, SP = m1.time.to_numpy(), *(m1[k].to_numpy(float) for k in ("open", "high", "low", "close", "spread"))
fast, slow = m1.close.rolling(9).mean().to_numpy(), m1.close.rolling(21).mean().to_numpy()
pc = m1.close.shift(1)
atr = pd.concat([m1.high - m1.low, (m1.high - pc).abs(), (m1.low - pc).abs()], axis=1).max(axis=1).ewm(alpha=1 / 14, adjust=False).mean().to_numpy()
diff = fast - slow
is_cross = np.r_[False, ((diff[1:] > 0) & (diff[:-1] <= 0)) | ((diff[1:] < 0) & (diff[:-1] >= 0))]


def passes(i, side):
    er = abs(C[i] - C[i - 20]) / np.abs(np.diff(C[i - 20:i + 1])).sum()
    return (side * (fast[i] - fast[i - 5]) > 0 and side * (slow[i] - slow[i - 5]) >= 0.25 * atr[i] and side * diff[i] >= 0.25 * atr[i] and er >= 0.30)


trades = pd.read_csv(bt.OUT / "trades_main_version.csv", parse_dates=["entry_time", "exit_time"])
bad = 0
sample = trades.sample(500, random_state=5)
for _, x in sample.iterrows():
    a = int(np.searchsorted(T, x.entry_time.to_datetime64()))
    i, d = a - 1, int(x.side)
    back = next(k for k in range(i, i - 11, -1) if is_cross[k])
    ok = (d * diff[back] > 0 and passes(i, d) and not any(passes(q, d) for q in range(back, i)) and all(d * diff[q] > 0 for q in range(back, i + 1)) and is_cross[back - 30:back].sum() <= 1)
    fill = O[a] + SP[a] + .10 if d > 0 else O[a] - .10
    first = L[i - 9:i + 1].min() - .01 if d > 0 else H[i - 9:i + 1].max() + .01 + SP[i]
    dist = d * (fill - first)
    target, level, best, moved, j = fill + d * 2 * (dist + .10), first, None, False, a
    while True:
        o, h, l = (O[j], H[j], L[j]) if d > 0 else (O[j] + SP[j], H[j] + SP[j], L[j] + SP[j])
        if (l <= level) if d > 0 else (h >= level):
            raw = o if j > a and d * (o - level) < 0 else level
            out, why = raw - d * .10, "trailed stop" if moved else "first stop"
            break
        if (h >= target) if d > 0 else (l <= target):
            out, why = target, "target"
            break
        reach = h if d > 0 else l
        best = reach if best is None else (max(best, reach) if d > 0 else min(best, reach))
        if d * (best - d * dist - level) > 1e-9:
            level, moved = best - d * dist, True
        j += 1
    if not ok or why != x.rule or T[j] != x.exit_time.to_datetime64() or abs(d * (out - fill) - x.net) > 1e-6 or abs(first - x.stop) > 1e-6:
        bad += 1
print(f"independent rebuild: {len(sample)} random main-version trades, mismatches {bad}")


def chart(ax, centre, side, title, entry=None):
    a, z = centre - 40, centre + 35
    x = np.arange(z - a)
    for n, k in enumerate(range(a, z)):
        colour = "#00c853" if C[k] >= O[k] else "#d50000"
        ax.plot([n, n], [L[k], H[k]], color=colour, lw=0.8)
        ax.add_patch(plt.Rectangle((n - 0.32, min(O[k], C[k])), 0.64, max(abs(C[k] - O[k]), 0.01), color=colour))
    ax.plot(x, fast[a:z], color="#1565c0", lw=1.4, label="9")
    ax.plot(x, slow[a:z], color="#ef6c00", lw=1.4, label="21")
    ax.axvline(centre - a, color="grey", ls=":", lw=1)
    if entry is not None:
        ax.annotate("entry", (entry - a, O[entry]), xytext=(0, -28 if side > 0 else 22), textcoords="offset points", ha="center", arrowprops=dict(arrowstyle="->"))
    ax.set_title(title, fontsize=10)
    ax.set_xticks([0, centre - a, z - a - 1])
    ax.set_xticklabels([pd.Timestamp(T[k]).strftime("%d %b %Y %H:%M") for k in (a, centre, z - 1)], fontsize=8)
    ax.legend(loc="upper left", fontsize=8)


rng = np.random.default_rng(11)
y2022 = trades[trades.entry_time.dt.year == 2022]
fig, axes = plt.subplots(3, 2, figsize=(15, 12))
for col, (d, word) in enumerate(((1, "BUY"), (-1, "SELL"))):
    pool = y2022[y2022.side == d]
    for row, pick in enumerate(rng.choice(len(pool), 2, replace=False)):
        x = pool.iloc[pick]
        a = int(np.searchsorted(T, x.entry_time.to_datetime64()))
        chart(axes[row][col], a - 1, d, f"ACCEPTED {word} (random example; this trade made ${x.net:+.2f})", entry=a)
crosses = np.flatnonzero(is_cross & (m1.time.dt.year == 2022).to_numpy())
tangled = [k for k in crosses if is_cross[k - 30:k].sum() >= 3]
for col, k in enumerate(rng.choice(tangled, 2, replace=False)):
    chart(axes[2][col], int(k), 1, "REJECTED: lines tangled (random example). Dotted line = the cross")
fig.suptitle("SIDEWAYS FILTER, M1, 2022. Server time. Dotted line = signal candle", fontsize=12)
fig.tight_layout()
fig.savefig(bt.OUT / "filter_examples.png", dpi=95)
print("chart saved")
