"""S4 long-only versus short-only on BTCUSD (post-hoc decomposition requested by the owner, 2026-11-26; see PROTOCOL.md amendment 2). Frozen S4 code, no parameter change.
Unlike the long/short rows of BACKTEST_REPORT.md (which split the trades of ONE combined run), each side is run on its own: a short signal no longer blocks a long one and vice versa.
Writes reports/btc/S4_LONG_SHORT.md and trades_s4_{long,short}[_gross].csv."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(r"C:\GOLD_UNIFIED")
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "adapters"))
sys.path.insert(0, str(ROOT / "research" / "btc_backtest"))
import run_backtest as rb  # noqa: E402  (stress cost helper and paths; no side effects without a command)
import s4_adapter as s4  # noqa: E402

REP, WORK = rb.REP, rb.WORK
rng = np.random.default_rng(20261127)
PER = [("dev 2018-2022", "2018-01-01", "2022-12-31"), ("val 2023-2024", "2023-01-01", "2024-12-31"), ("test 2025-2026", "2025-01-01", "2026-12-31")]


def stats(r):
    r = np.asarray(r, float)
    n = len(r)
    if n == 0:
        return None
    w, l = r[r > 0].sum(), -r[r < 0].sum()
    cum = np.cumsum(r)
    bs = rng.choice(r, size=(10000, n), replace=True).mean(axis=1) if n > 1 else np.array([r.mean()])
    return dict(n=n, win=100 * (r > 0).mean(), avg=r.mean(), total=r.sum(), pf=(w / l if l > 0 else np.inf), dd=float((np.maximum.accumulate(np.r_[0, cum])[1:] - cum).max()), lo=np.percentile(bs, 2.5), hi=np.percentile(bs, 97.5))


def row(name, r):
    s = stats(r)
    if s is None:
        return f"| {name} | 0 | | | | | | |"
    pf = "∞" if s["pf"] == np.inf else f"{s['pf']:.2f}"
    return f"| {name} | {s['n']} | {s['win']:.0f}% | {s['avg']:+.3f} | {s['total']:+.1f} | {pf} | {s['dd']:.1f} | [{s['lo']:+.3f}, {s['hi']:+.3f}] |"


HEAD = "| | trades | win % | avg R | total R | PF | max DD (R) | 95% interval of avg R |\n|---|---:|---:|---:|---:|---:|---:|---|"


def run_arm(bt, md1, spec, cm, sig):
    tr = bt.run_backtest(sig, md1, spec, cm, bt.RiskRules(max_trades_per_day=99, max_daily_loss_r=99, max_consecutive_losses=99)).copy()
    out = pd.DataFrame(dict(signal_time=pd.to_datetime(tr["signal_time"]).dt.tz_convert("UTC").dt.tz_localize(None), side=tr["direction"],
                            entry_time=pd.to_datetime(tr["entry_time"]).dt.tz_convert("UTC").dt.tz_localize(None), exit_time=pd.to_datetime(tr["exit_time"]).dt.tz_convert("UTC").dt.tz_localize(None),
                            entry=tr["entry"], rule=tr["exit_reason"], d0=tr["risk"], r=tr["r"], hold_days=(tr["hold_min"] / 1440).round(2)))
    out["r_stress"] = [rb.stress(r, e, d, "stop") for r, e, d in zip(out.r, out.entry, out.d0)]
    out["signal_time"] = out["signal_time"].astype(str)
    return out


def main():
    mods = s4.load()
    bt = mods["bt"]
    h4 = pd.read_parquet(WORK / "BTC_H4_utc.parquet")
    md = s4.make_market_data(mods, h4)
    reg = mods["cand"].REGISTRY
    sigs = reg["S4_TSMOM_H4"](**s4.PARAMS).generate(md)
    sigs = sigs[pd.to_datetime(sigs["time"], utc=True) >= rb.START.tz_localize("UTC")].copy()
    spec = reg["S4_TSMOM_H4"](**s4.PARAMS).exit_spec()
    m1 = pd.read_parquet(WORK / "BTC_M1_utc.parquet")
    mds = {"base": bt.M1Data(m1)}
    m0 = m1.copy()
    m0["spread"] = 0
    mds["gross"] = bt.M1Data(m0)
    cm = bt.CostModel(spread_cap=1e9)
    arms = {"combined": sigs, "long": sigs[sigs["dir"] == 1], "short": sigs[sigs["dir"] == -1]}
    res = {}
    for a, sg in arms.items():
        for cost in ("base", "gross"):
            res[(a, cost)] = run_arm(bt, mds[cost], spec, cm, sg)
            res[(a, cost)].to_csv(REP / f"trades_s4_{a}{'_gross' if cost == 'gross' else ''}.csv", index=False)
            print(a, cost, "signals", len(sg), "trades", len(res[(a, cost)]), flush=True)
    d1 = pd.read_parquet(ROOT / "data" / "btc" / "BTCUSD_D1.parquet")
    L = ["# S4 on BTCUSD: long-only versus short-only", "",
         "Post-hoc decomposition (PROTOCOL.md, amendment 2). Frozen S4 (Donchian-80 on H4, trailing stop 3.0 ATR, initial stop 2.5 ATR, 40-day clock), no parameter change. Each side is run ON ITS OWN, one position at a time, "
         "so a short signal no longer blocks a long one. Costs: Base = recorded spread + frozen $0.10 slippage; Stress = Base + 2 bp per adverse fill; Gross = spread ~0 (sensitivity). S4N has the same signals apart from news blackouts and behaves the same.", "",
         f"Signals 2018-2026: {len(sigs)} ({int((sigs['dir'] == 1).sum())} long, {int((sigs['dir'] == -1).sum())} short).", "", "## Results", "", HEAD]
    for a in ("combined", "long", "short"):
        L += [row(f"{a}, Base", res[(a, 'base')].r), row(f"{a}, Stress", res[(a, 'base')].r_stress), row(f"{a}, Gross", res[(a, 'gross')].r)]
    L += ["", "## By period (Base)", "", HEAD]
    for a in ("long", "short"):
        for per, x, y in PER:
            d = res[(a, "base")]
            L.append(row(f"{a}, {per}", d[(d.signal_time >= x) & (d.signal_time <= y + " 23:59")].r))
    L += ["", "BTC buy and hold over the same periods: " + ", ".join(f"{n} {100 * (d1[(d1.time >= x) & (d1.time <= y)].close.iloc[-1] / d1[(d1.time >= x) & (d1.time <= y)].close.iloc[0] - 1):+.0f}%" for n, x, y in PER) + ".", "", "## By year (Base)", "", HEAD]
    for a in ("long", "short"):
        d = res[(a, "base")]
        for yv, g in d.groupby(d.signal_time.str[:4]):
            L.append(row(f"{a}, {yv}", g.r))
    L += ["", "## How the trades end and how long they last (Base)", ""]
    for a in ("long", "short"):
        d = res[(a, "base")]
        L += [f"**{a}**", "", d.groupby("rule").agg(trades=("r", "size"), avg_R=("r", "mean"), total_R=("r", "sum"), avg_hold_days=("hold_days", "mean")).round(3).to_markdown(), ""]
    for a in ("long", "short"):
        d = res[(a, "base")]
        days = (pd.to_datetime(d.exit_time) - pd.to_datetime(d.entry_time)).dt.total_seconds().sum() / 86400
        L.append(f"- {a}: in the market {days:,.0f} days of about {(d1.time.iloc[-1] - pd.Timestamp('2018-01-01')).days:,} ({100 * days / (d1.time.iloc[-1] - pd.Timestamp('2018-01-01')).days:.0f}%).")
    lo, sh = res[("long", "base")].r.to_numpy(), res[("short", "base")].r.to_numpy()
    diff = np.array([rng.choice(lo, len(lo)).mean() - rng.choice(sh, len(sh)).mean() for _ in range(10000)])
    L += ["", f"- Difference in average R, long minus short (Base): {lo.mean() - sh.mean():+.3f}R, 95% bootstrap interval [{np.percentile(diff, 2.5):+.3f}, {np.percentile(diff, 97.5):+.3f}].", ""]
    (REP / "S4_LONG_SHORT.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
