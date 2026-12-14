"""PLAN.md. READ-ONLY. python run.py -> reports/ma_early_loss_10d/REPORT.md (+ trades.csv, grid.csv)."""
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "dashboard_web")]
import MetaTrader5 as mt5  # noqa: E402
from extras import DEMO_SYMBOL, DEMO_TERMINAL  # noqa: E402
from gold_unified.lock import FileLock  # noqa: E402
from ma_demo import rules, sr  # noqa: E402

OUT = ROOT / "reports" / "ma_early_loss_10d"
OUT.mkdir(parents=True, exist_ok=True)
START = "2026-11-30"
BASE = dict(slip=0.12, delay=10)

# ------------------------------------------------------------------ data
with FileLock(ROOT / "work" / "mt5.lock", wait_s=30, ttl_s=200):
    assert mt5.initialize(path=DEMO_TERMINAL, timeout=15000), mt5.last_error()
    try:
        tk = mt5.copy_ticks_range(DEMO_SYMBOL["GOLD"], datetime(2026, 11, 29, tzinfo=timezone.utc), datetime.now(timezone.utc) + timedelta(hours=4), mt5.COPY_TICKS_ALL)
        rates = mt5.copy_rates_from_pos(DEMO_SYMBOL["GOLD"], mt5.TIMEFRAME_M1, 1, 20000)
    finally:
        mt5.shutdown()
tk = pd.DataFrame(tk)
tk = tk[(tk.bid > 0) & (tk.ask > 0)].reset_index(drop=True)
TMS, BID, ASK = tk.time_msc.to_numpy(np.int64), tk.bid.to_numpy(float), tk.ask.to_numpy(float)
cd = pd.DataFrame(rates).rename(columns={"tick_volume": "volume"})
cd["time"] = pd.to_datetime(cd["time"], unit="s")

db = sqlite3.connect(f"file:{(ROOT / 'data' / 'ma_demo_ledger.db').as_posix()}?mode=ro", uri=True)
T = pd.read_sql("select ticket,direction,open_time,open_price,sl_initial,sl_current,close_time,close_price,exit_reason,net_pnl from trades "
                "where strategy like 'MA_M1%' and status='CLOSED' and open_time>=? and open_time<'2026-12-07 04:00' order by open_time", db, params=(START,))
db.close()
T["open_utc"] = pd.to_datetime(T.open_time, utc=True).dt.tz_convert(None)
T["close_utc"] = pd.to_datetime(T.close_time, utc=True).dt.tz_convert(None)
T["initial"] = T.exit_reason.str.contains("initial stop", case=False)
assert len(T) == 72, len(T)


def ms(ts):
    return int(pd.Timestamp(ts).value // 1_000_000)


# the broker clock is UTC + h; find h from the tick prices at the entries
best = None
for h in (2, 3):
    hit = 0
    for _, r in T.iterrows():
        i = np.searchsorted(TMS, ms(r.open_utc) + h * 3600_000)
        w = slice(max(i - 3, 0), i + 4)
        px = ASK[w] if r.direction > 0 else BID[w]
        hit += bool(np.abs(px - r.open_price).min() < 0.35)
    best = (hit, h) if best is None or hit > best[0] else best
H = best[1]
print("broker clock = UTC +", H, "entries matched to a tick within 0.35:", best[0], "of 72")

# ------------------------------------------------------------------ per-trade tick series (from the entry tick up to the real close)
TR = []
for _, r in T.iterrows():
    s = np.searchsorted(TMS, ms(r.open_utc) + H * 3600_000)
    e = np.searchsorted(TMS, ms(r.close_utc) + H * 3600_000)
    d = float(r.direction)
    px = BID[s:e + 1] if d > 0 else ASK[s:e + 1]
    fl = d * (px - r.open_price)
    if r.initial:                                                             # the ledger close time is when the bot noticed; the real fill is the first tick through the stop
        through = np.flatnonzero(fl <= -abs(r.open_price - r.sl_initial))
        if len(through):
            e = s + int(through[0])
            px, fl = px[: through[0] + 1], fl[: through[0] + 1]
    t = (TMS[s:e + 1] - TMS[s]) / 1000.0
    # price after the close, to see recovery (60 minutes from the entry)
    e2 = np.searchsorted(TMS, TMS[s] + 3600_000)
    px2 = BID[s:e2] if d > 0 else ASK[s:e2]
    TR.append(dict(t=t, fl=fl, fl60=d * (px2 - r.open_price), t60=(TMS[s:e2] - TMS[s]) / 1000.0, tms=TMS[s:e + 1], sl_dist=abs(r.open_price - r.sl_initial), t_close=(TMS[e] - TMS[s]) / 1000.0 if e < len(TMS) else np.nan, n=len(fl)))

# ------------------------------------------------------------------ verification of the ledger against the ticks
ver = []
for k, r in T.iterrows():
    x = TR[k]
    ver.append(dict(ticket=r.ticket, ticks=x["n"], mfe=float(x["fl"].max()), mae=float(x["fl"].min()), end_fl=float(x["fl"][-1]), ledger_net=r.net_pnl, initial=r.initial,
                    held_s=x["t_close"], stop_ok=(abs(x["fl"].min()) <= 6.8 + 0.001) if r.initial else True,
                    close_gap=abs((r.direction * (r.close_price - r.open_price)) - x["fl"][-1])))
V = pd.DataFrame(ver)

# ------------------------------------------------------------------ sideways flags from candles closed before the entry
c = cd.close.astype(float)
e9, e21, cross = rules.averages(cd, 9, 21)
atr = sr.m1_atr(cd)
ctime = cd.time.to_numpy()
flags = []
for _, r in T.iterrows():
    when = np.datetime64(r.open_utc + timedelta(hours=H))
    i = int(np.searchsorted(ctime, when, side="right")) - 2                   # the last candle that was CLOSED before the entry candle's first tick; the signal candle itself
    a = float(atr.iloc[i])
    others = int((np.asarray(cross)[i - 20:i] != 0).sum())
    sgn = [others >= 1, abs(float(e21.iloc[i] - e21.iloc[i - 10])) < 0.5 * a, float(cd.high.iloc[i - 29:i + 1].max() - cd.low.iloc[i - 29:i + 1].min()) < 5 * a, abs(float(c.iloc[i] - c.iloc[i - 20])) < 1.5 * a]
    flags.append(sum(sgn))
T["sw_score"] = flags


# ------------------------------------------------------------------ the early-exit rule
def early(k, Tm, M, X, slip, delay):
    """(triggered, result, exit_seconds) for trade k; ticks before the evaluation time only."""
    x = TR[k]
    if x["sl_dist"] <= X + 1e-9:
        return False, None, None
    te = Tm * 60 + delay
    i = int(np.searchsorted(x["t"], te, side="left"))
    if i >= x["n"] - 1 or x["t"][i] >= x["t_close"]:
        return False, None, None                                          # closed by the existing rules before the rule could act
    mfe = float(x["fl"][:i].max()) if i > 0 else -1e9
    if mfe >= M:
        return False, None, None
    fl = x["fl"]
    if fl[i] <= -X:
        return True, float(fl[i]) - slip, float(x["t"][i])                 # already through the level: market close now
    j = np.flatnonzero(fl[i + 1:-1] <= -X)                                # -1: the last tick is the real close tick
    if len(j):
        j = i + 1 + int(j[0])
        return True, float(fl[j]) - slip, float(x["t"][j])
    return False, None, None


def run(model, slip=BASE["slip"], delay=BASE["delay"], only=None):
    """model = (min sideways score or 0, Tm, M, X). Returns per-trade result array and early-exit flags."""
    sw, Tm, M, X = model
    res, flag, when = T.net_pnl.to_numpy(float).copy(), np.zeros(len(T), bool), np.full(len(T), np.nan)
    for k in range(len(T)):
        if sw and T.sw_score[k] < sw:
            continue
        ok, r, s = early(k, Tm, M, X, slip, delay)
        if ok:
            res[k], flag[k], when[k] = r, True, s
    return res, flag, when


def metrics(res, flag, base, sub=None):
    m = np.ones(len(res), bool) if sub is None else sub
    x, b, f = res[m], base[m], flag[m]
    pos, neg = x[x > 0].sum(), -x[x <= 0].sum()
    c = np.cumsum(x)
    d = x - b
    prem = f & (b > 0) & (d < 0)
    saved = f & (b <= 0) & (d > 0)
    return dict(trades=int(m.sum()), early=int(f.sum()), net=float(x.sum()), per=float(x.mean()), win=float((x > 0).mean() * 100), pf=float(pos / neg) if neg > 0 else np.inf,
                dd=float((np.maximum.accumulate(c) - c).max()), gain=float(d.sum()), losses_reduced=int(saved.sum()), saved=float(d[saved].sum()),
                winners_cut=int(prem.sum()), lost=float(d[prem].sum()), worse=int((f & (d < 0)).sum()), better=int((f & (d > 0)).sum()))


base = T.net_pnl.to_numpy(float)
init = T.initial.to_numpy()
half1 = np.arange(len(T)) < 36
GRID = [(sw, tm, m, x) for sw in (0, 2, 3) for tm in (3, 5, 7, 10) for m in (1, 2, 3) for x in (2, 3)]
rows, store = [], {}
for g in GRID:
    res, flag, when = run(g)
    s30, _, _ = run(g, slip=0.30)[0], 0, 0
    d40 = run(g, delay=40)[0]
    store[g] = (res, flag, when)
    mt, m26, m46 = metrics(res, flag, base), metrics(res, flag, base, init), metrics(res, flag, base, ~init)
    h1, h2 = (res - base)[half1].sum(), (res - base)[~half1].sum()
    gain30, gain40 = (s30 - base).sum(), (d40 - base).sum()
    fail = mt["gain"] <= 0 or (m46["lost"] < 0 and -m46["lost"] > 0.5 * m26["saved"])
    passed = (not fail) and h1 > 0 and h2 > 0 and gain30 > 0 and gain40 > 0 and mt["dd"] <= metrics(base, np.zeros(72, bool), base)["dd"] + 1e-9
    rows.append(dict(model=("A" if g[0] == 0 else f"B(SW>={g[0]})"), T=g[1], M=g[2], X=g[3], early=mt["early"], reduced=m26["losses_reduced"], saved=m26["saved"], winners_cut=mt["winners_cut"], lost=mt["lost"], net=mt["net"], per=mt["per"],
                     win=mt["win"], pf=mt["pf"], dd=mt["dd"], gain=mt["gain"], gain_26=m26["gain"], gain_46=m46["gain"], half1=h1, half2=h2, gain_slip30=gain30, gain_delay40=gain40, verdict="FAIL" if fail else "PASS" if passed else "INCONCLUSIVE"))
G = pd.DataFrame(rows)
G.to_csv(OUT / "grid.csv", index=False)
mb = metrics(base, np.zeros(72, bool), base)
mb26, mb46 = metrics(base, np.zeros(72, bool), base, init), metrics(base, np.zeros(72, bool), base, ~init)

# recovery after hypothetical early exits (examples: model A, 5 min, MFE<2, -3)
def recovery(g):
    res, flag, when = store[g]
    out = dict(early=int(flag.sum()))
    back = [TR[k]["fl60"][TR[k]["t60"] >= when[k]].max() >= 0 for k in np.flatnonzero(flag) if len(TR[k]["fl60"])]
    out["price_back_to_entry_within_60min"] = int(sum(back))
    out["baseline_better"] = int(((base - res)[flag] > 0).sum())
    out["baseline_worse"] = int(((base - res)[flag] < 0).sum())
    out["baseline_win_among_early"] = int((base[flag] > 0).sum())
    return out


T["mfe_ticks"] = V.mfe
T.assign(result=base).drop(columns=["open_time", "close_time"]).to_csv(OUT / "trades.csv", index=False)

# ------------------------------------------------------------------ report
f2 = lambda v: f"{v:+.2f}"
L = ["# MA 1m: exit a stalled trade at -2 / -3 instead of -6 (exploratory, read-only)", "",
     "Plan (written before any result): `research/ma_early_loss_10d/PLAN.md`. Code: `research/ma_early_loss_10d/run.py`. Nothing in the bot, configuration, approval files or live folder was touched or generated.", "",
     "**Exploratory only: 72 trades. No significance and no profit claim.**", "", "## 1. Data check (72 closed trades, real ledger, real ticks)", "",
     f"- Ledger: 72 closed MA 1m trades, {T.open_utc.min():%d %b %H:%M} to {T.open_utc.max():%d %b %H:%M} UTC; {int(init.sum())} closed by the initial stop, {int((~init).sum())} by other rules. The open trade (2400121302) is excluded.",
     f"- Tick history: {len(TMS):,} real bid/ask ticks for the whole period (broker clock = UTC + {H}). Entry price matched a real tick within 0.35 on **{best[0]} of 72** trades.",
     f"- Ticks vs ledger: for the 26 initial-stop trades the worst price reached on ticks was {-V[V.initial].mae.max() if False else V[V.initial].mae.min():.2f} at worst (stop 6.00 plus gap/slip); ticks show the ledger's initial stops were hit on {int(V[V.initial].stop_ok.sum())} of {int(V.initial.sum())}. "
     f"Median gap between the ledger's close result and the last tick before the close: {V.close_gap.median():.2f}.",
     f"- Baseline result of the 72 trades (the real ledger): net **{mb['net']:+.2f} $**, {mb['per']:+.3f} per trade, win rate {mb['win']:.1f}%, PF {mb['pf']:.2f}, max drawdown {mb['dd']:.2f}.",
     f"  - 26 initial-stop trades: net {mb26['net']:+.2f} (average {mb26['per']:+.2f}).",
     f"  - 46 other trades: net {mb46['net']:+.2f} (average {mb46['per']:+.2f}), win rate {mb46['win']:.0f}%.", "",
     "How far the 26 initial-stop trades moved in our favour first (ticks): median best move "
     f"{V[V.initial].mfe.median():.2f}; best {V[V.initial].mfe.max():.2f}. The 46 other trades: median best move {V[~V.initial].mfe.median():.2f}; trades whose best move stayed under +1: "
     f"{int((V[~V.initial].mfe < 1).sum())}, under +2: {int((V[~V.initial].mfe < 2).sum())}, under +3: {int((V[~V.initial].mfe < 3).sum())}.", "",
     "## 2. Rule used (all models)", "",
     "At entry + T minutes (+10 s bot delay): if the best profit so far (MFE, from earlier ticks only) is below M, the trade may only lose X. If it is already down X or more, it is closed at market at that tick (BUY at bid, SELL at ask, minus slippage 0.12); otherwise a stop at -X is set and the first tick through it closes the trade at that tick's real price (a gap is a gap) minus 0.12. The existing stop is never widened. If the existing rules closed the trade first, the real result stands. Spread = real ask - bid; commission 0.", "",
     "## 3. Results: every model (baseline = real ledger)", "",
     "Gain = model result minus baseline result, in $ at 0.01 lot, summed over 72 trades. 'Reduced' = initial-stop losses made smaller; 'cut' = trades that ended positive in the baseline but were closed early.", "",
     "| model | T min | MFE below | exit at | early exits | stop losses reduced | $ saved | winners cut | $ lost | net $ | per trade | win % | PF | max DD | **gain vs baseline** | gain on 26 | gain on 46 | gain 1st half | gain 2nd half | gain slip 0.30 | gain delay 40 s | verdict |",
     "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
     f"| baseline | - | - | -6 | 0 | 0 | 0 | 0 | 0 | {mb['net']:+.2f} | {mb['per']:+.3f} | {mb['win']:.1f} | {mb['pf']:.2f} | {mb['dd']:.1f} | 0 | 0 | 0 | 0 | 0 | 0 | 0 | - |"]
for _, r in G.iterrows():
    L.append(f"| {r.model} | {r['T']} | +{r.M} | -{r.X} | {r.early} | {r.reduced} | {r.saved:+.1f} | {r.winners_cut} | {r.lost:+.1f} | {r.net:+.1f} | {r.per:+.3f} | {r.win:.1f} | {r.pf:.2f} | {r.dd:.1f} | **{r.gain:+.1f}** | {r.gain_26:+.1f} | {r.gain_46:+.1f} | "
             f"{r.half1:+.1f} | {r.half2:+.1f} | {r.gain_slip30:+.1f} | {r.gain_delay40:+.1f} | {r.verdict} |")
cnt = G.verdict.value_counts().to_dict()
L += ["", f"Verdict count over {len(G)} models: {cnt}. Model A = {int((G.model == 'A').sum())} models, B(SW>=2) = {int((G.model == 'B(SW>=2)').sum())}, B(SW>=3) = {int((G.model == 'B(SW>=3)').sum())}.", ""]
for name, mask in (("Model A", G.model == "A"), ("Model B (SW>=2)", G.model == "B(SW>=2)"), ("Model B (SW>=3)", G.model == "B(SW>=3)")):
    g = G[mask]
    L.append(f"- {name}: gain over baseline from {g.gain.min():+.1f} to {g.gain.max():+.1f} $ (median {g.gain.median():+.1f}); positive in {int((g.gain > 0).sum())} of {len(g)}; verdicts {g.verdict.value_counts().to_dict()}.")
bestA = G[G.model == "A"].sort_values("gain", ascending=False).iloc[0]
L += ["", "## 4. Looking closer (examples, not selected for use)", ""]
for title, g in (("Model A, 5 min, MFE below +2, exit -3", ("A", 5, 2, 3)), ("Model A, 3 min, MFE below +1, exit -2", ("A", 3, 1, 2)), ("Model A, 10 min, MFE below +3, exit -3", ("A", 10, 3, 3))):
    key = (0, g[1], g[2], g[3])
    rc = recovery(key)
    L.append(f"- {title}: {rc['early']} early exits; the baseline ended better for {rc['baseline_better']} of them and worse for {rc['baseline_worse']}; baseline winners among the early exits: {rc['baseline_win_among_early']}; "
             f"price came back to the entry level within 60 minutes after the exit in {rc['price_back_to_entry_within_60min']} cases.")
L += ["", f"Best model A by gain (shown only to describe the range, not a recommendation): T={bestA['T']}, M<{bestA.M}, X={bestA.X}: gain {bestA.gain:+.1f} $, {bestA.winners_cut} winners cut costing {bestA.lost:+.1f} $.", "",
      "## 5. Sideways detection (model B inputs)", ""]
for sc in (0, 1, 2, 3, 4):
    m = T.sw_score == sc
    if m.any():
        L.append(f"- sideways score {sc}: {int(m.sum())} trades, net {base[m].sum():+.1f} $, win rate {(base[m] > 0).mean() * 100:.0f}%, initial-stop losers {int(init[m].sum())}.")
L += ["", "## 6. Final decision", "",
      f"- **No model is classified as a proven improvement.** Verdict counts: {cnt}. A PASS here would only mean 'positive in this sample under every pre-set test'; it would not mean significant or profitable.",
      "- Read the table by the columns **gain on 26** (what the early exit saves on initial-stop trades) against **gain on 46** (what it costs on the other trades): a rule that saves on the 26 but cuts winners in the 46 gives the money back.",
      "", "## 7. Limits and what more data is needed", "",
      "- 72 trades over 7 trading days: one market mood (high volatility). The same grid on 2015-2022 candles would give 100,000+ trades, but candles hide the order of prices inside a minute, so tick data of past years would be needed for a trustworthy -2/-3 test (candles cannot say whether a -2 touch came before the +2 move).",
      "- The grid has 72 models on 72 trades: some will look good by luck. No parameter is chosen here.",
      "- The early exit is applied to each trade alone. In the live bot an earlier exit also changes what the bot can enter next (one side at a time, 40 a day); that effect is not simulated.",
      "- Baseline results are the real fills; early-exit fills are modelled from real ticks with an assumed slippage 0.12 (sensitivity 0.30) and a 10 s (40 s) delay. A real stop order can fill differently inside fast ticks.",
      "- The ledger's own stop levels differ a little in the first days (an earlier stop size); the rule never widens the existing stop."]
(OUT / "REPORT.md").write_text("\n".join(L) + "\n", encoding="utf-8")
print("\n".join(L[:40]))
