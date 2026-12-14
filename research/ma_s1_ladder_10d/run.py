"""MA_S1 hold test. PLAN.md. Reuses the data and flags of research/ma_entry_check_10d (exec of its first part)."""
import pathlib
SRC = pathlib.Path(__file__).resolve().parents[1] / "ma_entry_check_10d" / "run.py"
exec(compile(SRC.read_text(encoding="utf-8").split("# ------------------------------------------------------------------ one simulation")[0], str(SRC), "exec"))
OUT = ROOT / "reports" / "ma_s1_ladder_10d"


def closed_idx(t, c):
    while c + 1 < len(tm) and tm[c + 1] + 60 <= t:
        c += 1
    return c


def owner_lock(gain):
    if gain >= 2.0 - 1e-9:
        return gain - 0.5
    if gain >= 1.5 - 1e-9:
        return -0.5
    return None


def sim(i, slip, hold_s, fast_at, ladder, trendhold):
    s = int(cross[i]); tc = tm[i] + 60
    k = int(np.searchsorted(T, tc + DELAY))
    if k >= len(T) - 2:
        return None
    fill = A[k] if s > 0 else B[k]
    end = T[k] + 3600
    j1 = int(np.searchsorted(T, end))
    best, ex, why, tex = fill, None, "time", end
    c = closed_idx(T[k], int(np.searchsorted(tm + 60, T[k], side="right")) - 1)
    sl, tp = fill - s * 2.5, fill + s * 4.0
    for j in range(k + 1, min(j1 + 1, len(T))):
        px = B[j] if s > 0 else A[j]
        t = T[j]
        c = closed_idx(t, c)
        if s * (px - sl) <= 0:
            gap = s * (px - sl) < -0.05
            ex, tex = (px if gap else sl) - s * slip, t
            why = "stop" if s * (sl - fill) < 0 else "trail stop"
            break
        if s * (px - tp) >= 0:
            ex, why, tex = tp, "target", t
            break
        if s * (px - best) > 0:
            best = px
        gain = s * (best - fill)
        waiting = (t - T[k]) < hold_s and not (fast_at is not None and gain >= fast_at)
        if not waiting:
            lock = owner_lock(gain) if ladder else sr.s1_lock_gain(gain)
            if lock is not None:
                if trendhold and (trend_up[c] if s > 0 else trend_dn[c]):
                    lock = min(lock, sr.s1_trend_lock(gain))
                new_sl = fill + s * lock
                if s * (new_sl - sl) > 0.005:
                    if s * (px - new_sl) <= 0:
                        ex, why, tex = px, "closed at market (stop already passed)", t
                        break
                    sl = new_sl
        if t >= end:
            ex, why, tex = px, "time", t
            break
    if ex is None:
        px = B[min(j1, len(T) - 1)] if s > 0 else A[min(j1, len(T) - 1)]
        ex, why, tex = px, "time", end
    return dict(i=i, s=s, tfill=T[k], tex=tex, fill=fill, ex=ex, pnl=s * (ex - fill), why=why, day=pd.Timestamp(tc, unit="s").date())


CASES = {"A NOW": (0, None, False, True), "B BUILT (wait 8 / +3, old ladder)": (480, 3.0, False, True), "C owner ladder, no wait, no trend hold": (0, None, True, False),
         "D owner ladder + wait 8 / +3, no trend hold": (480, 3.0, True, False), "E owner ladder + wait 8 / +3 + trend hold": (480, 3.0, True, True), "F owner ladder + trend hold, no wait": (0, None, True, True)}
SIM = {(slip, name): {i: sim(i, slip, *v) for i in idx} for slip in (0.12, 0.30) for name, v in CASES.items()}
print("simulated", flush=True)


def select(slip, name):
    out, openx, perday = [], [], {}
    for i in idx:
        r = SIM[(slip, name)][i]
        if r is None:
            continue
        f = flags[i]
        if perday.get(r["day"], 0) >= CAP:
            continue
        live = [(x, sd) for x, sd in openx if x > r["tfill"]]
        if any(sd != r["s"] for _, sd in live):
            continue
        if f["quiet"] and live:
            continue
        if f["trend"] or f["pattern"]:                                                  # live entry check
            continue
        out.append(r); openx.append((r["tex"], r["s"])); perday[r["day"]] = perday.get(r["day"], 0) + 1
    return pd.DataFrame(out)


def stats(r):
    ds = r.groupby("day").pnl.sum(); eq = r.pnl.cumsum()
    v = ds.to_numpy(); bs = v[np.random.default_rng(7).integers(0, len(v), (4000, len(v)))].sum(1)
    return dict(n=len(r), win=(r.pnl > 0).mean(), avg=r.pnl.mean(), total=r.pnl.sum(), pos=int((ds > 0).sum()), days=len(ds), worst=ds.min(), dd=float((eq.cummax() - eq).max()), lo=float(np.percentile(bs, 2.5)), hi=float(np.percentile(bs, 97.5)))


L = ["# MA 1m scalp: wait before moving the stop, last 10 days", "", "Plan: research/ma_s1_ladder_10d/PLAN.md (written before any result). Read-only; nothing changed or deployed. Live entry rules in every case. 0.01 lot.", ""]
res = {}
for slip in (0.12, 0.30):
    L += [f"### Slippage {slip}", "", "| Case | Trades | Win % | Avg $ | Total $ | Positive days | Worst day $ | Max drawdown $ | Total 95% range |", "|---|---|---|---|---|---|---|---|---|"]
    for name in CASES:
        r = select(slip, name); res[(slip, name)] = stats(r); x = res[(slip, name)]
        L.append(f"| {name} | {x['n']} | {x['win']*100:.0f} | {x['avg']:.2f} | {x['total']:.1f} | {x['pos']}/{x['days']} | {x['worst']:.1f} | {x['dd']:.1f} | {x['lo']:.0f} to {x['hi']:.0f} |")
    L.append("")
L += ["How trades ended (slippage 0.12):", "", "| Case | Exit | Trades | Avg $ | Total $ |", "|---|---|---|---|---|"]
for name in CASES:
    for w, g in select(0.12, name).groupby("why"):
        L.append(f"| {name} | {w} | {len(g)} | {g.pnl.mean():.2f} | {g.pnl.sum():.1f} |")
L.append("")
base = "A NOW"
for name in list(CASES)[1:]:
    ok = all(res[(s, name)]["total"] > res[(s, base)]["total"] and res[(s, name)]["worst"] >= res[(s, base)]["worst"] - 10 and res[(s, name)]["dd"] <= res[(s, base)]["dd"] + 10 for s in (0.12, 0.30))
    L.append(f"- {name}: **{'BETTER' if ok else 'NOT BETTER'}** than NOW (rule fixed in PLAN.md); change at 0.12: {res[(0.12, name)]['total']-res[(0.12, base)]['total']:+.1f}, at 0.30: {res[(0.30, name)]['total']-res[(0.30, base)]['total']:+.1f}")
L += ["", "Limits: 7 trading days, ~250 trades; read the 95% range. The replay is not the real fills; stop-outs add fixed slippage. Daily loss stop and health checks are not simulated."]
(OUT / "REPORT.md").write_text("\n".join(L), encoding="utf-8")
print("\n".join(L))
