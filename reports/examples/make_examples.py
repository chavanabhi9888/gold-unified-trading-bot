"""Real-data examples of P6 / P9b trades (read-only: reproduced trade lists + M15/H1/D1 history). Draws the day chart of each trade."""
import pandas as pd, numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
RAW = r"C:\Users\user\OneDrive\Desktop\gold_edge_scanner\data\raw"
TR = r"C:\GOLD_UNIFIED\work\repro_p6\offline_out2"
OUT = r"C:\GOLD_UNIFIED\reports\examples"
rd = lambda tf: pd.read_csv(rf"{RAW}\{tf}.csv.gz", parse_dates=["time"]).sort_values("time").reset_index(drop=True)
m15, h1, d1 = rd("M15"), rd("H1"), rd("D1")
tr = {v: pd.read_csv(rf"{TR}\trades_{v}.csv", parse_dates=["time", "exit_time"]) for v in ("P6", "P9b")}
def atr(df, n=14):
    pc = df.close.shift(1); t = pd.concat([df.high-df.low, (df.high-pc).abs(), (df.low-pc).abs()], axis=1).max(axis=1); return t.ewm(alpha=1/n, adjust=False).mean()
m15["atr"] = atr(m15); m15["vma"] = m15.tick_volume.rolling(20).mean().shift(1)
for d, tf in ((h1, 60), (d1, 1440)):
    d["ema"] = d.close.ewm(span=200, adjust=False).mean(); d["close_time"] = d.time + pd.Timedelta(minutes=tf)

EX = [("P6", "2025-01-23 11:15", "P6 winner (P9b skipped it)"), ("P6", "2025-01-24 15:00", "P6 loser (P9b skipped it)"),
      ("P9b", "2025-02-05 04:00", "P9b winner (P6 did not trade it)"), ("P9b", "2025-02-07 16:15", "P9b loser (P6 also traded it)")]
facts = []
for k, (v, ts, title) in enumerate(EX, 1):
    t = tr[v][tr[v].time == pd.Timestamp(ts)].iloc[0]
    i = int(m15.index[m15.time == t.time][0]); sig = m15.loc[i]
    ct = t.time + pd.Timedelta(minutes=15)
    h = h1[h1.close_time <= ct].iloc[-1]; dd = d1[d1.close_time <= ct].iloc[-1]
    in9 = bool(((tr["P9b"].time == t.time)).any()); in6 = bool(((tr["P6"].time == t.time)).any())
    f = dict(n=k, strat=v, time=str(t.time), side=t.side, mode=t["mode"], level_tf=t.tf, level=t.level, signal_open=sig.open, high=sig.high, low=sig.low, close=sig.close, entry=t.entry, sl=t.sl, tp=t.tp, risk=t.risk, rr=t.rr,
             atr=round(sig.atr, 2), risk_over_atr=round(t.risk / sig.atr, 2), vol_x=round(sig.tick_volume / sig.vma, 2), close_pos=round((sig.close - sig.low) / (sig.high - sig.low), 2), h1_close=h.close, h1_ema200=round(h.ema, 1),
             d1_close=dd.close, d1_ema200=round(dd.ema, 1), exit=str(t.exit_time), bars=int(t.bars_held), result=t.result, R=t.R, taken_by_p6=in6, taken_by_p9b=in9)
    facts.append(f)
    day = m15[(m15.time >= t.time.normalize()) & (m15.time < t.time.normalize() + pd.Timedelta(days=1))].reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(13, 6.5)); x = np.arange(len(day))
    for xi, r in zip(x, day.itertuples()):
        c = "#16a34a" if r.close >= r.open else "#dc2626"
        ax.plot([xi, xi], [r.low, r.high], color=c, lw=1); ax.add_patch(Rectangle((xi - .35, min(r.open, r.close)), .7, max(abs(r.close - r.open), .05), color=c))
    xs = int(day.index[day.time == t.time][0]); xe = int(day.index[day.time == t.exit_time][0]) if (day.time == t.exit_time).any() else len(day) - 1
    ax.axhspan(t.level - 0.3 * sig.atr, t.level + 0.3 * sig.atr, color="#2563eb", alpha=.15, label=f"{t.tf} support zone {t.level:.2f}")
    ax.axhline(t.level, color="#2563eb", lw=.8, ls=":")
    ax.hlines(t.tp, xs, xe + 1, color="#16a34a", lw=1.6); ax.hlines(t.sl, xs, xe + 1, color="#dc2626", lw=1.6); ax.hlines(t.entry, xs, xe + 1, color="#111", lw=1.2)
    ax.axvspan(xs + .5, xe + .5, color="#f59e0b", alpha=.10)
    ax.annotate(f"TP {t.tp:.2f}  (+{t.rr:.2f}R)", (xe + 1, t.tp), fontsize=9, color="#166534", va="bottom", ha="right")
    ax.annotate(f"SL {t.sl:.2f}  (risk {t.risk:.2f})", (xe + 1, t.sl), fontsize=9, color="#991b1b", va="top", ha="right")
    ax.annotate(f"ENTRY {t.entry:.2f}", (xs, t.entry), fontsize=9, xytext=(xs - 12, t.entry + .4 * t.risk), arrowprops=dict(arrowstyle="->"))
    ex = t.tp if t.result == "WIN" else t.sl
    ax.plot([xe], [ex], marker="*", ms=16, color="#f59e0b", mec="k"); ax.annotate(f"EXIT {t.result} {t.R:+.2f}R\n{t.exit_time:%H:%M}", (xe, ex), xytext=(xe + 1.5, ex), fontsize=9)
    ax.plot([xs], [sig.low], marker="^", ms=11, color="#2563eb")
    ax.set_xticks(x[::4]); ax.set_xticklabels([f"{d:%H:%M}" for d in day.time[::4]], rotation=60, fontsize=8)
    pad = max(t.risk, 3); ax.set_ylim(min(day.low.min(), t.sl) - 1, max(day.high.max(), t.tp) + 1)
    ax.set_title(f"#{k} {title}: {v} {t.side} {t['mode']} on {t.time:%Y-%m-%d} (server time, M15 candles)", fontsize=12); ax.grid(alpha=.2); ax.legend(loc="upper left", fontsize=8)
    fig.tight_layout(); fig.savefig(rf"{OUT}\example_{k}_{v}_{t.time:%Y%m%d}.png", dpi=110); plt.close(fig)
pd.DataFrame(facts).to_csv(rf"{OUT}\examples_facts.csv", index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)
print(pd.DataFrame(facts).T.to_string())
