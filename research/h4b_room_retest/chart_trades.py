"""Chart: the two h4b losers of 10 Dec 2026 (live) next to the two skipped winners (replay), with the owner's saved levels. Writes reports/h4b_room_retest/trades_vs_levels.png."""
import json
from datetime import timedelta

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import run as R

UP, DOWN, TXT, TXT2, GRID, LEVEL, STOP, ENTRY = "#257de0", "#f47230", "#191919", "#666666", "#e6e6e6", "#6a4ce2", "#ec4647", "#191919"
IST = timedelta(hours=3, minutes=30)                                   # server (UTC+2) -> IST (UTC+5:30)
d = R.prepare(R.load())
hist = [json.loads(l) for l in open(R.ROOT / "data" / "manual_levels" / "history.jsonl", encoding="utf-8")]
for h in hist:
    h["t"] = pd.Timestamp(h["saved_utc"]).tz_convert("UTC").tz_localize(None)


def levels_at(server_t):
    utc = server_t.tz_localize(R.SERVER).tz_convert("UTC").tz_localize(None)
    return [h for h in hist if h["t"] <= utc][-1]["levels"]


def replay_exit(i, side):
    """Same rules as run.trade(), but returns (exit candle time, exit price, fill, first stop)."""
    o, h, l, atr = d.open.to_numpy(), d.high.to_numpy(), d.low.to_numpy(), d.atr.to_numpy()
    j, risk = i + 1, R.ATR_MULT * atr[i]
    fill = o[j] + side * R.SLIP + (R.SPREAD if side > 0 else 0.0)
    stop, tp, best = fill - side * risk, fill + side * R.TP_R * risk, fill
    first = stop
    for k in range(j, j + R.HOLD):
        ex = 0.0 if side > 0 else R.SPREAD
        worst, fav = (l[k] if side > 0 else h[k]) + ex, (h[k] if side > 0 else l[k]) + ex
        if (worst - stop) * side <= 0:
            return d.time.iat[k], stop - side * R.SLIP, fill, first
        if (fav - tp) * side >= 0:
            return d.time.iat[k], tp, fill, first
        best = max(best, fav) if side > 0 else min(best, fav)
        if (best - fill) * side >= risk:
            stop = max(stop, best - R.TRAIL * risk) if side > 0 else min(stop, best + R.TRAIL * risk)
            tp = max(tp, best + 2 * risk) if side > 0 else min(tp, best - 2 * risk)


S = pd.Timestamp
TRADES = [  # live trades from the MT5 history (server time)
    dict(title="LOSER  10 Dec 13:40 IST  SELL", sig=S("2026-12-10 10:05"), side=-1, entry=(S("2026-12-10 10:10:09"), 3759.41), stop=3769.75, exit=(S("2026-12-10 10:30:58"), 3769.80), pnl=-10.39, live=True,
         note="Sold $6 above your 3753 support.\nPrice bounced off it and hit the stop."),
    dict(title="LOSER  10 Dec 17:05 IST  BUY", sig=S("2026-12-10 13:30"), side=1, entry=(S("2026-12-10 13:35:10"), 3786.27), stop=3775.96, exit=(S("2026-12-10 14:10:21"), 3775.78), pnl=-10.49, live=True,
         note="Bought under your 3800 resistance\n(price had turned at 3790). Stop hit."),
    dict(title="WINNER  10 Dec 00:30 IST  SELL  (replay)", sig=S("2026-12-09 21:00"), side=-1, live=False,
         note="Your 3750 support was $1 below.\nPrice broke through 3750 and 3737."),
    dict(title="WINNER  10 Dec 20:10 IST  SELL  (replay)", sig=S("2026-12-10 16:40"), side=-1, live=False,
         note="Your 3754 support was $10 below.\nPrice broke through 3754 and 3736.\n(Live bot skipped it: news filter.)"),
]

fig, axes = plt.subplots(2, 2, figsize=(16, 10.5), dpi=110)
fig.patch.set_facecolor("white")
for ax, tr in zip(axes.flat, TRADES):
    i = int(d.index[d.time == tr["sig"]][0])
    if not tr["live"]:
        xt, xp, fill, first = replay_exit(i, tr["side"])
        tr.update(entry=(d.time.iat[i + 1], fill), stop=first, exit=(xt, xp), pnl=tr["side"] * (xp - fill))
    t0, t1 = tr["sig"] - timedelta(minutes=60), max(tr["exit"][0], tr["sig"]) + timedelta(minutes=45)
    w = d[(d.time >= t0) & (d.time <= t1)]
    x = (w.time + IST).to_numpy()
    width = np.timedelta64(3, "m")
    for xi, o, h, l, c in zip(x, w.open, w.high, w.low, w.close):
        col = UP if c >= o else DOWN
        ax.vlines(xi, l, h, color=col, lw=1)
        ax.bar(xi, max(abs(c - o), 0.05), bottom=min(o, c), width=width, color=col, edgecolor=col, linewidth=0)
    lo, hi = w.low.min(), w.high.max()
    et, ep = tr["entry"]
    xt, xp = tr["exit"]
    y0, y1 = min(lo, tr["stop"], xp) - 4, max(hi, tr["stop"], xp) + 4
    for v in levels_at(tr["sig"]):
        if y0 < v < y1:
            ax.axhline(v, color=LEVEL, lw=1.4, ls="--", alpha=0.9)
            ax.text(x[0], v, f" your level {v:.0f}", color=TXT, fontsize=9, va="bottom", ha="left")
    ax.axhline(tr["stop"], color=STOP, lw=1, ls=":")
    ax.text(x[len(x) // 4], tr["stop"], f"first stop {tr['stop']:.1f}", color=TXT, fontsize=9, va="bottom", ha="left")
    ax.scatter([et + IST], [ep], marker="v" if tr["side"] < 0 else "^", s=140, color=ENTRY, zorder=5)
    ax.annotate(f"{'SELL' if tr['side'] < 0 else 'BUY'} {ep:.2f}", (et + IST, ep), xytext=(8, 10 * -tr["side"]), textcoords="offset points", fontsize=10, color=TXT, weight="bold")
    ax.scatter([xt + IST], [xp], marker="X", s=120, color=ENTRY, zorder=5)
    ax.annotate(f"exit {xp:.2f}  ({tr['pnl']:+.2f} $)", (xt + IST, xp), xytext=(8, -14 * -tr["side"]), textcoords="offset points", fontsize=10, color=TXT)
    ax.set_title(tr["title"], loc="left", fontsize=12, color=TXT, weight="bold")
    ax.text(0.99, 0.02 if tr["side"] > 0 else 0.98, tr["note"], transform=ax.transAxes, ha="right", va="bottom" if tr["side"] > 0 else "top", fontsize=9.5, color=TXT2,
            bbox=dict(boxstyle="round,pad=0.4", fc="white", ec=GRID))
    ax.set_ylim(y0, y1)
    ax.grid(True, color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color("#bbbbbb")
    ax.tick_params(colors=TXT2, labelsize=9)
    ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%H:%M"))
    ax.set_xlabel("IST, 5-minute candles", fontsize=9, color=TXT2)

fig.suptitle("h4b: yesterday's two losers vs the two winners your levels rule would also skip", fontsize=14, color=TXT, x=0.01, ha="left", weight="bold")
fig.text(0.01, 0.945, "Blue candle = price up, orange = price down. Purple dashed = your saved levels at that time. Red dotted = first stop. ▼/▲ entry, X exit. Gold price, XM Standard feed.",
         fontsize=10, color=TXT2)
fig.tight_layout(rect=(0, 0, 1, 0.94))
out = R.ROOT / "reports" / "h4b_room_retest" / "trades_vs_levels.png"
fig.savefig(out, facecolor="white")
print(out)
