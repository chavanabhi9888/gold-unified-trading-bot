"""Level bounce: break-and-retest entry and touch distance 4. PLAN.md (written before any result). READ-ONLY."""
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "dashboard_web")]
from ma_demo import bounce, sr  # noqa: E402

OUT = ROOT / "reports" / "sr_retest_touch4"
SP, CAP, SRV = 0.26, 4, 7200
RT_STRONG, RT_BARS, RT_NEAR, RT_BEYOND, RT_CANCEL = 3.0, 12, 1.0, 5.0, 5.0

# ------------------------------------------------------------------ M1 data (server time, bid)
CACHE = ROOT / "work" / "sr_retest_m1.parquet"
if CACHE.exists() and time.time() - CACHE.stat().st_mtime < 3 * 3600:
    m1 = pd.read_parquet(CACHE)
else:
    import MetaTrader5 as mt5
    from gold_unified.lock import FileLock
    with FileLock(ROOT / "work" / "mt5.lock", wait_s=30, ttl_s=300):
        assert mt5.initialize(path="C:/Program Files/XM Global MT5/terminal64.exe", timeout=15000)
        mt5.symbol_select("GOLD.i#", True)
        new = pd.DataFrame(mt5.copy_rates_from_pos("GOLD.i#", mt5.TIMEFRAME_M1, 1, 8000))
        mt5.shutdown()
    old = pd.read_parquet(ROOT / "work" / "ma_m5_3m_candles.parquet")
    m1 = pd.concat([old, new]).drop_duplicates("time", keep="last").sort_values("time")[["time", "open", "high", "low", "close"]].reset_index(drop=True)
    m1.to_parquet(CACHE)
t1 = m1.time.to_numpy(np.int64); O, H, L, C = (m1[c].to_numpy(float) for c in ("open", "high", "low", "close"))
g = m1.assign(t=m1.time // 900 * 900).groupby("t").agg(open=("open", "first"), high=("high", "max"), low=("low", "min"), close=("close", "last")).reset_index().rename(columns={"t": "time"})
m15s = g                                                         # time in seconds (weak_stop)
m15d = g.assign(time=pd.to_datetime(g.time, unit="s"))           # datetime (setup)
T15 = g.time.to_numpy(np.int64); C15 = g.close.to_numpy(float)
print("M1", pd.to_datetime(t1[0], unit="s"), "to", pd.to_datetime(t1[-1], unit="s"), "| 15m candles", len(g))

# ------------------------------------------------------------------ levels
HIST = [json.loads(x) for x in (ROOT / "data" / "manual_levels" / "history.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
for h in HIST:
    h["srv"] = int(pd.Timestamp(h["saved_utc"]).timestamp()) + SRV


def owner_levels(t):
    got = [h for h in HIST if h["srv"] <= t]
    return sorted(float(v) for v in got[-1]["levels"]) if got else []


day = (m1.time // 86400).to_numpy()
daily = m1.assign(d=day).groupby("d").agg(h=("high", "max"), l=("low", "min"), c=("close", "last"), n=("close", "size"))
daily = daily[daily.n >= 600]
PIV = {}
prev = None
for d in range(int(day.min()), int(day.max()) + 1):
    if prev is not None:
        h, l, c = daily.loc[prev, ["h", "l", "c"]]
        p = (h + l + c) / 3
        PIV[d] = sorted([p, 2 * p - l, 2 * p - h, p + (h - l), p - (h - l), h + 2 * (p - l), l - 2 * (h - p)])
    if d in daily.index:
        prev = d


def pivot_levels(t):
    return PIV.get(int(t // 86400), [])


# ------------------------------------------------------------------ one run
def run(start, end, levels_at, touch, retest, slip):
    bounce.TOUCH = touch
    trades, tr, arms, perday = [], None, [], {}
    k0, k1 = int(np.searchsorted(T15, start)), int(np.searchsorted(T15, end))
    for k in range(max(k0, 200), k1):
        cs, ce = T15[k], T15[k] + 900
        lv = levels_at(ce)
        a, b = int(np.searchsorted(t1, cs)), int(np.searchsorted(t1, ce))
        for j in range(a, b):                                         # minutes of this candle
            if tr is None and retest and arms:
                for r in arms:
                    s, level = r["side"], r["level"]
                    dkey = pd.Timestamp(t1[j] + 19800 - SRV, unit="s").date()
                    if perday.get(dkey, 0) >= CAP:
                        break
                    hit = (H[j] >= level - RT_NEAR) if s < 0 else (L[j] + SP <= level + RT_NEAR)
                    if not hit:
                        continue
                    entry = level + s * RT_NEAR                                    # SELL: level - 1.00 (bid), BUY: level + 1.00 (ask)
                    sl = level + RT_BEYOND if s < 0 else level - RT_BEYOND               # SELL stop on the ask, BUY on the bid
                    risk = s * (entry - sl)
                    ahead = [v for v in lv if s * (v - entry) > 0 and abs(v - level) > 0.01]
                    if ahead:
                        v = max(ahead) if s < 0 else min(ahead)
                        tp, kind = v - s * sr.BUFFER + (SP if s < 0 else 0.0), "retest"
                        if s * (tp - entry) < risk:
                            r["used"] = True
                            continue
                    else:
                        tp, kind = entry + s * bounce.OPEN_TP_R * risk, "breakout"
                    tr = dict(side=s, entry=entry, sl=sl, sl0=sl, tp=tp, kind=kind, open=int(t1[j]), best=entry, why="retest", day=dkey)
                    r["used"] = True
                    perday[dkey] = perday.get(dkey, 0) + 1
                    if (H[j] + SP >= sl) if s < 0 else (L[j] <= sl):             # stop in the same minute: worse case
                        trades.append(dict(tr, exit=sl - s * slip, how="stop", close=int(t1[j]))); tr = None
                    break
                arms = [r for r in arms if not r.get("used")]
                continue
            if tr is None:
                continue
            s = tr["side"]
            bid_hi, bid_lo = H[j], L[j]
            px_worst = (bid_lo if s > 0 else bid_hi + SP)
            px_best = (bid_hi if s > 0 else bid_lo + SP)
            if s * (px_worst - tr["sl"]) <= 0:
                op = O[j] if s > 0 else O[j] + SP
                ex = op if s * (op - tr["sl"]) < 0 else tr["sl"]
                trades.append(dict(tr, exit=ex - s * slip, how="stop" if s * (tr["sl"] - tr["entry"]) < 0 else "locked stop", close=int(t1[j]))); tr = None
                continue
            if s * (px_best - tr["tp"]) >= 0:
                trades.append(dict(tr, exit=tr["tp"], how="target", close=int(t1[j]))); tr = None
                continue
            if s * (px_best - tr["best"]) > 0:
                tr["best"] = px_best
            h = bounce.half_lock(s, tr["entry"], tr["best"], tr["sl"])
            if h is not None:
                tr["sl"] = h
        # ---- candle closed
        if tr is not None:
            s = tr["side"]
            done = m15s[(m15s.time >= tr["open"] // 900 * 900) & (m15s.time + 900 <= ce)]
            w = [bounce.new_stop(tr["kind"], s, tr["entry"], tr["sl0"], tr["tp"], done.assign(time=pd.to_datetime(done.time, unit="s")))]
            w.append(bounce.weak_stop(s, tr["entry"], lv, m15s.iloc[max(0, k - 120):k + 1].reset_index(drop=True), tr["open"]))
            w = [x for x in w if x is not None and s * (x - tr["sl"]) > 0.005]
            if w:
                new = max(w) if s > 0 else min(w)
                px = C15[k] if s > 0 else C15[k] + SP
                if s * (px - new) <= 0:
                    trades.append(dict(tr, exit=px, how="locked stop", close=ce)); tr = None
                else:
                    tr["sl"] = new
        if retest:
            arms = [r for r in arms if k <= r["until"] and not (-r["side"] * (C15[k] - r["level"]) >= RT_CANCEL)]
            for v in lv:
                for s in (-1, 1):                                     # s = side of the retest trade
                    if s * (C15[k - 1] - v) <= 0 and s * (C15[k] - v) >= RT_STRONG:
                        arms.append(dict(level=v, side=s, until=k + RT_BARS))
            # s=-1 (SELL): previous close >= level, this close <= level - 3 ; s=+1 (BUY): previous close <= level, this close >= level + 3
        if tr is None and lv:
            dkey = pd.Timestamp(ce + 19800 - SRV, unit="s").date()
            if perday.get(dkey, 0) < CAP:
                win = m15d.iloc[max(0, k - 150):k + 1].reset_index(drop=True)
                x = bounce.setup(win, lv, SP)
                if x["signal"]:
                    kind = x.get("trail") or x["kind"]
                    tr = dict(side=x["side"], entry=x["entry"], sl=x["sl"], sl0=x["sl"], tp=x["tp"], kind=kind, open=int(ce), best=x["entry"], why=x["kind"], day=dkey)
                    perday[dkey] = perday.get(dkey, 0) + 1
    if tr is not None:
        px = C15[k1 - 1] if tr["side"] > 0 else C15[k1 - 1] + SP
        trades.append(dict(tr, exit=px, how="still open", close=int(T15[k1 - 1]) + 900))
    r = pd.DataFrame(trades)
    if len(r):
        r["pnl"] = r.side * (r.exit - r.entry)
    return r


# ------------------------------------------------------------------ report
NOW = int(t1[-1]) + 60
A = (min(h["srv"] for h in HIST), NOW, owner_levels)
B = (int(T15[0]) + 3 * 86400, NOW, pivot_levels)
CASES = {"LIVE": (2.0, False), "TOUCH4": (4.0, False), "RETEST": (2.0, True), "BOTH": (4.0, True)}
OUTL = ["# Level bounce: break-and-retest entry and touch distance 4", "", "Plan: research/sr_retest_touch4/PLAN.md (written before any result). Read-only; nothing live changed. 0.01 lot ($ = price units).", ""]
R = {}
for tag, (st, en, fn) in {"A": A, "B": B}.items():
    title = "A) Owner's typed levels, " if tag == "A" else "B) Proxy: daily pivot levels, "
    title += f"{pd.to_datetime(st, unit='s'):%d %b} to {pd.to_datetime(en, unit='s'):%d %b %Y} (server time)"
    OUTL += [f"## {title}", ""]
    for slip in (0.12, 0.30):
        OUTL += [f"Slippage {slip}:", "", "| Case | Trades | Win % | Avg $ | Total $ | Worst trade $ | Max drawdown $ | Retest trades (total $) |", "|---|---|---|---|---|---|---|---|"]
        for name, (touch, rt) in CASES.items():
            r = run(st, en, fn, touch, rt, slip); R[(tag, slip, name)] = r
            if not len(r):
                OUTL.append(f"| {name} | 0 | | | 0.0 | | | |"); continue
            eq = r.pnl.cumsum(); rr = r[r.why == "retest"]
            OUTL.append(f"| {name} | {len(r)} | {(r.pnl > 0).mean()*100:.0f} | {r.pnl.mean():.2f} | {r.pnl.sum():.1f} | {r.pnl.min():.1f} | {float((eq.cummax() - eq).max()):.1f} | {len(rr)} ({rr.pnl.sum():.1f}) |")
        OUTL.append("")
    r = R[(tag, 0.12, "BOTH")]
    if len(r):
        OUTL += ["Trades by entry kind, BOTH, slippage 0.12:", "", "| Kind | Trades | Win % | Total $ |", "|---|---|---|---|"]
        for w, x in r.groupby("why"):
            OUTL.append(f"| {w} | {len(x)} | {(x.pnl > 0).mean()*100:.0f} | {x.pnl.sum():.1f} |")
        OUTL.append("")
    if tag == "A":
        OUTL += ["Every trade, owner levels, BOTH, slippage 0.12 (IST):", "", "| Opened | Kind | Side | Entry | Exit | How | $ |", "|---|---|---|---|---|---|---|"]
        for x in R[("A", 0.12, "BOTH")].itertuples():
            OUTL.append(f"| {pd.Timestamp(x.open - SRV + 19800, unit='s'):%d %b %H:%M} | {x.why} | {'BUY' if x.side > 0 else 'SELL'} | {x.entry:.2f} | {x.exit:.2f} | {x.how} | {x.pnl:.2f} |")
        OUTL.append("")
tot = lambda tag, s, n: R[(tag, s, n)].pnl.sum() if len(R[(tag, s, n)]) else 0.0
OUTL += ["## Verdict (rule fixed in PLAN.md)", ""]
for name in ("TOUCH4", "RETEST", "BOTH"):
    ok = all(tot("B", s, name) > tot("B", s, "LIVE") for s in (0.12, 0.30)) and tot("A", 0.12, name) >= tot("A", 0.12, "LIVE") - 10
    OUTL.append(f"- {name}: **{'BETTER' if ok else 'NOT BETTER'}** than LIVE. Proxy change {tot('B', 0.12, name) - tot('B', 0.12, 'LIVE'):+.1f} / {tot('B', 0.30, name) - tot('B', 0.30, 'LIVE'):+.1f}; owner levels change {tot('A', 0.12, name) - tot('A', 0.12, 'LIVE'):+.1f}")
OUTL += ["", "Limits: owner levels exist for ~3 days only; the proxy uses pivots, not hand levels; M1 candles (not ticks); the 25% drift check and the real fills are not simulated."]
(OUT / "REPORT.md").write_text(chr(10).join(OUTL), encoding="utf-8")
print(chr(10).join(OUTL))
