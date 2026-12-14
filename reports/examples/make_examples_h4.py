"""Real-data examples of forward_h4b and forward_h4pb trades (read-only). Signals: the frozen adapters' history output (work/h4b_hist.json, work/h4pb_hist.json). Path: real M1 candles after the signal.
Illustrative replay (NOT the project's research engine): entry = open of the bar after the signal (BUY at ask = bid + spread, SELL at bid), stop at the signal's stop, target = 3 x the stop distance from the fill,
stop first on a tie, BUY judged on the bid chart, SELL on the ask chart, time stop = close of the last bar of the frozen holding limit (H4B 96 M5 bars, H4PB 30 H4 bars)."""
import json, numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
RAW = r"C:\Users\user\OneDrive\Desktop\gold_edge_scanner\data\raw"; M1P = r"C:\EDGE_RETAIL\data\gold\GOLD_M1.parquet"; OUT = r"C:\GOLD_UNIFIED\reports\examples"
rd = lambda tf: pd.read_csv(rf"{RAW}\{tf}.csv.gz", parse_dates=["time"]).sort_values("time").reset_index(drop=True)
m5, h4 = rd("M5"), rd("H4")
def m1(a, b):
    d = pd.read_parquet(M1P, columns=["time_server", "open", "high", "low", "close", "spread"], filters=[("time_server", ">=", a), ("time_server", "<", b)])
    d["time"] = pd.to_datetime(d.pop("time_server")); d["spread"] = d["spread"] * 0.01; return d.sort_values("time").reset_index(drop=True)

def replay(side, t_open, sl_level_fn, hold_min, a):
    d = m1(t_open, t_open + pd.Timedelta(minutes=hold_min + 5)); d = d.iloc[:hold_min] if len(d) > hold_min else d
    o = d.iloc[0]; fill = o.open + (o.spread if side > 0 else 0.0)
    sl = sl_level_fn(fill); dist = abs(fill - sl); tp = fill + 3 * dist * side
    adj = d.spread if side < 0 else 0.0                                              # SELL judged on the ask chart
    hi, lo = (d.high.to_numpy(), d.low.to_numpy()) if side > 0 else ((d.high + adj).to_numpy(), (d.low + adj).to_numpy())
    cl = d.close.to_numpy() + (adj.to_numpy() if side < 0 else 0.0)
    for j in range(len(d)):
        hit_sl = (lo[j] <= sl) if side > 0 else (hi[j] >= sl); hit_tp = (hi[j] >= tp) if side > 0 else (lo[j] <= tp)
        if hit_sl: return fill, sl, tp, dist, d.time.iloc[j], sl, -1.0, "SL"
        if hit_tp: return fill, sl, tp, dist, d.time.iloc[j], tp, 3.0, "TP"
    px = cl[-1]; return fill, sl, tp, dist, d.time.iloc[-1], px, (px - fill) * side / dist, "TIME"

def candles(ax, df):
    for xi, r in enumerate(df.itertuples()):
        c = "#16a34a" if r.close >= r.open else "#dc2626"; ax.plot([xi, xi], [r.low, r.high], color=c, lw=1); ax.add_patch(Rectangle((xi - .35, min(r.open, r.close)), .7, max(abs(r.close - r.open), .02), color=c))

def draw(df, t_sig, t_in, t_out, fill, sl, tp, ex_px, res, R, title, fname, extra=None, step=6, fmt="%H:%M"):
    fig, ax = plt.subplots(figsize=(13, 6.5)); candles(ax, df); df = df.reset_index(drop=True)
    xs = int((df.time - t_in).abs().idxmin()); xe = int((df.time - t_out).abs().idxmin()); xg = int((df.time - t_sig).abs().idxmin())
    if extra: extra(ax, df)
    ax.hlines(tp, xs, xe + 1, color="#16a34a", lw=1.6); ax.hlines(sl, xs, xe + 1, color="#dc2626", lw=1.6); ax.hlines(fill, xs, xe + 1, color="#111", lw=1.2); ax.axvspan(xs - .5, xe + .5, color="#f59e0b", alpha=.10)
    ax.annotate(f"TP {tp:.2f} (+3R)", (xe + 1, tp), fontsize=9, color="#166534", va="bottom", ha="right"); ax.annotate(f"SL {sl:.2f} (risk {abs(fill - sl):.2f})", (xe + 1, sl), fontsize=9, color="#991b1b", va="top", ha="right")
    ax.annotate(f"ENTRY {fill:.2f}", (xs, fill), fontsize=9, xytext=(max(xs - 14, 0), fill + 0.5 * abs(fill - sl) * np.sign(tp - fill)), arrowprops=dict(arrowstyle="->"))
    ax.plot([xg], [df.close.iloc[xg]], marker="^" if tp > fill else "v", ms=11, color="#2563eb")
    ax.plot([xe], [ex_px], marker="*", ms=16, color="#f59e0b", mec="k"); ax.annotate(f"EXIT {res} {R:+.2f}R\n{t_out:%d %b %H:%M}", (xe, ex_px), xytext=(min(xe + 1.5, len(df) - 8), ex_px), fontsize=9)
    ax.set_xticks(range(0, len(df), step)); ax.set_xticklabels([f"{d:{fmt}}" for d in df.time[::step]], rotation=60, fontsize=8)
    lo_, hi_ = min(df.low.min(), sl), max(df.high.max(), tp); pad = 0.05 * (hi_ - lo_); ax.set_ylim(lo_ - pad, hi_ + pad); ax.set_title(title, fontsize=12); ax.grid(alpha=.2); fig.tight_layout(); fig.savefig(rf"{OUT}\{fname}", dpi=110); plt.close(fig)

facts = []
# ---------------- forward_h4b
hb = json.load(open(r"C:\GOLD_UNIFIED\work\h4b_hist.json"))["candidates"]
hb = [c for c in hb if c["bar_time"] >= "2025-03-01" and c["bar_time"] < "2026-11-01"]
done = {"WIN": 0, "LOSS": 0}; k = 5
for c in hb:
    side = c["side"]; t_sig = pd.Timestamp(c["bar_time"]); t_in = t_sig + pd.Timedelta(minutes=5)
    fill, sl, tp, dist, t_out, ex, R, res = replay(side, t_in, lambda f, c=c: c["sl"], 96 * 5, c)
    kind = "WIN" if res == "TP" else "LOSS" if res == "SL" else None
    if kind is None or done[kind] >= 1 or (kind == "LOSS" and done["WIN"] == 0): continue
    done[kind] += 1; day = m5[(m5.time >= t_sig.normalize()) & (m5.time < t_sig.normalize() + pd.Timedelta(days=1))]
    rng = (c["range_low"], c["range_high"])
    def extra(ax, df, c=c, t_sig=t_sig):
        ax.axhspan(c["range_low"], c["range_high"], color="#2563eb", alpha=.12, label=f"{c['session']} 1-hour range {c['range_low']:.2f}-{c['range_high']:.2f}"); ax.legend(loc="upper left", fontsize=8)
    draw(day, t_sig, t_in, t_out, fill, sl, tp, ex, res, R, f"#{k} forward_h4b {'BUY' if side > 0 else 'SELL'} {c['session']} range breakout on {t_sig:%Y-%m-%d} (server time, M5 candles)", f"example_{k}_H4B_{t_sig:%Y%m%d}.png", extra, 12)
    v = m5[m5.time == t_sig].iloc[0]
    facts.append(dict(n=k, strat="H4B", signal_bar=str(t_sig), side="BUY" if side > 0 else "SELL", session=c["session"], range=f"{rng[0]}-{rng[1]}", signal_close=c["close"], tick_vol_x=None, atr_m5=round(c["atr"], 2), entry=round(fill, 2), sl=round(sl, 2), tp=round(tp, 2), risk=round(dist, 2), exit=str(t_out), result=res, R=round(R, 2)))
    k += 1
    if sum(done.values()) == 2: break
# ---------------- forward_h4pb
hp = json.load(open(r"C:\GOLD_UNIFIED\work\h4pb_hist.json"))["candidates"]
hp = [c for c in hp if c["bar_time"] >= "2025-03-01" and c["bar_time"] < "2026-10-01"]
h4["e20"] = h4.close.ewm(span=20, adjust=False).mean(); h4["e50"] = h4.close.ewm(span=50, adjust=False).mean()
done = {"WIN": 0, "LOSS": 0}
for c in hp:
    side = c["side"]; t_sig = pd.Timestamp(c["bar_time"]); t_in = t_sig + pd.Timedelta(minutes=240)
    fill, sl, tp, dist, t_out, ex, R, res = replay(side, t_in, lambda f, c=c, s=side: f - s * c["sl_dist"], 30 * 240, c)
    kind = "WIN" if res == "TP" else "LOSS" if res == "SL" else None
    if kind is None or done[kind] >= 1 or (kind == "LOSS" and done["WIN"] == 0): continue
    done[kind] += 1
    win = h4[(h4.time >= t_sig - pd.Timedelta(days=6)) & (h4.time <= max(t_out, t_sig) + pd.Timedelta(days=3))].reset_index(drop=True)
    def extra(ax, df):
        ax.plot(range(len(df)), df.e20, color="#7c3aed", lw=1.3, label="EMA 20"); ax.plot(range(len(df)), df.e50, color="#0ea5e9", lw=1.3, label="EMA 50"); ax.legend(loc="upper left", fontsize=8)
    draw(win, t_sig, t_in, t_out, fill, sl, tp, ex, res, R, f"#{k} forward_h4pb {'BUY' if side > 0 else 'SELL'} EMA20/50 pullback, signal H4 candle {t_sig:%Y-%m-%d %H:%M} (server time, H4 candles)", f"example_{k}_H4PB_{t_sig:%Y%m%d}.png", extra, 6, "%d %b %H:00")
    r = h4[h4.time == t_sig].iloc[0]
    facts.append(dict(n=k, strat="H4PB", signal_bar=str(t_sig), side="BUY" if side > 0 else "SELL", ema20=round(r.e20, 2), ema50=round(r.e50, 2), signal_high=r.high, signal_low=r.low, signal_close=r.close, atr_h4=round(c["atr"], 2), entry=round(fill, 2), sl=round(sl, 2), tp=round(tp, 2), risk=round(dist, 2), exit=str(t_out), result=res, R=round(R, 2)))
    k += 1
    if sum(done.values()) == 2: break
pd.DataFrame(facts).to_csv(rf"{OUT}\examples_facts_h4.csv", index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40); print(pd.DataFrame(facts).T.to_string())
