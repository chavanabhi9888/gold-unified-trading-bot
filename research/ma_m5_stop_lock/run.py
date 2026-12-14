"""PLAN.md. READ-ONLY. Engine: research/ma_reel_m5_10d/run.py (case "new" = live MA_M5)."""
import importlib.util
import sys
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("reel", ROOT / "research" / "ma_reel_m5_10d" / "run.py")
R = importlib.util.module_from_spec(spec); sys.modules["reel"] = R; spec.loader.exec_module(R)
sr, OUT, W = R.sr, ROOT / "reports" / "ma_m5_stop_lock", ROOT / "work"
LIVE = R.CASES["new"]
CASES = {"A TODAY": {}, "B stop cap 15": dict(cap=15.0), "C stop cap 20": dict(cap=20.0), "D skip stop > 20": dict(skip=20.0),
         "E half lock at +10": dict(half=10.0), "F cap 20 + half lock": dict(cap=20.0, half=10.0),
         "G half lock + target 15": dict(half=10.0, tp=15.0), "H half lock + target 20": dict(half=10.0, tp=20.0)}
PER = {"P1 5 Sep-31 Oct": ("2026-09-05", "2026-11-01", 10800), "P2 2 Nov-10 Dec": ("2026-11-02", "2026-12-11", 7200)}


class Run(R.Run):
    def _trade(self, i, case, slip):
        a = self.allowed(i, case)
        if a is None:
            return None
        sup, res, swing = a
        D = self.dec[i]; s = D["s"]
        T, B, A = self.paths[s]
        tc = self.m5t[i] + 300
        k = int(np.searchsorted(T, tc + R.DELAY))
        if k >= len(T) - 5:
            return None
        fill = A[k] if s > 0 else B[k]
        p = sr.plan(s, B[k], A[k] - B[k], sup, res, D["atr"], swing=swing)
        sl, tp = p["sl"], p["tp"]
        if case.get("skip") and abs(fill - sl) > case["skip"]:
            return None
        if case.get("cap") and abs(fill - sl) > case["cap"]:
            sl = fill - s * case["cap"]
        risk0 = abs(fill - sl)
        if case.get("tp"):
            tp = fill + s * case["tp"]
        entry_t = T[k]
        px_arr = B if s > 0 else A
        prev_gap, done_cross, best = None, tc - 1, 0.0
        ex = why = tex = None
        tb = (int(entry_t // 60) + 1) * 60
        while ex is None:
            j = int(np.searchsorted(T, tb))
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
                    why = "stop" if s * (sl - fill) < 0 else "trail / lock stop"
                    break
                if f_tp < 10**12:
                    ex, tex, why = tp, T[k + 1 + f_tp], "target"
                    break
                best = max(best, float((s * (seg - fill)).max()))
            if j >= len(T) or T[j] - entry_t > 3 * 86400:
                ex, tex, why = px_arr[min(j, len(T) - 1)], T[min(j, len(T) - 1)], "end of data / 3 days"
                break
            k = j
            px, now = px_arr[j], T[j]
            done = (self.m5t + 300 <= now) & (self.m5t + 300 > entry_t) & (self.m5t + 300 > done_cross)
            if done.any():
                ids = np.flatnonzero(done)
                done_cross = max(done_cross, self.m5t[ids[-1]] + 300 - 1)
                if any(int(self.cross[q]) == -s for q in ids):
                    ex, tex, why = px, now, "opposite cross"
                    break
            if case["hours"]:
                from datetime import timezone
                nu = pd.Timestamp(now - R.UTC_OFFSET, unit="s").to_pydatetime().replace(tzinfo=timezone.utc)
                ou = pd.Timestamp(entry_t - R.UTC_OFFSET, unit="s").to_pydatetime().replace(tzinfo=timezone.utc)
                due = sr.reel_close_due(nu, ou)
                if due:
                    ex, tex, why = px, now, due
                    break
            sel = (self.m5t + 300 <= now) & (self.m5t >= (entry_t // 300) * 300 + (0 if entry_t % 300 == 0 else 300))
            if sel.any():
                ext = self.m5h[sel].max() if s > 0 else self.m5l[sel].min()
                cand = sr.lock_stop_candle(s, fill, float(ext), sl)
                if cand is not None:
                    if s * (px - cand) <= 0:
                        ex, tex, why = px, now, "profit lock: price already through"
                        break
                    sl = cand
            if case.get("half") and best >= case["half"]:
                cand = fill + s * 0.5 * best
                if s * (cand - sl) > 0.005:
                    if s * (px - cand) <= 0:
                        ex, tex, why = px, now, "half lock: price already through"
                        break
                    sl = cand
            e = None if case.get("tp") else sr.m5_tp_extension(s, tp, px, risk0, prev_gap)
            if e is not None and s * (e - tp) > 0.005:
                tp = e
            prev_gap = s * (tp - px)
            tb = (int(now // 60) + 1) * 60
        return dict(i=i, s=s, tfill=entry_t, tex=tex, fill=fill, ex=ex, pnl=s * (ex - fill), why=why, risk=risk0, best=best, day=pd.Timestamp(tc, unit="s").date())


def select(run, case, slip):
    out, free, perday = [], 0.0, {}
    for i in run.idx:
        if run.m5t[i] + 300 + R.DELAY < free:
            continue
        day = pd.Timestamp(run.m5t[i] + 300, unit="s").date()
        if perday.get(day, 0) >= R.CAP:
            continue
        r = run.trade(i, case, slip)
        if r is None:
            continue
        out.append(r); free = r["tex"]; perday[day] = perday.get(day, 0) + 1
    return pd.DataFrame(out)


d = pd.read_parquet(W / "ma_m5_3m_candles.parquet")
res = {}
for pname, (a, b, off) in PER.items():
    R.UTC_OFFSET = off
    t0, t1 = int(pd.Timestamp(a).timestamp()), int(pd.Timestamp(b).timestamp())
    months = sorted({f"{x:%Y-%m}" for x in pd.date_range(pd.Timestamp(a) - pd.Timedelta(days=2), pd.Timestamp(b) + pd.Timedelta(days=3), freq="D") if x <= pd.Timestamp("2026-12-31")})
    tk = pd.concat([pd.read_parquet(W / f"ma_m5_3m_ticks_{m}.parquet") for m in months if (W / f"ma_m5_3m_ticks_{m}.parquet").exists()])
    tk = tk[(tk.time_msc >= (t0 - 3 * 86400) * 1000) & (tk.time_msc <= (t1 + 4 * 86400) * 1000)]
    TT = tk.time_msc.to_numpy() / 1000.0
    paths = {1: (TT, tk.bid.to_numpy(float), tk.ask.to_numpy(float))}; paths[-1] = paths[1]
    dd = d[d.time < t1 + 4 * 86400]
    run = Run(pname, R.to_frame(dd), paths, t0, min(t1, int(dd.time.iloc[-1]) + 60))
    print(pname, "crosses", len(run.idx), flush=True)
    for cname, extra in CASES.items():
        for slip in R.SLIPS:
            res[(pname, cname, slip)] = select(run, dict(LIVE, **extra), slip)
    del tk, paths, run

L = ["# MA 5m: stop cap and half-profit lock, real ticks", "", "Plan: research/ma_m5_stop_lock/PLAN.md (written before any result). Read-only. 0.01 lot, $.", ""]
for slip in R.SLIPS:
    L += [f"## Slippage {slip}", "", "| Case | Period | Trades | Win % | Avg $ | Total $ | Worst day $ | Max drawdown $ | Biggest loss $ | Avg stop |", "|---|---|---|---|---|---|---|---|---|---|"]
    for cname in CASES:
        for pname in PER:
            r = res[(pname, cname, slip)]; x = R.stats(r)
            L.append(f"| {cname} | {pname} | {x['n']} | {x['win']*100:.0f} | {x['avg']:.2f} | {x['total']:.1f} | {x['worst']:.1f} | {x['dd']:.1f} | {r.pnl.min() if len(r) else 0:.1f} | {r.risk.mean() if len(r) else 0:.1f} |")
    L.append("")
L += ["## Exits (slippage 0.12, both periods)", "", "| Case | Exit | Trades | Avg $ | Total $ |", "|---|---|---|---|---|"]
for cname in CASES:
    r = pd.concat([res[(p, cname, 0.12)] for p in PER])
    for w, g in r.groupby("why"):
        L.append(f"| {cname} | {w} | {len(g)} | {g.pnl.mean():.2f} | {g.pnl.sum():.1f} |")
r = pd.concat([res[(p, "A TODAY", 0.12)] for p in PER]); w = r[r.pnl > 0]
L += ["", f"TODAY winners: {len(w)}, best gain on average {w.best.mean():.1f}, kept {w.pnl.mean():.1f}. Trades with stop > 20: {(r.risk > 20).sum()} (total {r[r.risk > 20].pnl.sum():.1f}).", ""]
for cname in list(CASES)[1:]:
    ref = "E half lock at +10" if cname[0] in "GH" else "A TODAY"
    ok = all(R.stats(res[(p, cname, s)])["total"] > R.stats(res[(p, ref, s)])["total"] for p in PER for s in R.SLIPS)
    L.append(f"- {cname}: **{'BETTER' if ok else 'NOT BETTER'}** than {ref}")
L += ["", "Limits: daily loss stop, broker minimum stop distance and health checks not simulated; one 3-month window; P1 hours use UTC+3."]
(OUT / "REPORT.md").write_text("\n".join(L), encoding="utf-8")
print("\n".join(L))
