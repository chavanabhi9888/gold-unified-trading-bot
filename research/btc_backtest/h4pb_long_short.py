"""forward_h4pb on BTCUSD: long-only versus short-only (post-hoc decomposition requested by the owner, PROTOCOL.md amendment 2). Frozen signals (adapters/h4pb_adapter.py history) and the
frozen engine's rules (gold_unified.native_shadow.replay, verified equal to the frozen research engine). Each side is run on its own. Writes reports/btc/H4PB_LONG_SHORT.md."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(r"C:\GOLD_UNIFIED")
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "adapters"))
sys.path.insert(0, str(ROOT / "research" / "btc_backtest"))
import run_backtest as rb  # noqa: E402
from s4_long_short import HEAD, PER, row, stats  # noqa: E402
from gold_unified.native_shadow import replay  # noqa: E402

REP, WORK = rb.REP, rb.WORK
rng = np.random.default_rng(20261128)


def trades_for(cands, h4, side=None):
    pos = {t: i for i, t in enumerate(h4.time)}
    rows = []
    for c in cands:
        if side is not None and int(c["side"]) != side:
            continue
        i = pos.get(pd.Timestamp(c["bar_time"]))
        if i is None:
            continue
        x = replay("forward_h4pb_native", int(c["side"]), c["bar_time"], None, c["sl_dist"], h4.iloc[: i + 40])
        if x.state != "closed":
            continue
        rows.append(dict(signal_time=c["bar_time"], side=int(c["side"]), entry_time=x.entry_time, exit_time=x.exit_time, entry=x.entry_fill, rule=x.rule, bars=x.bars_held, d0=c["sl_dist"], r=x.r_net,
                         r_stress=rb.stress(x.r_net, x.entry_fill, c["sl_dist"], x.rule)))
    return pd.DataFrame(rows)


def main():
    cands = [c for c in rb.adapter_history("h4pb_adapter.py") if pd.Timestamp(c["bar_time"]) >= rb.START]
    base = pd.read_csv(WORK / "raw" / "H4.csv.gz", parse_dates=["time"]).sort_values("time").reset_index(drop=True)
    gross = pd.read_csv(WORK / "raw_gross" / "H4.csv.gz", parse_dates=["time"]).sort_values("time").reset_index(drop=True)
    res, conc = {}, {}
    for a, side in (("combined", None), ("long", 1), ("short", -1)):
        for cost, h4 in (("base", base), ("gross", gross)):
            allt = trades_for(cands, h4, side)
            res[(a, cost)] = rb.one_at_a_time(allt).reset_index(drop=True)
            conc[(a, cost)] = allt
            res[(a, cost)].to_csv(REP / f"trades_h4pb_{a}{'_gross' if cost == 'gross' else ''}.csv", index=False)
            print(a, cost, "signals", sum(1 for c in cands if side is None or int(c['side']) == side), "settled", len(allt), "one-at-a-time", len(res[(a, cost)]), flush=True)
    d1 = pd.read_parquet(ROOT / "data" / "btc" / "BTCUSD_D1.parquet")
    nl, ns_ = sum(1 for c in cands if int(c["side"]) == 1), sum(1 for c in cands if int(c["side"]) == -1)
    L = ["# forward_h4pb on BTCUSD: long-only versus short-only", "",
         "Post-hoc decomposition (PROTOCOL.md, amendment 2). Frozen h4pb (H4 EMA20/50 pullback in the D1 trend, RR 3, 30-bar horizon), no parameter change. Each side is run ON ITS OWN, one position at a time. "
         "Costs: Base = recorded spread (entry); Stress = Base + 2 bp per adverse fill; Gross = spread ~0 (sensitivity, not a result to trade on).", "",
         f"Signals 2018-2026: {len(cands)} ({nl} long, {ns_} short).", "", "## Results (one position at a time)", "", HEAD]
    for a in ("combined", "long", "short"):
        L += [row(f"{a}, Base", res[(a, 'base')].r), row(f"{a}, Stress", res[(a, 'base')].r_stress), row(f"{a}, Gross", res[(a, 'gross')].r)]
    L += ["", "## Overlapping positions allowed (the live / demo behaviour), Base and Gross", "", HEAD]
    for a in ("long", "short"):
        L += [row(f"{a}, Base", conc[(a, 'base')].r), row(f"{a}, Gross", conc[(a, 'gross')].r)]
    L += ["", "## By period (Base, one position at a time)", "", HEAD]
    for a in ("long", "short"):
        d = res[(a, "base")]
        for per, x, y in PER:
            L.append(row(f"{a}, {per}", d[(d.signal_time >= x) & (d.signal_time <= y + " 23:59")].r))
    L += ["", "BTC buy and hold over the same periods: " + ", ".join(f"{n} {100 * (d1[(d1.time >= x) & (d1.time <= y)].close.iloc[-1] / d1[(d1.time >= x) & (d1.time <= y)].close.iloc[0] - 1):+.0f}%" for n, x, y in PER) + ".", "",
          "## By year (Base)", "", HEAD]
    for a in ("long", "short"):
        d = res[(a, "base")]
        for yv, g in d.groupby(d.signal_time.str[:4]):
            L.append(row(f"{a}, {yv}", g.r))
    L += ["", "## Exits (Base)", ""]
    for a in ("long", "short"):
        d = res[(a, "base")]
        L += [f"**{a}**", "", d.groupby("rule").agg(trades=("r", "size"), avg_R=("r", "mean"), total_R=("r", "sum")).round(3).to_markdown(), ""]
    for a in ("long", "short"):
        d = res[(a, "base")]
        L.append(f"- {a}: median stop distance ${d.d0.median():,.0f}; median recorded entry spread as a share of the stop {100 * (base.set_index('time').spread.reindex(pd.to_datetime(d.entry_time)).to_numpy() * 0.01 / d.d0.to_numpy()).__array__().mean():.0f}% (mean).")
    lo, sh = res[("long", "base")].r.to_numpy(), res[("short", "base")].r.to_numpy()
    diff = np.array([rng.choice(lo, len(lo)).mean() - rng.choice(sh, len(sh)).mean() for _ in range(10000)])
    L += ["", f"- Difference in average R, long minus short (Base): {lo.mean() - sh.mean():+.3f}R, 95% bootstrap interval [{np.percentile(diff, 2.5):+.3f}, {np.percentile(diff, 97.5):+.3f}].", ""]
    (REP / "H4PB_LONG_SHORT.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
