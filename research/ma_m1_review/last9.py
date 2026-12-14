"""READ-ONLY review of the last 9 closed MA 1m demo trades: what the price did during each trade, after the exit, and what the market looked like at entry. No order, nothing in the bot changes."""
import sqlite3, sys
from datetime import datetime, timezone, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
R = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(R))
import numpy as np, pandas as pd, MetaTrader5 as mt5
from gold_unified.lock import FileLock

c = sqlite3.connect(f"file:{(R/'data'/'ma_demo_ledger.db').as_posix()}?mode=ro", uri=True); c.row_factory = sqlite3.Row
trades = [dict(r) for r in c.execute("select * from trades where strategy='MA_M1' and status='CLOSED' order by open_time desc limit 9")][::-1]
with FileLock(R / "work" / "mt5.lock", wait_s=180, ttl_s=300):
    assert mt5.initialize(path="C:/Program Files/XM Global MT5/terminal64.exe", timeout=30000), mt5.last_error()      # the account the trades were on
    try:
        mt5.symbol_select("GOLD.i#", True)
        m1 = pd.DataFrame(mt5.copy_rates_from_pos("GOLD.i#", mt5.TIMEFRAME_M1, 0, 9000))
    finally:
        mt5.shutdown()
m1["t"] = pd.to_datetime(m1.time, unit="s")
SRV, IST = ZoneInfo("Europe/Athens"), ZoneInfo("Asia/Kolkata")
srv = lambda s: pd.Timestamp(datetime.fromisoformat(s).astimezone(SRV).replace(tzinfo=None))
e9, e21 = m1.close.ewm(span=9, adjust=False).mean(), m1.close.ewm(span=21, adjust=False).mean()
pc = m1.close.shift(1)
atr = pd.concat([m1.high - m1.low, (m1.high - pc).abs(), (m1.low - pc).abs()], axis=1).max(axis=1).ewm(alpha=1 / 14, adjust=False).mean()
m5 = m1.set_index("t").resample("5min").agg({"close": "last"}).dropna()
m5f, m5s = m5.close.ewm(span=20, adjust=False).mean(), m5.close.ewm(span=50, adjust=False).mean()
sp = 0.26
rows = []
for k, t in enumerate(trades, 1):
    d, entry, sl0, tp = t["direction"], t["open_price"], t["sl_initial"], t["tp_initial"]
    o, x = srv(t["open_time"]), srv(t["close_time"])
    i = int(m1.index[m1.t <= o.floor("min")][-1])
    ex = 0.0 if d > 0 else sp
    fav = lambda part: (d * ((part.high if d > 0 else part.low + ex) - entry)).max() if len(part) else np.nan
    adv = lambda part: (-d * ((part.low if d > 0 else part.high + ex) - entry)).max() if len(part) else np.nan
    during = m1[(m1.t >= o.floor("min")) & (m1.t <= x.floor("min"))]
    after = m1[(m1.t > x.floor("min")) & (m1.t <= x + pd.Timedelta(minutes=60))]
    risk, reward = abs(entry - sl0), abs(tp - entry)
    sig = i - 1
    a = float(atr.iat[sig])
    run = d * (m1.close.iat[sig] - m1.close.iat[sig - 10])                      # how far price had already moved in the trade direction in the 10 candles before
    ext = d * (m1.close.iat[sig] - e21.iat[sig])
    eff = abs(m1.close.iat[sig] - m1.close.iat[sig - 30]) / max(m1.close.diff().abs().iloc[sig - 29:sig + 1].sum(), 1e-9)
    j = m5.index.searchsorted(o.floor("5min")) - 1
    trend5 = int(np.sign(m5f.iat[j] - m5s.iat[j]))
    crosses = int((np.sign(e9 - e21).iloc[sig - 59:sig + 1].diff().abs() > 0).sum())
    exit_gain = d * (t["close_price"] - entry)
    reach_tp_later = bool((fav(after) >= reward) if len(after) else False)
    print(f"#{k} {o.tz_localize(SRV).tz_convert(IST):%d-%b %H:%M} {'BUY ' if d > 0 else 'SELL'} | stop ${risk:.2f} target ${reward:.2f} | {t['exit_type']:15} net {t['net_pnl']:+.2f} | {len(during)} min")
    print(f"    in trade: best +{max(fav(during), 0):.2f}, worst -{max(adv(during), 0):.2f}")
    if t["net_pnl"] > 0:
        print(f"    after exit (60 min): price went another +{max(fav(after) - exit_gain, 0):.2f} in the trade direction, fell back to {-adv(after) - exit_gain:+.2f} from the exit")
    else:
        print(f"    after exit (60 min): came back to best {fav(after):+.2f} from entry ({'REACHED the target' if reach_tp_later else 'did not reach the target'}); went as far as -{adv(after):.2f} against")
    print(f"    entry: moved {run:+.2f} in the 10 min before ({run / a:+.1f} ATR) | {ext / a:+.1f} ATR from EMA21 | 5m trend {'WITH' if trend5 == d else 'AGAINST'} | crosses in last hour {crosses} | straightness {eff:.2f} | ATR {a:.2f}")
    rows.append(dict(win=t["net_pnl"] > 0, net=t["net_pnl"], trend=trend5 == d, run=run / a, ext=ext / a, eff=eff, crosses=crosses, mfe=max(fav(during), 0), mae=max(adv(during), 0), risk=risk, reward=reward, later_tp=reach_tp_later))
f = pd.DataFrame(rows)
print("\nSUMMARY: wins", int(f.win.sum()), "of", len(f), "| total", round(f.net.sum(), 2), "| average win", round(f.net[f.win].mean(), 2), "average loss", round(f.net[~f.win].mean(), 2))
print("with the 5m trend:", int(f.trend.sum()), "trades, won", int(f.win[f.trend].sum()), "| against:", int((~f.trend).sum()), "won", int(f.win[~f.trend].sum()))
print("winners' worst drawdown:", [round(v, 2) for v in f.mae[f.win]], "| losers' best profit before stop:", [round(v, 2) for v in f.mfe[~f.win]])
print("losers that reached the target within 60 min after:", int(f.later_tp[~f.win].sum()), "of", int((~f.win).sum()))

# ---------------- the same 9 entries with other exit rules (1-minute candles; stop checked first inside a candle; stops move only after a candle closes: rough)
def replay(t, v):
    d, entry = t["direction"], t["open_price"]
    risk = abs(entry - t["sl_initial"]); target = abs(t["tp_initial"] - entry)
    o = srv(t["open_time"]); part = m1[m1.t > o.floor("min")].head(240)
    stop, best, hit = -risk, 0.0, False                      # in price units of profit
    last = 0.0
    for _, r in part.iterrows():
        lo = d * ((r.low if d > 0 else r.high + sp) - entry); hi = d * ((r.high if d > 0 else r.low + sp) - entry); last = d * ((r.close if d > 0 else r.close + sp) - entry)
        if lo <= stop:
            return stop
        if not v.get("runner") and hi >= target:
            return target
        best = max(best, hi)
        if best >= v["start"]:
            stop = max(stop, v["lock"], best - v["trail"])
        if v.get("runner") and best >= target:               # the target is reached: do not close, secure most of it and let it run
            stop = max(stop, target - v["give"], best - v["after"])
    return last
VARIANTS = {"A now: exit at target, start 3.5 / trail 2.5": dict(start=3.5, lock=1.0, trail=2.5),
            "B move SL + TP: at target secure target-1, then 3 behind": dict(start=3.5, lock=1.0, trail=2.5, runner=True, give=1.0, after=3.0),
            "C same, wider before target (start 4 / trail 4)": dict(start=4.0, lock=1.0, trail=4.0, runner=True, give=1.0, after=3.0),
            "D exit at target, wider trail (start 4 / trail 4)": dict(start=4.0, lock=1.0, trail=4.0)}
print("\nexit rules on the same 9 entries (profit per trade, $):")
for name, v in VARIANTS.items():
    p = [replay(t, v) for t in trades]
    print(f"  {name:58s} " + " ".join(f"{x:+6.1f}" for x in p) + f" | total {sum(p):+6.1f} | wins {sum(x > 0 for x in p)}")
print("  actual                                                     " + " ".join(f"{t['net_pnl']:+6.1f}" for t in trades) + f" | total {sum(t['net_pnl'] for t in trades):+6.1f}")

sys.path.insert(0, str(R))
from ma_demo import sr as SR
def replay_new(t):
    d, entry = t["direction"], t["open_price"]
    risk = abs(entry - t["sl_initial"]); T = abs(t["tp_initial"] - entry)
    part = m1[m1.t > srv(t["open_time"]).floor("min")].head(240)
    stop, tp, best, last = entry - d * risk, entry + d * T, entry, 0.0
    for _, r in part.iterrows():
        lo = (r.low if d > 0 else r.high + sp); hi = (r.high if d > 0 else r.low + sp); last = (r.close if d > 0 else r.close + sp)
        if d * (lo - stop) <= 0: return d * (stop - entry)
        if d * (hi - tp) >= 0: return d * (tp - entry)
        best = max(best, hi) if d > 0 else min(best, hi)
        moved = SR.m1_target_trail(d, entry, T, best, stop, tp)
        if moved: stop, tp = moved
        else:
            new = SR.lock_stop(d, entry, best, stop)
            if new is not None: stop = new
    return d * (last - entry)
p = [replay_new(t) for t in trades]
print("  E applied rule (broker target until near, then move both)  " + " ".join(f"{x:+6.1f}" for x in p) + f" | total {sum(p):+6.1f} | wins {sum(x > 0 for x in p)}")
