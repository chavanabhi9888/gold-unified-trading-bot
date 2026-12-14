"""Builds reports/btc/BACKTEST_REPORT.md from the trade files written by run_backtest.py (protocol: PROTOCOL.md). Read-only on everything else."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

REP = Path(r"C:\GOLD_UNIFIED\reports\btc")
rng = np.random.default_rng(20261126)
PER = [("dev 2018-2022", "2018-01-01", "2022-12-31"), ("val 2023-2024", "2023-01-01", "2024-12-31"), ("test 2025-2026", "2025-01-01", "2026-12-31")]


def stats(r: np.ndarray) -> dict:
    n = len(r)
    if n == 0:
        return dict(n=0)
    w, l = r[r > 0].sum(), -r[r < 0].sum()
    cum = np.cumsum(r)
    dd = float((np.maximum.accumulate(np.r_[0, cum])[1:] - cum).max())
    bs = rng.choice(r, size=(10000, n), replace=True).mean(axis=1) if n > 1 else np.array([r.mean()])
    return dict(n=n, win=100 * (r > 0).mean(), avg=r.mean(), total=r.sum(), pf=(w / l if l > 0 else np.inf), dd=dd, lo=np.percentile(bs, 2.5), hi=np.percentile(bs, 97.5))


def f(x, p=2):
    return "–" if x is None or (isinstance(x, float) and np.isnan(x)) else (f"{x:+.{p}f}" if p else f"{x:.0f}")


def row(name, r):
    s = stats(np.asarray(r, float))
    if s["n"] == 0:
        return f"| {name} | 0 | | | | | | |"
    pf = "∞" if s["pf"] == np.inf else f"{s['pf']:.2f}"
    return f"| {name} | {s['n']} | {s['win']:.0f}% | {f(s['avg'], 3)} | {f(s['total'], 1)} | {pf} | {s['dd']:.1f} | [{f(s['lo'], 3)}, {f(s['hi'], 3)}] |"


HEAD = "| | trades | win % | avg R | total R | PF | max DD (R) | 95% interval of avg R |\n|---|---:|---:|---:|---:|---:|---:|---|"


def verdict(df, col):
    r = df[col].to_numpy(float)
    s = stats(r)
    if s["n"] < 30:
        return f"too few trades ({s['n']}) for any conclusion"
    pos = sum(1 for _, a, b in PER if (lambda x: len(x) and x.mean() > 0)(df[(df.signal_time >= a) & (df.signal_time <= b + ' 23:59')][col].to_numpy(float)))
    ok = s["avg"] > 0 and s["lo"] > 0 and pos >= 2
    return ("EVIDENCE of an edge (avg R > 0, lower 95% bound > 0, positive in >= 2 of 3 periods)" if ok else f"no evidence (avg {s['avg']:+.3f}R, lower bound {s['lo']:+.3f}, positive periods {pos}/3)")


L = ["# BTCUSD backtest of the project's strategies", "", "Protocol: `research/btc_backtest/PROTOCOL.md` (written before any result). Data audit: `reports/btc/DATA_AUDIT.md`. Frozen strategy code, no parameter change; costs = recorded spread + frozen slippage ($0.10) as **Base**, plus 2 bp per adverse fill as **Stress**.", ""]
sections = []
summary = []
for name, label in (("p6", "P6"), ("p9b", "P9b"), ("s4", "S4"), ("s4n", "S4N"), ("h4pb", "forward_h4pb"), ("h4b", "forward_h4b")):
    p = REP / f"trades_{name}.csv"
    if not p.exists():
        continue
    df = pd.read_csv(p, parse_dates=["signal_time"])
    df["signal_time"] = df["signal_time"].astype(str)
    sec = [f"## {label}", ""]
    if name == "h4b":
        fn = json.load(open(REP / "h4b_funnel.json"))
        sec += [f"Signals found by the frozen strategy 2018-2026: **{fn['signals']}**. Removed by the frozen 15% cost filter ((spread + $0.20) / stop): **{fn['rejected'].get('cost filter', 0)}**. Traded: **{fn['settled']}**. At BTC's recorded spread the frozen filter removes almost every signal, so the result below rests on a small, selected remainder (the cheapest-spread, widest-stop signals).", ""]
    gp = REP / f"trades_{name}_gross.csv"
    gross_row = []
    if gp.exists():
        g = pd.read_csv(gp)
        gross_row = [row("Gross (spread ~0), all - sensitivity, post-hoc", g.r)]
    sec += ["### Results (one position at a time, frozen backtest convention)", "", HEAD, row("Base, all", df.r), row("Stress, all", df.r_stress)] + gross_row
    for per, a, b in PER:
        d = df[(df.signal_time >= a) & (df.signal_time <= b + " 23:59")]
        sec.append(row(f"Base, {per}", d.r))
    if gross_row:
        sec += ["", "The Gross line uses the same signals and rules with the recorded spread replaced by about zero. It is a post-hoc sensitivity (not in the protocol) that separates what the signals earn before costs from what BTC's quoted spread takes away; it is not a result to trade on."]
        if name == "h4b" and (REP / "h4b_funnel_gross.json").exists():
            fg = json.load(open(REP / "h4b_funnel_gross.json"))
            sec += [f"Without the spread the frozen cost filter removes {fg['rejected'].get('cost filter', 0)} of {fg['signals']} signals; {fg['settled']} are traded."]
    sec += ["", "### Long vs short (Base)", "", HEAD, row("LONG", df[df.side > 0].r), row("SHORT", df[df.side < 0].r), "", "### By year (Base)", "", HEAD]
    for yv, d in df.groupby(df.signal_time.str[:4]):
        sec.append(row(str(yv), d.r))
    sec += ["", "### Exit reasons (Base)", "", df.groupby("rule").r.agg(["count", "mean", "sum"]).round(3).to_markdown(), ""]
    allp = REP / f"trades_{name}_all.csv"
    if allp.exists() and name == "h4pb":
        da = pd.read_csv(allp, parse_dates=["signal_time"])
        sec += ["### Overlapping positions allowed (the live / demo behaviour), Base", "", HEAD, row("all signals", da.r), ""]
    sec += [f"**Verdict (protocol rule, Base):** {verdict(df, 'r')}.", f"**Verdict (Stress):** {verdict(df, 'r_stress')}.", ""]
    sections.append(sec)
    sb, ss = stats(df.r.to_numpy(float)), stats(df.r_stress.to_numpy(float))
    sg = stats(pd.read_csv(gp).r.to_numpy(float)) if gp.exists() else None
    summary.append(f"| {label} | {sb['n']} | {f(sb['avg'], 3)} [{f(sb['lo'], 3)}, {f(sb['hi'], 3)}] | {f(ss['avg'], 3)} | {(f(sg['avg'], 3) + f' (n={sg['n']})') if sg else 'n/a'} | {verdict(df, 'r').split(' (')[0]} |")
L += ["## Summary (average R per trade; Base = recorded spread; the Gross column is a post-hoc sensitivity)", "", "| Strategy | trades (Base) | Base avg R [95% interval] | Stress avg R | Gross avg R | Verdict (protocol rule, Base) |", "|---|---:|---|---:|---|---|"] + summary + [""]
for sec_ in sections:
    L += sec_
p6 = REP / "p6_check.json"
if p6.exists():
    c = json.load(open(p6))
    L += ["## P6 and P9b: what the dollar limits do on BTC", "", f"Frozen limits: S/R-setup stop between ${c['frozen_limits']['MIN_SL']} and ${c['frozen_limits']['MAX_SL']}, zones ${c['frozen_limits']['ZONE_MIN']}-${c['frozen_limits']['ZONE_MAX']}, buffer ${c['frozen_limits']['SL_BUFFER']}; P6 needs a stop of at least 1.5 x ATR(14), P9b 2.5 x. Pattern setups (flags, triple bottom, hammer) are bounded by ATR, not by the $15 cap.", ""]
    for k, v in c.items():
        if k != "frozen_limits":
            L.append(f"- Sample check, {k}: {v['m15_bars']} M15 bars, signals P6 {v['signals']['P6']}, P9b {v['signals']['P9b']}; M15 ATR(14) median ${v['median_atr14_usd']}, 5th percentile ${v['p5_atr14_usd']}.")
    L += ["", "So the S/R setups can fire only in calm periods (ATR(14) below about $10 on M15), mostly 2018-2020; the pattern setups are what trades in the later, volatile years. The full results are in the P6 and P9b sections above.", ""]
bh = [l for l in (REP / "DATA_AUDIT.md").read_text(encoding="utf-8").splitlines() if l.startswith("- dev") or l.startswith("- val") or l.startswith("- test") or l.startswith("Close ")]
L += ["## Benchmark: BTC buy and hold", ""] + bh + ["", "## Caveats", "", "- Swap is not modelled (long about -$24 per 1.0 lot per day).", "- The recorded spread is about $126-128 in almost every bar of 2019-2021 and $30-95 afterwards (see the audit). The 2019-2021 values look like a placeholder rather than real quotes, and they are larger than a whole H4 ATR in 2018-2019. Base results for 2018-2022 are therefore dominated by cost and should be read together with the Gross line.", "- 2018-2021 data covers ~70% of calendar hours (24/5); 24/7 from 2022. Recorded spreads vary from $30 to $128 by year (see the audit).",
      "- S4 and S4N have a long bias in a market that rose 50x; the long/short tables show how much of the result is the market.", "- Eight strategy/cost lines were examined; a single interval barely above zero would be weak evidence."]
(REP / "BACKTEST_REPORT.md").write_text("\n".join(L), encoding="utf-8")
print("\n".join(L))
