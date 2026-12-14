"""MA 1m scalp (MA_S1) tick backtest, last 10 days. READ-ONLY: reads MT5 candles/ticks and the ledger; writes only reports/ma_scalp_s1_10d/.
Rules (owner 7 Dec 2026): EMA 9/21 cross on closed M1; fill at the first tick 10 s after candle close (BUY ask, SELL bid); stop 2.00, target 4.00 (from fill);
best price >= +3.00 -> stop = best - 2.00 (never back); 60 candles max; one side at a time; max 40 trades/day. Exits use executable prices (BUY bid, SELL ask)."""
import sqlite3, sys
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "dashboard_web"), str(ROOT / "research" / "ma_early_protection")]
import core
import MetaTrader5 as mt5
from extras import DEMO_SYMBOL, DEMO_TERMINAL
from gold_unified.lock import FileLock
from ma_demo import rules
core.lower_priority()
OUT = ROOT / "reports" / "ma_scalp_s1_10d"
SYM = DEMO_SYMBOL["GOLD"]
DAYS = 10
with FileLock(ROOT / "work" / "mt5.lock", wait_s=30, ttl_s=600):
    assert mt5.initialize(path=DEMO_TERMINAL, timeout=15000), mt5.last_error()
    try:
        rates = mt5.copy_rates_from_pos(SYM, mt5.TIMEFRAME_M1, 1, 20000)
        d = pd.DataFrame(rates)
        last = int(d.time.iloc[-1]) + 60
        first = last - (DAYS * 86400)
        from datetime import datetime, timezone
        parts = []
        for s in range(first - 3600, last, 86400 // 2):                       # 12-hour chunks
            tk = mt5.copy_ticks_range(SYM, datetime.fromtimestamp(s, tz=timezone.utc), datetime.fromtimestamp(min(s + 86400 // 2, last + 4000), tz=timezone.utc), mt5.COPY_TICKS_ALL)
            if tk is not None and len(tk):
                parts.append(pd.DataFrame(tk)[["time_msc", "bid", "ask"]])
    finally:
        mt5.shutdown()
tk = pd.concat(parts).drop_duplicates("time_msc", keep="last").sort_values("time_msc")
tk = tk[(tk.bid > 0) & (tk.ask > 0)]
T = tk.time_msc.to_numpy() / 1000.0; B = tk.bid.to_numpy(float); A = tk.ask.to_numpy(float)
print("ticks", len(T), "from", pd.to_datetime(T[0], unit="s"), "to", pd.to_datetime(T[-1], unit="s"))
dd = d[["time", "open", "high", "low", "close", "tick_volume"]].rename(columns={"tick_volume": "volume"}).copy()
dd["time"] = pd.to_datetime(dd["time"], unit="s")
e9, e21, cross = rules.averages(dd, 9, 21)
cross = np.asarray(cross); tm = d.time.to_numpy(np.int64)
idx = [i for i in np.flatnonzero(cross) if tm[i] + 60 >= first and tm[i] + 60 <= last - 3700 and i > 300]
print("crosses", len(idx))

def run(slip=0.12, lag=0.0, arm=3.0, trail=2.0, stop=2.0, tp=4.0, delay=10.0, cap=40, one_side=True):
    out, openx = [], []                                                  # openx: (exit_time, side)
    perday = {}
    for i in idx:
        s = int(cross[i]); tc = tm[i] + 60
        day = pd.Timestamp(tc, unit="s").date()
        if perday.get(day, 0) >= cap:
            continue
        k = int(np.searchsorted(T, tc + delay))
        if k >= len(T) - 2:
            continue
        if one_side and any(x > T[k] and sd != s for x, sd in openx):
            continue
        fill = A[k] if s > 0 else B[k]
        sl = fill - s * stop; best = fill; tpx = fill + s * tp; end = T[k] + 3600
        j1 = int(np.searchsorted(T, end))
        ex, why, pend, tex = None, "time", [], end                               # pend: trail updates waiting for lag
        for j in range(k + 1, min(j1 + 1, len(T))):
            px = B[j] if s > 0 else A[j]                                # executable exit price
            while pend and pend[0][0] <= T[j]:
                ns = pend.pop(0)[1]
                if s * (ns - sl) > 0.005: sl = ns
            if s * (px - sl) <= 0:
                ex, why = sl - s * slip if px_gap(px, sl, s) else px - s * slip, "stop" if s * (sl - fill) < 0 else "trail stop"; tex = T[j]; break
            if s * (px - tpx) >= 0:
                ex, why = tpx, "target"; tex = T[j]; break
            if s * (px - best) > 0:
                best = px
                if s * (best - fill) >= arm - 1e-9:
                    pend.append((T[j] + lag, round(best - s * trail, 2)))
                    if lag == 0:
                        ns = pend.pop(0)[1]
                        if s * (ns - sl) > 0.005: sl = ns
            if T[j] >= end:
                ex, why = px, "time"; break
        if ex is None:
            ex, why = (B[min(j1, len(T) - 1)] if s > 0 else A[min(j1, len(T) - 1)]), "time"
        pnl = s * (ex - fill) * 1.0                                      # USD per 1.00 price unit per 0.01 lot = 1.0
        out.append(dict(t=pd.Timestamp(T[k], unit="s"), side="BUY" if s > 0 else "SELL", fill=fill, exit=ex, pnl=pnl, why=why, dur=T[min(j1, len(T)-1)] - T[k] if why == "time" else None))
        openx.append((tex, s))
        perday[day] = perday.get(day, 0) + 1
    return pd.DataFrame(out)

def px_gap(px, sl, s):                                                  # price jumped past the stop: fill at the worse price, else at the stop
    return s * (px - sl) < -0.05

def stats(r):
    n = len(r); w = (r.pnl > 0).mean() if n else 0
    day = r.t.dt.date
    ds = r.groupby(day).pnl.sum()
    eq = r.pnl.cumsum(); dd_ = float((eq.cummax() - eq).max()) if n else 0
    u = ds.index.to_numpy(); v = ds.to_numpy(); rng = np.random.default_rng(7)
    pick = rng.integers(0, len(v), (4000, len(v))); bs = v[pick].sum(1)
    return dict(n=n, win=w, avg=r.pnl.mean(), total=r.pnl.sum(), best_day=ds.max(), worst_day=ds.min(), pos_days=int((ds > 0).sum()), days=len(ds), maxdd=dd_,
                ci=(float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))), avg_win=r.pnl[r.pnl > 0].mean(), avg_loss=r.pnl[r.pnl <= 0].mean())

# NOTE: tick price x 0.01 lot: 1.00 price move = 1.00 USD on this account (the project's earlier studies use the same unit)
V = {"base (slip 0.12, trail applied at once)": dict(), "no slippage": dict(slip=0.0), "slip 0.30": dict(slip=0.30), "trail lag 5 s": dict(lag=5.0), "trail lag 5 s + slip 0.30": dict(lag=5.0, slip=0.30),
     "entry delay 20 s": dict(delay=20.0), "stacking allowed both sides": dict(one_side=False)}
res = {k: run(**v) for k, v in V.items()}
base = res["base (slip 0.12, trail applied at once)"]
S = {k: stats(r) for k, r in res.items()}
L = ["# MA 1m scalp (MA_S1) backtest, last 10 days", "", "Read-only. Real broker ticks (bid/ask) from the demo terminal; EMA 9/21 crosses on closed M1 candles. Nothing was changed or traded.", "",
     f"Period: {pd.to_datetime(T[0], unit='s')} to {pd.to_datetime(T[-1], unit='s')} (server clock). Crosses found: {len(idx)}.", "",
     "Rules: stop 2.00, target 4.00, at +3.00 the stop trails 2.00 behind the best price, 60 candles, one side at a time, max 40 trades a day. Fill 10 s after candle close at ask (BUY) / bid (SELL). Profit is in dollars for 0.01 lot (1.00 price = $1.00).", "",
     "| Case | Trades | Win % | Avg $ | Total $ | Positive days | Worst day $ | Max drawdown $ | Total 95% range (by day) |", "|---|---|---|---|---|---|---|---|---|"]
for k, s in S.items():
    L.append(f"| {k} | {s['n']} | {s['win']*100:.0f} | {s['avg']:.2f} | {s['total']:.1f} | {s['pos_days']}/{s['days']} | {s['worst_day']:.1f} | {s['maxdd']:.1f} | {s['ci'][0]:.0f} to {s['ci'][1]:.0f} |")
b = S["base (slip 0.12, trail applied at once)"]
L += ["", "## Base case: how trades ended", "", "| Exit | Trades | Avg $ | Total $ |", "|---|---|---|---|"]
for w, g in base.groupby("why"):
    L.append(f"| {w} | {len(g)} | {g.pnl.mean():.2f} | {g.pnl.sum():.1f} |")
L += ["", f"Average win {b['avg_win']:.2f}, average loss {b['avg_loss']:.2f}. Win rate needed to break even with these averages: {abs(b['avg_loss'])/(b['avg_win']+abs(b['avg_loss']))*100:.0f}%.", "", "## By day (base)", "", "| Day | Trades | Total $ |", "|---|---|---|"]
for dday, g in base.groupby(base.t.dt.date):
    L.append(f"| {dday} | {len(g)} | {g.pnl.sum():.1f} |")
c = sqlite3.connect(f"file:{ROOT/'data'/'ma_demo_ledger.db'}?mode=ro", uri=True)
real = pd.read_sql("SELECT net_pnl, open_time FROM trades WHERE strategy='MA_M1' AND status!='OPEN' AND open_time>=?", c, params=(str(pd.to_datetime(T[0], unit='s') - pd.Timedelta(hours=2)),))
L += ["", "## For comparison: the real MA 1m demo (stop 6) in the same period", "", f"{len(real)} closed trades, total ${real.net_pnl.sum():.1f}, average ${real.net_pnl.mean():.2f}." if len(real) else "No closed MA 1m trades found.",
      "", "## Limits", "", "- 10 days is a small sample; the range column shows how wide the uncertainty is.", "- Ticks from the terminal can miss a few trigger ticks; the real broker may fill stops a little worse or better.",
      "- Daily loss stop ($60), spread filters and the live health checks are not simulated.", "- This is a simple replay, not a proof. It does not approve or change any bot."]
(OUT / "REPORT.md").write_text("\n".join(L), encoding="utf-8")
base.to_csv(OUT / "trades_base.csv", index=False)
print("\n".join(L))
