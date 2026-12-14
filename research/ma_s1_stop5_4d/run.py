"""MA_S1 stop 5 / no timing rules / ADX 25, last 4 days. PLAN.md."""
import pathlib
SRC = pathlib.Path(__file__).resolve().parents[1] / "ma_entry_check_10d" / "run.py"
code = SRC.read_text(encoding="utf-8").split("# ------------------------------------------------------------------ one simulation")[0]
code = code.replace('"ma_entry_check_ticks.parquet"', '"ma_s1_stop4_ticks.parquet"').replace('"ma_entry_check_candles.parquet"', '"ma_s1_stop4_candles.parquet"').replace("DAYS, DELAY, CAP = 10,", "DAYS, DELAY, CAP = 6,")
code = code.replace('WORK = ROOT / "work" / "ma_scalp"', 'WORK = ROOT')
exec(compile(code, str(SRC), "exec"))
OUT = ROOT / "reports" / "ma_s1_stop5_4d"
IST = 19800
DAYS_IST = [pd.Timestamp(f"2026-12-{x:02d}").date() for x in (7, 8, 9, 10)]
ADX = {i: sr.adx15(dd.iloc[max(0, i - 1500):i + 1]) for i in idx}


def sim(i, slip, case):
    s = int(cross[i]); tc = tm[i] + 60
    k = int(np.searchsorted(T, tc + DELAY))
    if k >= len(T) - 2:
        return None
    fill = A[k] if s > 0 else B[k]
    end = T[k] + 3600
    j1 = int(np.searchsorted(T, end))
    best, ex, why, tex = fill, None, "time", end
    now = case == "NOW"
    sl, tp = fill - s * (2.5 if now else 5.0), fill + s * 4.0
    for j in range(k + 1, min(j1 + 1, len(T))):
        px = B[j] if s > 0 else A[j]; t = T[j]
        if s * (px - sl) <= 0:
            gap = s * (px - sl) < -0.05
            ex, tex = (px if gap else sl) - s * slip, t
            why = "stop" if s * (sl - fill) < 0 else "locked stop"
            break
        if s * (px - tp) >= 0:
            ex, why, tex = tp, "target", t
            break
        if s * (px - best) > 0:
            best = px
        gain, held = s * (best - fill), t - T[k]
        if now and sr.quick_exit("MA_S1", held, gain):
            ex, why, tex = px, "quick exit", t
            break
        if not (now and sr.s1_waiting(held, gain)):
            lock = sr.s1_lock_gain(gain)
            if lock is not None:
                new_sl = fill + s * lock
                if s * (new_sl - sl) > 0.005:
                    if s * (px - new_sl) <= 0:
                        ex, why, tex = px, "locked stop", t
                        break
                    sl = new_sl
        if t >= end:
            ex, why, tex = px, "time", t
            break
    if ex is None:
        px = B[min(j1, len(T) - 1)] if s > 0 else A[min(j1, len(T) - 1)]
        ex, why, tex = px, "time", end
    return dict(i=i, s=s, tfill=T[k], tex=tex, fill=fill, ex=ex, pnl=s * (ex - fill), why=why, day=pd.Timestamp(T[k] + IST, unit="s").date())


SIM = {(slip, c): {i: sim(i, slip, c) for i in idx} for slip in (0.12, 0.30) for c in ("NOW", "NEW")}


def select(slip, c, adx):
    out, openx, perday = [], [], {}
    for i in idx:
        r = SIM[(slip, c)][i]
        if r is None or r["day"] not in DAYS_IST or perday.get(r["day"], 0) >= CAP:
            continue
        f = flags[i]
        if adx and (ADX[i] is None or ADX[i] < 25):
            continue
        live = [(x, sd) for x, sd in openx if x > r["tfill"]]
        if any(sd != r["s"] for _, sd in live) or (f["quiet"] and live) or f["trend"] or f["pattern"]:
            continue
        out.append(r); openx.append((r["tex"], r["s"])); perday[r["day"]] = perday.get(r["day"], 0) + 1
    return pd.DataFrame(out)


NAMES = {("NOW", False): "NOW (live today)", ("NOW", True): "NOW + ADX 25", ("NEW", False): "Stop 5, no timing rules", ("NEW", True): "Stop 5, no timing rules + ADX 25"}
L = ["# MA 1m scalp: stop 5.00, no timing rules, ADX 25, 7-10 Dec 2026", "", "Plan: research/ma_s1_stop5_4d/PLAN.md. Read-only. 0.01 lot.", ""]
res = {}
for slip in (0.12, 0.30):
    L += [f"### Slippage {slip}", "", "| Case | Trades | Win % | Avg $ | Total $ | Mon 7 | Tue 8 | Wed 9 | Thu 10 | Max drawdown $ |", "|---|---|---|---|---|---|---|---|---|---|"]
    for key, name in NAMES.items():
        r = select(slip, *key); ds = r.groupby("day").pnl.sum().reindex(DAYS_IST, fill_value=0.0); eq = r.pnl.cumsum()
        res[(slip,) + key] = dict(total=r.pnl.sum(), worst=ds.min())
        L.append(f"| {name} | {len(r)} | {(r.pnl > 0).mean()*100:.0f} | {r.pnl.mean():.2f} | {r.pnl.sum():.1f} | " + " | ".join(f"{v:.1f}" for v in ds) + f" | {float((eq.cummax() - eq).max()):.1f} |")
    L.append("")
L += ["How trades ended (slippage 0.12):", "", "| Case | Exit | Trades | Avg $ | Total $ |", "|---|---|---|---|---|"]
for key, name in NAMES.items():
    for w, g in select(0.12, *key).groupby("why"):
        L.append(f"| {name} | {w} | {len(g)} | {g.pnl.mean():.2f} | {g.pnl.sum():.1f} |")
ok = all(res[(s, "NEW", True)]["total"] > res[(s, "NOW", True)]["total"] and res[(s, "NEW", True)]["worst"] >= res[(s, "NOW", True)]["worst"] - 10 for s in (0.12, 0.30))
L += ["", f"- Stop 5 + no timing + ADX vs NOW + ADX: **{'BETTER' if ok else 'NOT BETTER'}**", "", "Replay takes more trades than the real bot (no drift / stale skips). 4 days only."]
(OUT / "REPORT.md").write_text("\n".join(L), encoding="utf-8")
print("\n".join(L))
