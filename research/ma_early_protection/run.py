"""PLAN.md. Research only. `python run.py` -> reports/ma_early_protection/REPORT.md + CSV. About 10 minutes."""
import json, sys, numpy as np, pandas as pd, core
from core import *
core.lower_priority()
OUT = ROOT / "reports" / "ma_early_protection"; OUT.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(20261206)
P = prepare()
ENT = {"m1": entries_m1(P), "m5": entries_m5(P)}
SIM = {"m1": sim_m1, "m5": sim_m5}
NAME = {"m1": "MA 1m", "m5": "MA 5m"}
assert max(e["t"].max() for e in ENT.values()) < np.datetime64("2023-01-01")


def split(e):
    year = e["t"].astype("datetime64[Y]").astype(int) + 1970
    return {"IS": (year >= 2015) & (year <= 2019), "OOS": year >= 2020, "2020": year == 2020, "2021": year == 2021, "2022": year == 2022, "ALL": year >= 2015}, e["t"].astype("datetime64[D]")


def run(st, model, cost="base", mode="delayed"):
    return SIM[st](P, ENT[st], model, COSTS[cost], mode)


def drawdown(x):
    c = np.cumsum(x); return float((np.maximum.accumulate(c) - c).max()) if len(x) else 0.0


def streak(x):
    best = cur = 0
    for v in x < 0:
        cur = cur + 1 if v else 0; best = max(best, cur)
    return best


def stats(r, base, m, kind_trigger):
    x = r["net"][m]; b = base["net"][m]; mf = r["mfe"][m]
    w, l = x[x > 0], x[x <= 0]
    early = np.isin(r["how"][m], EARLY_HOW)
    prem = early & (b > 0) & (b > x + 0.01)
    reached = mf >= kind_trigger
    giveback = lambda z: float((mf[reached] - z[reached]).mean()) if reached.any() else 0.0
    cap = lambda z: float(z[reached].sum() / mf[reached].sum()) if reached.any() and mf[reached].sum() > 0 else 0.0
    return dict(trades=int(m.sum()), net=float(x.sum()), per_trade=float(x.mean()), pf=float(w.sum() / -l.sum()) if l.sum() < 0 else np.inf, win=float((x > 0).mean() * 100),
                avg_win=float(w.mean()) if len(w) else 0.0, avg_loss=float(l.mean()) if len(l) else 0.0, maxdd=drawdown(x), streak=streak(x), premature=int(prem.sum()),
                premature_cost=float((b - x)[prem].sum()), giveback=giveback(x), giveback_base=giveback(b), captured=cap(x) * 100, captured_base=cap(b) * 100,
                gain=float((x - b).mean()), early_exits=int(early.sum()))


def boot(diff, day, draws=2000):
    days, inv = np.unique(day, return_inverse=True)
    s, c = np.bincount(inv, diff), np.bincount(inv)
    pick = rng.integers(0, len(days), (draws, len(days)))
    means = s[pick].sum(1) / c[pick].sum(1)
    return float(np.percentile(means, 0.5)), float(np.percentile(means, 99.5))


def sequence(st, r):
    e = ENT[st]; keep = []; open_until = {1: -1, -1: -1}; day_count = {}
    order = np.argsort(e["t"], kind="stable"); day = e["t"].astype("datetime64[D]")
    j = e["i"] + 1 if st == "m1" else e["j"]
    last_exit = -1
    for n in order:
        if st == "m1":
            if j[n] <= open_until[int(e["s"][n])] or day_count.get(day[n], 0) >= 40: continue
            open_until[int(e["s"][n])] = r["exit_k"][n]; day_count[day[n]] = day_count.get(day[n], 0) + 1
        else:
            if j[n] <= last_exit: continue
            last_exit = r["exit_k"][n]
        keep.append(n)
    return np.array(keep)


rows, chosen, results = [], {}, {}
for st in ("m1", "m5"):
    e = ENT[st]; masks, day = split(e)
    trig0 = 2.0
    mods = models(st)
    base = run(st, mods[0][2]); results[(st, "baseline")] = base
    for fam, label, par in mods[1:]:
        r = run(st, par); results[(st, label)] = r
        rows.append(dict(strategy=NAME[st], family=fam, model=label, is_gain=float((r["net"] - base["net"])[masks["IS"]].mean()), oos_gain=float((r["net"] - base["net"])[masks["OOS"]].mean()),
                         is_per_trade=float(r["net"][masks["IS"]].mean()), oos_per_trade=float(r["net"][masks["OOS"]].mean()), early_exits=int(np.isin(r["how"], EARLY_HOW).sum())))
    print(st, "grid done", flush=True)
grid = pd.DataFrame(rows); grid.to_csv(OUT / "grid.csv", index=False)

verdicts, detail, seq_rows = [], [], []
for st in ("m1", "m5"):
    e = ENT[st]; masks, day = split(e); mods = {l: (f, p) for f, l, p in models(st)}
    base = results[(st, "baseline")]
    bs = {k: stats(base, base, masks[k], trig0 if False else 2.0) for k in ("IS", "OOS", "2020", "2021", "2022")}
    detail.append((st, "baseline", "baseline", bs))
    for fam in ("staged", "break-even", "ATR"):
        g = grid[(grid.strategy == NAME[st]) & (grid.family == fam)]
        pick = g.loc[g.is_gain.idxmax(), "model"]; par = mods[pick][1]; r = results[(st, pick)]
        st_ = {k: stats(r, base, masks[k], 2.0) for k in bs}
        diff = r["net"] - base["net"]; lo, hi = boot(diff[masks["OOS"]], day[masks["OOS"]])
        scen = {}
        for name, (cost, mode) in dict(instant=("base", "instant"), high=("high", "delayed"), low=("low", "delayed")).items():
            rr, bb = run(st, par, cost, mode), run(st, mods["baseline"][1] if False else {"kind": "base"}, cost, mode)
            scen[name] = {k: float((rr["net"] - bb["net"])[masks[k]].mean()) for k in ("IS", "OOS")}
        years = [st_[y]["gain"] for y in ("2020", "2021", "2022")]
        conds = {"OOS gain > 0": st_["OOS"]["gain"] > 0, "CI above 0": lo > 0, "IS gain > 0": st_["IS"]["gain"] > 0, "instant OOS > 0": scen["instant"]["OOS"] > 0,
                 "HIGH-cost OOS > 0": scen["high"]["OOS"] > 0, "OOS max DD not worse": st_["OOS"]["maxdd"] <= bs["OOS"]["maxdd"] + 1e-9, ">=2 of 3 years positive": sum(v > 0 for v in years) >= 2}
        verdict = "PASS" if all(conds.values()) else "FAIL" if (st_["OOS"]["gain"] <= 0 or hi < 0) else "INCONCLUSIVE"
        keep_b, keep_r = sequence(st, base), sequence(st, r)
        sm = lambda r_, kk, k: float(r_["net"][kk][masks["OOS"][kk]].sum()) if k else 0
        seq = dict(base_n=int(masks["OOS"][keep_b].sum()), base_net=float(base["net"][keep_b][masks["OOS"][keep_b]].sum()), base_dd=drawdown(base["net"][keep_b][masks["OOS"][keep_b]]),
                   n=int(masks["OOS"][keep_r].sum()), net=float(r["net"][keep_r][masks["OOS"][keep_r]].sum()), dd=drawdown(r["net"][keep_r][masks["OOS"][keep_r]]))
        verdicts.append(dict(st=st, fam=fam, model=pick, verdict=verdict, ci=(lo, hi), conds=conds, years=years, scen=scen, stats=st_, seq=seq, base=bs))
        print(NAME[st], fam, pick, verdict, flush=True)
json.dump([{k: v for k, v in x.items() if k != "stats" and k != "base"} for x in verdicts], open(OUT / "verdicts.json", "w"), indent=1, default=float)

f = lambda v, p=2: f"{v:+.{p}f}"
L = ["# Early profit protection for MA 1m and MA 5m: historical study (read-only)", "",
     "Run: " + pd.Timestamp.now().strftime("%d %b %Y") + ". Plan written before any result: `research/ma_early_protection/PLAN.md`. Code: `core.py`, `verify.py`, `run.py` (same folder). Nothing was changed in the bot, the configuration, the approval file or the live folder. No approval code was made.", "",
     "## 1. Answer in short", ""]
tab = ["| strategy | family | model chosen in 2015-19 | gain per trade 2015-19 | gain per trade 2020-22 (99% range) | verdict |", "|---|---|---|---|---|---|"]
for v in verdicts:
    tab.append(f"| {NAME[v['st']]} | {v['fam']} | {v['model']} | {f(v['stats']['IS']['gain'])} | {f(v['stats']['OOS']['gain'])} ({f(v['ci'][0])} .. {f(v['ci'][1])}) | **{v['verdict']}** |")
L += tab + ["", "Gain per trade = (model - baseline) on the **same trades**, in today's dollars at 0.01 lot after spread, slippage, commission. Every cross is judged alone, so a model cannot win by taking fewer trades.", ""]
cnt = pd.Series([v["verdict"] for v in verdicts]).value_counts().to_dict()
L += [f"Count: {cnt}.", ""]
L += ["## 2. Baseline (the bot today), same trades, base costs", "", "| strategy | period | trades | net $ | $ per trade | PF | win % | avg win | avg loss | max DD $ | max loss streak |", "|---|---|---|---|---|---|---|---|---|---|---|"]
for st, _, _, bs in detail:
    for k in ("IS", "OOS"):
        s = bs[k]; L.append(f"| {NAME[st]} | {'2015-19' if k == 'IS' else '2020-22'} | {s['trades']} | {s['net']:+,.0f} | {f(s['per_trade'], 3)} | {s['pf']:.2f} | {s['win']:.1f} | {s['avg_win']:.2f} | {s['avg_loss']:.2f} | {s['maxdd']:,.0f} | {s['streak']} |")
L += ["", "The baseline loses on these crosses in both strategies; the comparison below is about doing **less badly or better than the baseline**, not about profit. (The live bots trade the same crosses, so the same applies to them.)", "",
      "## 3. The chosen model of each family, out-of-sample 2020-2022 (and in-sample 2015-2019)", ""]
for v in verdicts:
    s, b = v["stats"], v["base"]
    L += [f"### {NAME[v['st']]} - {v['fam']}: {v['model']} -> **{v['verdict']}**", "", "| measure | baseline 2020-22 | model 2020-22 | baseline 2015-19 | model 2015-19 |", "|---|---|---|---|---|"]
    rowsx = [("trades", "trades", "{:d}"), ("net $ after costs", "net", "{:+,.0f}"), ("$ per trade", "per_trade", "{:+.3f}"), ("profit factor", "pf", "{:.2f}"), ("win rate %", "win", "{:.1f}"), ("average win $", "avg_win", "{:.2f}"),
             ("average loss $", "avg_loss", "{:.2f}"), ("max drawdown $", "maxdd", "{:,.0f}"), ("max consecutive losses", "streak", "{:d}"), ("average give-back $ (trades that reached +2)", "giveback", "{:.2f}"),
             ("profit captured % of best (reached +2)", "captured", "{:.1f}"), ("winners closed too early (count)", "premature", "{:d}")]
    for lab, key, fmt in rowsx:
        bo = b["OOS"][key] if key not in ("premature",) else 0
        L.append(f"| {lab} | {fmt.format(bo) if key != 'giveback' else fmt.format(b['OOS']['giveback_base'] if False else b['OOS']['giveback'])} | {fmt.format(s['OOS'][key])} | {fmt.format(b['IS'][key] if key != 'premature' else 0)} | {fmt.format(s['IS'][key])} |")
    gr = b["OOS"]["giveback"] - s["OOS"]["giveback"]
    L += ["", f"- Winner give-back reduction (2020-22): {gr:+.2f} $ per trade that reached +2 (positive = less given back). Cost of the winners closed too early: {s['OOS']['premature_cost']:+,.0f} $ in total (2020-22).",
          f"- Gain per trade by year 2020 / 2021 / 2022: {f(v['years'][0], 3)} / {f(v['years'][1], 3)} / {f(v['years'][2], 3)}. 99% range 2020-22: {f(v['ci'][0], 3)} .. {f(v['ci'][1], 3)}.",
          f"- Gain per trade under other assumptions (2015-19 / 2020-22): instant stops {f(v['scen']['instant']['IS'], 3)} / {f(v['scen']['instant']['OOS'], 3)}; HIGH costs {f(v['scen']['high']['IS'], 3)} / {f(v['scen']['high']['OOS'], 3)}; LOW costs {f(v['scen']['low']['IS'], 3)} / {f(v['scen']['low']['OOS'], 3)}.",
          "- Rule checks: " + "; ".join(f"{k}: {'yes' if ok else 'NO'}" for k, ok in v["conds"].items()), "",
          f"- With the bot's own sequencing (2020-22): baseline {v['seq']['base_n']} trades, net {v['seq']['base_net']:+,.0f} $, max DD {v['seq']['base_dd']:,.0f}; model {v['seq']['n']} trades, net {v['seq']['net']:+,.0f} $, max DD {v['seq']['dd']:,.0f}. (Sequencing changes which trades are taken, so trade counts differ a little between baseline and model.)", ""]
L += ["## 4. Nearby thresholds (all tested cells; only the chosen cell per family counts for the verdict)", "", "Gain per trade over the baseline, today's $, delayed execution, base costs.", "", "| strategy | model | 2015-19 | 2020-22 | stops moved early |", "|---|---|---|---|---|"]
for _, r in grid.iterrows():
    L.append(f"| {r.strategy} | {r.model} | {f(r.is_gain, 3)} | {f(r.oos_gain, 3)} | {r.early_exits} |")
nbetter = int(((grid.is_gain > 0) & (grid.oos_gain > 0)).sum())
L += ["", f"Cells above the baseline in both periods: {nbetter} of {len(grid)}.", "",
      "## 5. Method (reproducible)", "",
      "- Run `python research/ma_early_protection/verify.py` then `python research/ma_early_protection/run.py` from the project folder (about 10 minutes, low priority).",
      "- Data: GOLD M1 candles 2014-06 to 2022-12 (`research/ma_learn_m1`), server time. 2023-2026 not used. Trades 2015-2022: in-sample 2015-19 (choose), out-of-sample 2020-22 (one look at the chosen cell).",
      "- MA 1m: every EMA 9/21 cross, entry at the next open, stop 6 from the fill, safety target 60, 60-candle limit, +5 -> stop +1, then the LINE / TREND stop and exit of `ma_demo/sr.py`.",
      "- MA 5m: every EMA 20/50 cross of a closed M5 candle before 23:12 server time; stop and target from the bot's support/resistance plan rebuilt from M5 + M15 swing points; +4 -> +1 then 4 behind the best; target +1R when entering the last 0.25R; exit at the first opposite cross of a closed M5 candle (cap 4000 M1 candles).",
      "- Early-protection models only **add** a stop; entries, target, crossover exit and time exit are the bot's. A stop never moves back.",
      "- Prices scaled to today's volatility (unit = M1 ATR(14) at the signal / 1.8). Costs in today's dollars: spread 0.27, entry slip 0.03, stop/market slip 0.12, commission 0. LOW: 0.20 / 0.02 / 0.05. HIGH: 0.40 / 0.08 / 0.30 and 0.20 commission.",
      "- Execution: stop fills at the worse of stop and candle open (gap) minus slippage; market exits at the next open minus slippage; adverse extreme first inside a candle; BUY exits on the Bid, SELL on the Ask. *Delayed* (main): a new stop works from the next candle, and if the candle already closed through it the trade is closed at market. *Instant* (optimistic bound): the stop works at once and is filled at its level minus slippage.",
      "- Checks (`verify.py`): exit rule equals the bot's `sr.m1_exit_step` on 600/600 random decisions; rebuilt support/resistance equals `sr.levels` on 150/150 signals and the plan equals `sr.plan` on 150/150; the fast simulation equals a separate trade-by-trade reference on 200/200 trades for each of 16 combinations (strategy x model type x mode).",
      "- Verdict rules (fixed before the run): PASS needs out-of-sample gain > 0 with the 99% day-block bootstrap range above 0 (delayed, base costs) AND in-sample gain > 0 AND gain > 0 with instant stops AND gain > 0 with HIGH costs AND out-of-sample max drawdown not worse AND positive in at least 2 of 3 years. FAIL = out-of-sample gain <= 0 or range entirely below 0. Otherwise INCONCLUSIVE.",
      "- Definitions: *winner closed too early* = baseline trade ended with a profit, the model ended it with an early/ATR stop and a lower result. *Give-back* = best profit reached minus final result, over trades that reached +2. *Profit captured* = sum of results / sum of best profit over the same trades.", "",
      "## 6. Limitations", "",
      "- **No tick data exists for 2015-2022.** Stops are tested on candles. Where a candle touches both the stop and a favourable price, the stop is assumed first (pessimistic for every model, also the baseline). Real fills inside a candle, quote spikes and the bot's 3-second checking are not modelled; Delayed and Instant bracket the truth.",
      "- The out-of-sample years 2020-22 are not untouched: earlier studies of the baseline bot looked at them. The model choice itself used only 2015-19.",
      "- Prices are scaled to today's volatility; spread, slippage and commission are assumed, not measured per year. The demo ledger shows commission 0 and spread about 0.26. Swap/overnight cost is ignored (MA 5m can hold for hours; the cap is 4000 M1 candles, rare).",
      "- 2023-2026 was not used, by the standing owner rule. Conclusions say nothing about the last three years.",
      "- Every cross is judged alone for the main comparison; the second view applies the bot's sequencing but the bot's real order/skip decisions (spread gate, news pause, time windows other than 23:12, session limits) are not all modelled.",
      "- Many cells were tested (the grid is shown in section 4); only the cell chosen in-sample per family counts, and the interval is 99% for the 8 looks, but a small positive gain can still be luck.",
      "- A PASS would mean better than the baseline, not profitable."]
(OUT / "REPORT.md").write_text("\n".join(L) + "\n", encoding="utf-8")
print("\n".join(L[:30]))
