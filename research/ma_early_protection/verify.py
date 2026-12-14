"""Checks 1-3 of PLAN.md. Prints a table; exit code 1 on any mismatch."""
import sys, numpy as np, pandas as pd, core
from core import *
core.lower_priority()
rng = np.random.default_rng(7)
P = prepare(); a = P["m1"]; d = P["d"]; bad = 0

# ---- check 2: LINE/TREND and stop candidates = sr.m1_exit_step
e1 = entries_m1(P); n_ok = n_all = 0
w = d.rename(columns={"volume": "tick_volume"})
for k in rng.integers(5000, len(d) - 10, 300):
    for s in (1, -1):
        win = w.iloc[k - 700:k + 1]
        ref = sr.m1_exit_step(win, s, 0.0, 10.0 * s)
        line = (s * a["er"][k] >= sr.M1_STRONG_EFFICIENCY) and (a["atr"][k] >= a["atrmed"][k] - sr.TOL)
        trend = (s * (a["e9"][k] - a["e21"][k]) > 0) and (s * (a["c"][k] - a["e21"][k]) > 0)
        if line: mine = ("LINE", False, (a["e9"][k] if s > 0 else a["e21"][k]) - s * 3.0)
        elif not trend: mine = ("TREND", True, None)
        elif a["loud"][k]: mine = ("TREND", False, a["e21"][k] - s * 0.25 * a["atr"][k])
        else: mine = ("TREND", False, 10.0 * s - s * 3.0)
        n_all += 1
        same = ref["mode"] == mine[0] and ref["exit"] == mine[1] and (mine[2] is None or abs(ref["stop"] - mine[2]) < 0.02)
        n_ok += same
print(f"check 2 (exit rule vs sr.m1_exit_step): {n_ok}/{n_all}"); bad += n_ok != n_all

# ---- check 3: M5 levels + plan = sr.levels + sr.plan
e5 = entries_m5(P); f = P["m5"]; ok3 = tot3 = 0
for n in rng.choice(len(e5["i5"]), 150, replace=False):
    i = e5["i5"][n]
    lows, highs = sr.levels(f["frame"].iloc[max(0, i - 3000):i + 1], f["end"][i])
    su, re = sr.nearest(lows, highs, float(f["c"][i]))
    pl = sr.plan(int(e5["s"][n]), float(a["o"][e5["j"][n]]), core.COSTS["base"]["spread"] * e5["unit"][n] / e5["unit"][n] * 1.0, su, re, float(f["atr"][i]))
    same_levels = (np.isnan(e5["support"][n]) and su is None or su is not None and abs(e5["support"][n] - su) < 1e-6) and (np.isnan(e5["resistance"][n]) and re is None or re is not None and abs(e5["resistance"][n] - re) < 1e-6)
    tot3 += 1; ok3 += same_levels
print(f"check 3 (levels vs sr.levels): {ok3}/{tot3}"); bad += ok3 != tot3
# plan with unit scaling = 1 equals sr.plan
ok3p = 0
for n in rng.choice(len(e5["i5"]), 150, replace=False):
    i = e5["i5"][n]; su, re = e5["support"][n], e5["resistance"][n]
    s = e5["s"][n]; bid = a["o"][e5["j"][n]]
    risk, reward = plan_scaled(np.array([s]), np.array([bid]), np.array([0.27]), np.array([su]), np.array([re]), np.array([f["atr"][i]]), np.array([1.0]))
    pl = sr.plan(int(s), float(bid), 0.27, None if np.isnan(su) else su, None if np.isnan(re) else re, float(f["atr"][i]))
    ok3p += abs(risk[0] - pl["risk"]) < 1e-9 and abs(reward[0] - pl["reward"]) < 1e-9
print(f"check 3b (plan_scaled vs sr.plan): {ok3p}/150"); bad += ok3p != 150

# ---- check 1: scalar reference simulator (independent, trade by trade)
def ref_trade(strategy, ent, n, model, cost, mode):
    s = ent["s"][n]; u = ent["unit"][n]
    sp, slip, sli, cm = (cost[x] * u for x in ("spread", "slip", "slip_in", "comm"))
    ask = sp if s < 0 else 0.0
    if strategy == "m1": j = ent["i"][n] + 1; stop = -6 * u; tgt = 60 * u; hold = HOLD1; risk = None
    else: j = ent["j"][n]; risk = ent["risk"][n]; stop = -risk; tgt = ent["reward"][n]; hold = CAP5
    entry = a["o"][j] + (sp if s > 0 else 0) + s * sli
    G = lambda p: s * (p + ask - entry)
    best = -1e18; armed = False; prev = np.inf
    for step in range(hold):
        k = j + step
        adv = G(a["l"][k] if s > 0 else a["h"][k]); fav = G(a["h"][k] if s > 0 else a["l"][k]); op = G(a["o"][k]); cl = G(a["c"][k])
        if strategy == "m5" and step > 0 and P["cross_at"][k] == -s: return k, op - slip - cm
        if adv <= stop: return k, min(op, stop) - slip - cm
        if fav >= tgt: return k, tgt - cm
        best = max(best, fav)
        if step == hold - 1 or k == len(a["c"]) - 1: return k, cl - slip - cm
        cands = []
        if strategy == "m1":
            if best >= 5 * u - TOL: armed = True
            if armed:
                line = s * a["er"][k] >= 0.35 and a["atr"][k] >= a["atrmed"][k] - 1e-9
                trend = s * (a["e9"][k] - a["e21"][k]) > 0 and s * (a["c"][k] - a["e21"][k]) > 0
                if not line and not trend: return k + 1, G(a["o"][k + 1]) - slip - cm
                if line: lv = G((a["e9"][k] if s > 0 else a["e21"][k]) - s * 3 * u)
                elif a["loud"][k]: lv = G(a["e21"][k] - s * 0.25 * a["atr"][k])
                else: lv = best - 3 * u
                cands.append((1.0 * u, BASE))
                if cl > lv: cands.append((lv, BASE))
        else:
            gap = tgt - fav
            if prev > 0.25 * risk + TOL and 0 <= gap <= 0.25 * risk + TOL: tgt += risk
            prev = tgt - cl
            if best >= 4 * u - TOL: cands.append((max(1.0 * u, best - 4 * u), BASE))
        if model["kind"] == "early" and best >= model["T"] * u - TOL: cands.append((model["L"] * u, EARLY))
        if model["kind"] == "atr" and best >= model["T"] * u - TOL:
            at = a["atr"][k] if strategy == "m1" else P["atr5_at"][k]
            cands.append((best - model["k"] * at, ATRSTOP))
        if cands:
            v = max(c[0] for c in cands)
            if v > stop + 1e-12:
                if cl <= v: return k, (v if mode == "instant" else cl) - slip - cm
                stop = v
    raise RuntimeError

tot = good = 0
for strategy, ent, sim in (("m1", e1, sim_m1), ("m5", e5, sim_m5)):
    for fam in ("baseline", "staged", "break-even", "ATR"):
        m = [x for x in models(strategy) if x[0] == fam][3 if fam != "baseline" else 0][2]
        for mode in ("delayed", "instant"):
            r = sim(P, ent, m, COSTS["base"], mode)
            idx = rng.choice(len(r["net"]), 200, replace=False)
            okc = 0
            for n in idx:
                k, v = ref_trade(strategy, ent, n, m, COSTS["base"], mode)
                okc += (k == r["exit_k"][n]) and abs(v / ent["unit"][n] - r["net"][n]) < 1e-6
            print(f"check 1 {strategy} {fam:10s} {mode:8s}: {okc}/200"); tot += 200; good += okc
bad += good != tot
print("ALL OK" if not bad else "MISMATCH"); sys.exit(1 if bad else 0)
