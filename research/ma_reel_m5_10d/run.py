"""MA 5m: the four Reel rules vs the current rules. PLAN.md (written before any result). READ-ONLY: MT5 candles / ticks of the demo terminal; writes reports/ma_reel_m5_10d/ and caches in work/."""
import ctypes
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / "work" / "ma_scalp"
sys.path[:0] = [str(WORK), str(ROOT), str(ROOT / "dashboard_web")]
from ma_demo import rules, sr  # noqa: E402

try:
    ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)
except Exception:
    pass
OUT = ROOT / "reports" / "ma_reel_m5_10d"
OUT.mkdir(parents=True, exist_ok=True)
CACHE_T, CACHE_C, CACHE_L = ROOT / "work" / "ma_entry_check_ticks.parquet", ROOT / "work" / "ma_entry_check_candles.parquet", ROOT / "work" / "ma_reel_m1_long.parquet"
DELAY, CAP, UTC_OFFSET = 10.0, 10, 7200            # December: server = UTC+2 (all data is Nov-Dec)
SLIPS = (0.12, 0.30)


def to_frame(d):
    x = d[["time", "open", "high", "low", "close", "tick_volume"]].copy()
    x["volume"] = x["tick_volume"]
    x["time"] = pd.to_datetime(x["time"], unit="s")
    return x.reset_index(drop=True)


def m5_of(dd):
    m = dd.set_index("time").resample("5min", label="left", closed="left").agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna().reset_index()
    return m


def make_paths_from_candles(d, spread=0.30):
    """Rough path per side from M1 candles: BUY exits on bid (open, LOW, high, close), SELL exits on ask (open, HIGH, low, close)."""
    t = d.time.to_numpy(np.int64)
    o, h, l, c = (d[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    T = (t[:, None] + np.array([0, 15, 30, 45])[None, :]).ravel().astype(float)
    buy = np.stack([o, l, h, c], 1).ravel()
    sell = np.stack([o, h, l, c], 1).ravel()
    return {1: (T, buy, buy + spread), -1: (T, sell, sell + spread)}


class Run:
    def __init__(self, label, dd, paths, first, last):
        self.label, self.dd, self.paths = label, dd, paths
        self.m5 = m5_of(dd)
        self.e20, self.e50, self.cross = rules.averages(self.m5, 20, 50)
        self.cross = np.asarray(self.cross)
        self.m5t = self.m5.time.to_numpy("datetime64[s]").astype(np.int64)       # candle open, server epoch
        self.m5h, self.m5l = self.m5.high.to_numpy(float), self.m5.low.to_numpy(float)
        self.idx = [i for i in np.flatnonzero(self.cross) if first <= self.m5t[i] + 300 <= last - 600 and i > 600]
        self.dec = {i: self.decide(i) for i in self.idx}
        self.cache = {}

    def decide(self, i):
        """Everything the live code knows at the close of cross candle i (no case yet)."""
        m5 = self.m5.iloc[:i + 1]
        x = rules.DECIDE["MA_M5"](m5)
        as_of = m5.time.iat[-1] + pd.Timedelta(minutes=5)
        lows, highs = sr.levels(m5, as_of)
        lp, hp, pv = sr.levels_pivots(m5, as_of)
        s = int(x["cross"])
        return dict(x=x, as_of=as_of, s=s, close=x["close"], atr=x.get("stop_dist", 0.0) / rules.STOP_ATR, plain=sr.nearest(lows, highs, x["close"]), piv=sr.nearest(lp, hp, x["close"]),
                    pv=pv, swing=sr.swing_level(m5, as_of, s), h1=sr.h1_trend(m5, as_of), session=sr.reel_session((as_of - pd.Timedelta(seconds=UTC_OFFSET)).to_pydatetime().replace(tzinfo=timezone.utc)),
                    pivside=sr.pivot_side(s, x["close"], pv))

    def allowed(self, i, case):
        """(take?, support, resistance, swing) for the case flags: pivside, hours, swing, pivlev."""
        D = self.dec[i]
        if not D["x"]["signal"]:
            return None
        if case["hours"] and D["session"]:
            return None
        if case["pivside"] and D["pivside"]:
            return None
        sup, res = D["piv"] if case["pivlev"] else D["plain"]
        s = D["s"]
        blocked = sr.near_level(s, D["close"], sup, res)
        if blocked and D["h1"] != s:
            return None
        return sup, res, (D["swing"] if case["swing"] else None)

    def trade(self, i, case, slip):
        key = (i, tuple(sorted(case.items())), slip)
        if key in self.cache:
            return self.cache[key]
        r = self.cache[key] = self._trade(i, case, slip)
        return r

    def _trade(self, i, case, slip):
        a = self.allowed(i, case)
        if a is None:
            return None
        sup, res, swing = a
        D = self.dec[i]
        s = D["s"]
        T, B, A = self.paths[s]
        tc = self.m5t[i] + 300
        k = int(np.searchsorted(T, tc + DELAY))
        if k >= len(T) - 5:
            return None
        fill = A[k] if s > 0 else B[k]
        p = sr.plan(s, B[k], A[k] - B[k], sup, res, D["atr"], swing=swing)
        sl, tp = p["sl"], p["tp"]
        risk0 = abs(fill - sl)
        entry_t = T[k]
        px_arr = B if s > 0 else A
        prev_gap = None
        done_cross = tc - 1
        last_chk = int(entry_t // 60)
        ex = why = tex = None
        tb = (int(entry_t // 60) + 1) * 60
        endT = T[-1]
        while ex is None:
            j = int(np.searchsorted(T, tb))                                   # first tick at / after the minute boundary
            seg = px_arr[k + 1:j] if j > k + 1 else px_arr[0:0]
            if len(seg):
                hit_sl = np.flatnonzero(s * (seg - sl) <= 0)
                hit_tp = np.flatnonzero(s * (seg - tp) >= 0)
                f_sl = hit_sl[0] if len(hit_sl) else 10**12
                f_tp = hit_tp[0] if len(hit_tp) else 10**12
                if f_sl < 10**12 and f_sl <= f_tp:
                    px = seg[f_sl]
                    gap = s * (px - sl) < -0.05
                    ex, tex = (px if gap else sl) - s * slip, T[k + 1 + f_sl]
                    why = "stop" if s * (sl - fill) < 0 else "trail stop"
                    break
                if f_tp < 10**12:
                    ex, tex, why = tp, T[k + 1 + f_tp], "target"
                    break
            if j >= len(T):
                ex, tex, why = px_arr[-1], T[-1], "open at the end of the data"
                break
            k = j
            px, now = px_arr[j], T[j]
            # 1 opposite cross on a completed M5 candle that closed after the entry
            done = (self.m5t + 300 <= now) & (self.m5t + 300 > entry_t) & (self.m5t + 300 > done_cross)
            if done.any():
                ids = np.flatnonzero(done)
                done_cross = max(done_cross, self.m5t[ids[-1]] + 300 - 1)
                if any(int(self.cross[q]) == -s for q in ids):
                    ex, tex, why = px, now, "opposite cross"
                    break
            # 2 Reel session end
            if case["hours"]:
                nu = pd.Timestamp(now - UTC_OFFSET, unit="s").to_pydatetime().replace(tzinfo=timezone.utc)
                ou = pd.Timestamp(entry_t - UTC_OFFSET, unit="s").to_pydatetime().replace(tzinfo=timezone.utc)
                due = sr.reel_close_due(nu, ou)
                if due:
                    ex, tex, why = px, now, due
                    break
            # 3 candle trail (completed candles opened at or after the entry)
            sel = (self.m5t >= entry_t - 300 + 300 * 0) & (self.m5t + 300 <= now)
            sel &= self.m5t >= (entry_t // 300) * 300 + (0 if entry_t % 300 == 0 else 300)
            if sel.any():
                ext = self.m5h[sel].max() if s > 0 else self.m5l[sel].min()
                cand = sr.lock_stop_candle(s, fill, float(ext), sl)
                if cand is not None:
                    if s * (px - cand) <= 0:
                        ex, tex, why = px, now, "profit lock: price already through"
                        break
                    sl = cand
            # 4 TP extension
            e = sr.m5_tp_extension(s, tp, px, risk0, prev_gap)
            if e is not None and s * (e - tp) > 0.005:
                tp = e
            prev_gap = s * (tp - px)
            tb = (int(now // 60) + 1) * 60
        return dict(i=i, s=s, tfill=entry_t, tex=tex, fill=fill, ex=ex, pnl=s * (ex - fill), why=why, risk=risk0,
                    day=pd.Timestamp(tc, unit="s").date())


CASES = {"current": dict(pivside=False, hours=False, swing=False, pivlev=False),
         "pivside": dict(pivside=True, hours=False, swing=False, pivlev=False),
         "hours": dict(pivside=False, hours=True, swing=False, pivlev=False),
         "swing": dict(pivside=False, hours=False, swing=True, pivlev=False),
         "pivlev": dict(pivside=False, hours=False, swing=False, pivlev=True),
         "new": dict(pivside=True, hours=True, swing=True, pivlev=True)}
NAMES = {"current": "CURRENT rules", "pivside": "current + daily pivot side only", "hours": "current + Asia/New York hours only", "swing": "current + swing stop only",
         "pivlev": "current + pivot levels only", "new": "NEW = all four Reel rules"}


def select(run, key, slip):
    out, free, perday = [], 0.0, {}
    for i in run.idx:
        D = run.dec[i]
        if run.m5t[i] + 300 + DELAY < free:
            continue
        day = pd.Timestamp(run.m5t[i] + 300, unit="s").date()
        if perday.get(day, 0) >= CAP:
            continue
        r = run.trade(i, CASES[key], slip)
        if r is None:
            continue
        out.append(r); free = r["tex"]; perday[day] = perday.get(day, 0) + 1
    return pd.DataFrame(out)


def stats(r):
    if not len(r):
        return dict(n=0, win=0, avg=0, total=0, pos=0, days=0, worst=0, dd=0, lo=0, hi=0)
    ds = r.groupby("day").pnl.sum(); eq = r.pnl.cumsum()
    v = ds.to_numpy(); bs = v[np.random.default_rng(7).integers(0, len(v), (4000, len(v)))].sum(1)
    return dict(n=len(r), win=(r.pnl > 0).mean(), avg=r.pnl.mean(), total=r.pnl.sum(), pos=int((ds > 0).sum()), days=len(ds), worst=ds.min(), dd=float((eq.cummax() - eq).max()),
                lo=float(np.percentile(bs, 2.5)), hi=float(np.percentile(bs, 97.5)))


def report(run, title, L):
    L += [f"## {title}", "", f"M5 crosses in the period: {len(run.idx)} (of which pass the 23:12 rule: {sum(bool(run.dec[i]['x']['signal']) for i in run.idx)}).", ""]
    res_all = {}
    for slip in SLIPS:
        L += [f"### Slippage {slip}", "", "| Case | Trades | Win % | Avg $ | Total $ | Positive days | Worst day $ | Max drawdown $ | Total 95% range (by day) |", "|---|---|---|---|---|---|---|---|---|"]
        for key in CASES:
            r = select(run, key, slip); res_all[(key, slip)] = r; x = stats(r)
            L.append(f"| {NAMES[key]} | {x['n']} | {x['win']*100:.0f} | {x['avg']:.2f} | {x['total']:.1f} | {x['pos']}/{x['days']} | {x['worst']:.1f} | {x['dd']:.1f} | {x['lo']:.0f} to {x['hi']:.0f} |")
        L.append("")
    cur, new = res_all[("current", 0.12)], res_all[("new", 0.12)]
    L += ["How the trades ended (slippage 0.12):", "", "| Case | Exit | Trades | Avg $ | Total $ |", "|---|---|---|---|---|"]
    for key in ("current", "new"):
        for w, g in res_all[(key, 0.12)].groupby("why"):
            L.append(f"| {key} | {w} | {len(g)} | {g.pnl.mean():.2f} | {g.pnl.sum():.1f} |")
    if len(res_all[("current", 0.12)]):
        L += ["", f"Average stop distance at the fill: current {cur.risk.mean():.2f}, new {new.risk.mean() if len(new) else 0:.2f}."]
    # what each entry rule refuses (every cross alone, current exits)
    L += ["", "What each entry rule refuses (every cross that passes the 23:12 rule and the S/R block, simulated alone with today's exit, slippage 0.12):", "", "| Rule | Crosses refused | Win % | Total $ |", "|---|---|---|---|"]
    base = [i for i in run.idx if run.allowed(i, CASES["current"]) is not None]
    for name, fn in (("daily pivot side", lambda D: bool(D["pivside"])), ("London hours / Friday evening", lambda D: bool(D["session"])), ("either", lambda D: bool(D["pivside"] or D["session"]))):
        rs = [run.trade(i, CASES["current"], 0.12) for i in base if fn(run.dec[i])]
        rs = [r for r in rs if r]
        pn = np.array([r["pnl"] for r in rs])
        L.append(f"| {name} | {len(pn)} | {((pn > 0).mean()*100 if len(pn) else 0):.0f} | {pn.sum():.1f} |")
    L.append("")
    return res_all


def verdict(resA, resB):
    ok = lambda res: all(stats(res[("new", s)])["total"] > stats(res[("current", s)])["total"] for s in SLIPS)
    bad = lambda res: all(stats(res[("new", s)])["total"] < stats(res[("current", s)])["total"] for s in SLIPS)
    return "BETTER" if ok(resA) and ok(resB) else "WORSE" if bad(resA) and bad(resB) else "INCONCLUSIVE"


if __name__ == "__main__":
    tk, d = pd.read_parquet(CACHE_T), pd.read_parquet(CACHE_C)
    T = tk.time_msc.to_numpy() / 1000.0
    ddA = to_frame(d)
    last = int(d.time.iloc[-1]) + 60
    first = last - 10 * 86400
    pathsA = {1: (T, tk.bid.to_numpy(float), tk.ask.to_numpy(float))}
    pathsA[-1] = pathsA[1]
    runA = Run("A", ddA, pathsA, first, last)
    print("A crosses", len(runA.idx), flush=True)
    L = ["# MA 5m: the four Reel rules vs the current rules", "", "Plan: research/ma_reel_m5_10d/PLAN.md (written before any result). Read-only; nothing was changed, deployed or approved. 0.01 lot, $ per trade.", ""]
    resA = report(runA, "Test A: last 10 days, real broker ticks", L)
    if not CACHE_L.exists():
        import MetaTrader5 as mt5
        from extras import DEMO_SYMBOL, DEMO_TERMINAL
        from gold_unified.lock import FileLock
        with FileLock(ROOT / "work" / "mt5.lock", wait_s=30, ttl_s=900):
            assert mt5.initialize(path=DEMO_TERMINAL, timeout=15000), mt5.last_error()
            try:
                for n in (100000, 60000, 30000):
                    r = mt5.copy_rates_from_pos(DEMO_SYMBOL["GOLD"], mt5.TIMEFRAME_M1, 1, n)
                    if r is not None and len(r):
                        break
            finally:
                mt5.shutdown()
        pd.DataFrame(r).to_parquet(CACHE_L)
    dl = pd.read_parquet(CACHE_L)
    dl = dl[dl.time >= (int(dl.time.iloc[-1]) - 62 * 86400)] if len(dl) else dl
    print("long candles", len(dl), pd.to_datetime(dl.time.iloc[0], unit="s"), pd.to_datetime(dl.time.iloc[-1], unit="s"), flush=True)
    lastL = int(dl.time.iloc[-1]) + 60
    firstL = int(dl.time.iloc[0]) + 20 * 86400                                          # the first days are warm-up for the 1h trend and the pivots
    runB = Run("B", to_frame(dl), make_paths_from_candles(dl), firstL, lastL)
    print("B crosses", len(runB.idx), flush=True)
    span = f"{pd.to_datetime(firstL, unit='s'):%d %b} to {pd.to_datetime(lastL, unit='s'):%d %b %Y}"
    resB = report(runB, f"Test B: {span}, rough price path from M1 candles", L)
    v = verdict(resA, resB)
    L += [f"**Verdict: {v}** (rule fixed in PLAN.md: BETTER only if NEW has the higher total at both slippages in both tests).", "",
          "## Limits", "", "- Few trades: read the 95% range columns; a handful of events decides the totals.",
          "- Test B uses a made-up path inside each candle (adverse extreme first), so it is harsher and rougher than Test A. Months in it may include different broker clock offsets (summer/winter); all times use UTC+2.",
          "- Daily loss stop, health and drift checks and the broker's minimum stop distance are not simulated.",
          "- The Reel rules were written on 8 Dec; no number in them was tuned on this data."]
    (OUT / "REPORT.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))
