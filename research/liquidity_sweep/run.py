"""Liquidity-sweep reels A, B, C (PLAN.md). Research only. Writes reports/liquidity_sweep/REPORT.md."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "research" / "ma_learn_m1")]
OUT = ROOT / "reports" / "liquidity_sweep" / "REPORT.md"
SPREAD, SLIP, BUF = 0.26, 0.10, 0.1


def bars(d, rule):
    return d.set_index("time").resample(rule, label="left", closed="left").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna().reset_index()


def prep(d, minutes):
    d = d.sort_values("time").reset_index(drop=True)
    pc = d.close.shift(1)
    d["atr"] = pd.concat([d.high - d.low, (d.high - pc).abs(), (d.low - pc).abs()], axis=1).max(axis=1).ewm(alpha=1 / 14, adjust=False).mean()
    d["day"] = d.time.dt.normalize()
    day = d.groupby("day").agg(H=("high", "max"), L=("low", "min"))
    lv = pd.DataFrame({"PDH": day.H, "PDL": day.L}).shift(1)
    d = d.join(lv, on="day")
    d["MID"] = (d.PDH + d.PDL) / 2
    cm = d.time.dt.hour * 60 + d.time.dt.minute + minutes                    # candle close, minutes of the server day
    d["ok_time"] = (cm >= 60) & (cm <= 22 * 60)
    return d


def engulf(O, C, i, s):
    if s > 0:
        return C[i] > O[i] and C[i - 1] < O[i - 1] and C[i] >= O[i - 1] and O[i] <= C[i - 1]
    return C[i] < O[i] and C[i - 1] > O[i - 1] and C[i] <= O[i - 1] and O[i] >= C[i - 1]


def simulate(d, j, s, stop, targets):
    """Entry at the open of candle j. targets: [(price, share)], shares add to 1. Stop for whatever is open; closed at the day's last candle."""
    o, h, l, c, day = d.open.to_numpy(), d.high.to_numpy(), d.low.to_numpy(), d.close.to_numpy(), d.day.to_numpy()
    fill = o[j] + s * SLIP + (SPREAD if s > 0 else 0.0)
    risk = s * (fill - stop)
    if risk <= 0.05 or any(s * (tp - fill) <= 0 for tp, _ in targets):
        return None
    left, pnl, k = list(targets), 0.0, j
    while k < len(o):
        ex = 0.0 if s > 0 else SPREAD
        worst, fav = (l[k] if s > 0 else h[k]) + ex, (h[k] if s > 0 else l[k]) + ex
        if s * (worst - stop) <= 0:
            px = (min(o[k] + ex, stop) if s > 0 else max(o[k] + ex, stop)) - s * SLIP
            pnl += sum(sh for _, sh in left) * s * (px - fill)
            return dict(pnl=pnl, risk=risk, how="stop" if len(left) == len(targets) else "target 1 then stop")
        for tp, sh in list(left):
            if s * (fav - tp) >= 0:
                pnl += sh * s * (tp - fill)
                left.remove((tp, sh))
        if not left:
            return dict(pnl=pnl, risk=risk, how="all targets")
        if k + 1 >= len(o) or day[k + 1] != day[j]:
            pnl += sum(sh for _, sh in left) * s * (c[k] + ex - fill)
            return dict(pnl=pnl, risk=risk, how="day end")
        k += 1
    return None


def run_a(d):
    O, H, L, C, A = (d[k].to_numpy(float) for k in ("open", "high", "low", "close", "atr"))
    pdh, pdl, mid, okt, day = d.PDH.to_numpy(), d.PDL.to_numpy(), d.MID.to_numpy(), d.ok_time.to_numpy(), d.day.to_numpy()
    rows, busy_until, done, crosses, cur = [], -1, set(), 0, None
    day_end = pd.Series(np.arange(len(d))).groupby(d.day.to_numpy()).transform("max").to_numpy()
    for i in range(1, len(d) - 1):
        if day[i] != cur:
            cur, crosses = day[i], 0
        elif not np.isnan(mid[i]) and (C[i] - mid[i]) * (C[i - 1] - mid[i]) < 0:
            crosses += 1
        if i <= busy_until or not okt[i] or np.isnan(pdh[i]) or crosses >= 4 or day[i + 1] != day[i]:
            continue
        for s in (-1, 1):
            if (day[i], s) in done:
                continue
            if s < 0 and H[i] > pdh[i] and mid[i] < C[i] < pdh[i]:
                stop, tps = H[i] + BUF * A[i], [(mid[i], 0.5), (pdl[i], 0.5)]
            elif s > 0 and L[i] < pdl[i] and pdl[i] < C[i] < mid[i]:
                stop, tps = L[i] - BUF * A[i], [(mid[i], 0.5), (pdh[i], 0.5)]
            else:
                continue
            done.add((day[i], s))
            r = simulate(d, i + 1, s, stop, tps)
            if r:
                rows.append(dict(r, bar=d.time.iat[i], side=s))
                busy_until = int(day_end[i])                                    # one trade at a time: the trade can last until the day's end
            break
    return pd.DataFrame(rows)


def swings(H, L, n):
    sh, sl = np.zeros(len(H), bool), np.zeros(len(H), bool)
    for p in range(n, len(H) - n):
        sh[p] = H[p] >= H[p - n:p].max() and H[p] > H[p + 1:p + n + 1].max()
        sl[p] = L[p] <= L[p - n:p].min() and L[p] < L[p + 1:p + n + 1].min()
    return sh, sl


def run_mss(d, mode):
    """B (daily levels, M15) or C (local swings, M5): sweep -> MSS -> FVG -> engulfing entry."""
    n, wait = (2, 16) if mode == "B" else (3, 24)
    O, H, L, C, A = (d[k].to_numpy(float) for k in ("open", "high", "low", "close", "atr"))
    pdh, pdl, okt, day = d.PDH.to_numpy(), d.PDL.to_numpy(), d.ok_time.to_numpy(), d.day.to_numpy()
    sh, sl = swings(H, L, n)
    rows, i, swept_days = [], 1, set()
    last_sh = last_sl = None                                                   # (index, price) of the latest CONFIRMED swing points
    while i < len(d) - 2:
        p = i - n
        if p >= n:
            if sh[p]:
                last_sh = (p, H[p])
            if sl[p]:
                last_sl = (p, L[p])
        sig = None
        if okt[i] and day[i + 1] == day[i]:
            for s in (1, -1):
                if mode == "B":
                    lvl = pdl[i] if s > 0 else pdh[i]
                    if np.isnan(lvl) or (day[i], s) in swept_days:
                        continue
                    swept = L[i] < lvl if s > 0 else H[i] > lvl
                    if swept:
                        swept_days.add((day[i], s))
                else:
                    ref = last_sl if s > 0 else last_sh
                    swept = ref is not None and (L[i] < ref[1] if s > 0 else H[i] > ref[1]) and (L[i - 1] >= ref[1] if s > 0 else H[i - 1] <= ref[1])
                struct = last_sh if s > 0 else last_sl
                if swept and struct is not None and struct[0] < i:
                    sig = (s, struct[1])
                    break
        if sig is None:
            i += 1
            continue
        s, level = sig
        sweep = i
        mss = next((k for k in range(sweep + 1, min(sweep + 1 + wait, len(d))) if day[k] == day[sweep] and s * (C[k] - level) > 0), None)
        if mss is None:
            i += 1
            continue
        fvg = None
        for k in range(mss - 1, sweep, -1):
            if s > 0 and L[k + 1] > H[k - 1]:
                fvg = (H[k - 1], L[k + 1]); break
            if s < 0 and H[k + 1] < L[k - 1]:
                fvg = (L[k - 1], H[k + 1]); break
        if fvg is None:
            i = mss + 1
            continue
        bottom, top = fvg                                                      # BUY: bottom < top; SELL: "bottom" is the far side above, "top" the near side below
        entry = None
        for k in range(mss + 1, min(mss + 1 + wait, len(d) - 1)):
            if day[k] != day[sweep]:
                break
            if s * (C[k] - bottom) < 0:
                break
            reached = L[k] <= top if s > 0 else H[k] >= top
            if reached and engulf(O, C, k, s) and s * (C[k] - bottom) > 0:
                entry = k; break
        if entry is None or day[entry + 1] != day[entry]:
            i = mss + 1
            continue
        stop = bottom - s * BUF * A[entry]
        if mode == "B":
            tp = pdh[entry] if s > 0 else pdl[entry]
            ok_tp = True
        else:
            seg = slice(max(0, sweep - 48), sweep)
            tp = H[seg].max() if s > 0 else L[seg].min()
            fill_est = O[entry + 1]
            ok_tp = s * (tp - fill_est) >= abs(fill_est - stop)
        r = simulate(d, entry + 1, s, stop, [(tp, 1.0)]) if ok_tp else None
        if r:
            rows.append(dict(r, bar=d.time.iat[entry], side=s))
        i = entry + 2
    return pd.DataFrame(rows)


def stats(t):
    if t.empty:
        return dict(n=0, win=0.0, net=0.0, pf=0.0, yp=0, ny=0, risk=0.0, years=pd.Series(dtype=float))
    pos, neg = t.pnl[t.pnl > 0].sum(), -t.pnl[t.pnl < 0].sum()
    yr = t.groupby(t.bar.dt.year).pnl.sum()
    return dict(n=len(t), win=100 * (t.pnl > 0).mean(), net=t.pnl.sum(), pf=pos / neg if neg else float("inf"), yp=int((yr > 0).sum()), ny=len(yr), risk=t.risk.median(), years=yr)


def main():
    import learn
    m1 = learn.load()
    m1 = m1[(m1.time >= "2014-12-01") & (m1.time < "2023-01-01")]
    h15, h5 = prep(bars(m1, "15min"), 15), prep(bars(m1, "5min"), 5)
    r5 = pd.read_parquet(ROOT / "work" / "h4b_rt_m5.parquet")
    r15, r5 = prep(bars(r5, "15min"), 15), prep(r5, 5)
    start = r5.time.iloc[0] + pd.Timedelta(days=3)
    L = ["# Liquidity-sweep reels (A, B, C)", "", "Rules and pass rule: research/liquidity_sweep/PLAN.md (written before this run). 0.01 lot ($1 per $1 move), costs included.", "",
         f"Recent: {start:%d %b} to {r5.time.iloc[-1]:%d %b %Y}.", "",
         "| Version | 2015-22 trades | Win % | Net $ | Profit factor | Years positive | Typical stop $ | Recent trades | Recent win % | Recent net $ | Recent PF | WORKS? |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    keep = {}
    for name, fn, hist, rec in (("A. Previous-day 50% sweep (M15)", run_a, h15, r15), ("B. Daily sweep + MSS + FVG (M15)", lambda x: run_mss(x, "B"), h15, r15),
                                ("C. Local sweep + MSS + FVG (M5)", lambda x: run_mss(x, "C"), h5, r5)):
        a = fn(hist)
        a = a[a.bar >= "2015-01-01"] if len(a) else a
        b = fn(rec)
        b = b[b.bar >= start] if len(b) else b
        s, r = stats(a), stats(b)
        ok = s["net"] > 0 and s["pf"] >= 1.15 and s["yp"] >= 6 and s["n"] >= 200 and r["net"] > 0
        L.append(f"| {name} | {s['n']} | {s['win']:.0f} | {s['net']:+.0f} | {s['pf']:.2f} | {s['yp']} of {s['ny']} | {s['risk']:.2f} | {r['n']} | {r['win']:.0f} | {r['net']:+.0f} | {r['pf']:.2f} | {'YES' if ok else 'no'} |")
        keep[name] = (s, a, b)
        print(name, "done", flush=True)
    L += ["", "## Net $ by year", "", "| Version | " + " | ".join(str(y) for y in range(2015, 2023)) + " |", "|---|" + "---|" * 8]
    for name, (s, _, _) in keep.items():
        L.append(f"| {name} | " + " | ".join(f"{s['years'].get(k, 0):+.0f}" for k in range(2015, 2023)) + " |")
    L += ["", "## Exits", ""]
    for name, (_, a, b) in keep.items():
        L.append(f"- {name}: 2015-22 " + (", ".join(f"{k} {v}" for k, v in a.how.value_counts().items()) if len(a) else "none") +
                 "; recent " + (", ".join(f"{k} {v}" for k, v in b.how.value_counts().items()) if len(b) else "none") + ".")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
