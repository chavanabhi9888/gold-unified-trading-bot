"""Daily trend-following and buy-and-hold on gold (PLAN.md). Research only. Writes reports/daily_trend/REPORT.md and equity.png."""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports" / "daily_trend"
COST_USD = 0.36
SWAP_LONG_YR, SWAP_SHORT_YR = -0.7475 * 365 / 3650, 0.1653 * 365 / 3650     # fractions a year at 0.01 lot (1 oz) and price 3650: -7.47% / +1.65% (PLAN.md)


def positions(d, v):
    c, h, l = d.close, d.high, d.low
    if v == "BH":
        return pd.Series(1.0, index=d.index)
    if v == "T200":
        return (c > c.rolling(200).mean()).astype(float).where(c.rolling(200).mean().notna(), 0.0)
    if v == "X50":
        a, b = c.rolling(50).mean(), c.rolling(200).mean()
        return (a > b).astype(float).where(b.notna(), 0.0)
    if v == "D55":
        hh55, ll55 = h.rolling(55).max().shift(1), l.rolling(55).min().shift(1)
        hh20, ll20 = h.rolling(20).max().shift(1), l.rolling(20).min().shift(1)
        pos, out = 0, []
        for i in range(len(d)):
            ci = c.iat[i]
            if pos > 0 and ci < ll20.iat[i]:
                pos = 0
            elif pos < 0 and ci > hh20.iat[i]:
                pos = 0
            if pos == 0:
                if ci > hh55.iat[i]:
                    pos = 1
                elif ci < ll55.iat[i]:
                    pos = -1
            out.append(float(pos))
        return pd.Series(out, index=d.index)
    if v == "M12":
        mom = c > c.shift(252)
        month_end = d.time.dt.to_period("M").ne(d.time.dt.to_period("M").shift(-1))
        sig = mom.where(month_end).ffill().fillna(False).astype(float)
        return sig.where(c.shift(252).notna(), 0.0)
    raise ValueError(v)


def returns(d, pos_close, swap):
    """pos_close[i] = position decided at close i, held from open i+1."""
    o, c = d.open.to_numpy(), d.close.to_numpy()
    held = pos_close.shift(1).fillna(0.0).to_numpy()            # position during day i
    prev = np.concatenate([[0.0], held[:-1]])                   # position during day i-1 (until open i)
    pc = np.concatenate([[np.nan], c[:-1]])
    r = np.zeros(len(d))
    for i in range(1, len(d)):
        if held[i] == prev[i]:
            r[i] = held[i] * (c[i] / pc[i] - 1)
        else:                                                   # switch at the open of day i
            r[i] = prev[i] * (o[i] / pc[i] - 1) + held[i] * (c[i] / o[i] - 1)
            r[i] -= abs(held[i] - prev[i]) * COST_USD / o[i]
    if swap:
        gap = d.time.diff().dt.days.fillna(1).clip(lower=1).to_numpy()     # calendar days since the last candle (weekend = 3)
        yr = np.where(prev > 0, SWAP_LONG_YR, np.where(prev < 0, SWAP_SHORT_YR, 0.0))
        r += np.abs(prev) * yr * gap / 365.0
    trades = int((np.abs(np.diff(np.concatenate([[0.0], held]))) > 0).sum())
    return pd.Series(r, index=d.time), held, trades


def metrics(r, held):
    if len(r) < 2:
        return {}
    eq = (1 + r).cumprod()
    years = (r.index[-1] - r.index[0]).days / 365.25
    cagr = eq.iloc[-1] ** (1 / years) - 1 if years > 0 else np.nan
    dd = (eq / eq.cummax() - 1).min()
    yr = (1 + r).groupby(r.index.year).prod() - 1
    return dict(cagr=100 * cagr, dd=100 * dd, mar=(cagr / -dd) if dd < 0 else np.nan, ypos=f"{int((yr > 0).sum())} of {len(yr)}",
                worst=100 * yr.min(), inmkt=100 * float((np.asarray(held) != 0).mean()), total=100 * (eq.iloc[-1] - 1))


def main():
    d = pd.read_parquet(ROOT / "data" / "gold" / "D1.parquet").sort_values("time").reset_index(drop=True)
    versions = {"BH": "Buy and hold", "T200": "Long above the 200-day average", "X50": "Long when 50-day avg > 200-day avg",
                "D55": "Donchian 55/20, long and short", "M12": "12-month momentum, long-only (monthly)"}
    periods = {"2001-2026": ("2001-01-01", "2027-01-01"), "2001-2012": ("2001-01-01", "2013-01-01"),
               "2013-2026": ("2013-01-01", "2027-01-01"), "2025-2026": ("2025-01-01", "2027-01-01")}
    R, L = {}, ["# Daily trend-following and buy-and-hold on gold", "",
                "Rules and pass rule: research/daily_trend/PLAN.md (written before this run). Standard GOLD daily candles 4 Jun 2001 - 10 Dec 2026. "
                "Decisions at the daily close, action at the next open. 1x the gold price, no leverage.", "",
                "Costs: $0.36 per entry or exit. Swap A = none (the demo account charged none). Swap B = today's listed XM swap applied all the way back "
                "(BUY -7.5% a year, SELL +1.65% a year).", ""]
    for v in versions:
        pos = positions(d, v)
        for sw in (False, True):
            r, held, n = returns(d, pos, sw)
            R[(v, sw)] = (r, pd.Series(held, index=d.time), n)
    for pname, (a, b) in periods.items():
        L += [f"## {pname}", "", "| Version | Swap | Growth % | CAGR % | Max drawdown % | CAGR / drawdown | Years positive | Worst year % | Time in market % | Trades |",
              "|---|---|---|---|---|---|---|---|---|---|"]
        for v, name in versions.items():
            for sw in (False, True):
                r, held, n = R[(v, sw)]
                m_ = (r.index >= a) & (r.index < b)
                m = metrics(r[m_], held[m_])
                tr = int((np.abs(np.diff(np.concatenate([[0.0], held[m_].to_numpy()]))) > 0).sum())
                L.append(f"| {name} | {'B' if sw else 'A'} | {m['total']:+.0f} | {m['cagr']:+.1f} | {m['dd']:.0f} | {m['mar']:.2f} | {m['ypos']} | {m['worst']:+.0f} | {m['inmkt']:.0f} | {tr} |")
        L.append("")
    # $ at 0.01 lot since 2015 (1 oz): sum of daily $ moves x position
    L += ["## Since 1 Jan 2015 at 0.01 lot (1 oz), in $ (to compare with the bots)", "", "| Version | Swap A $ | Swap B $ |", "|---|---|---|"]
    px = d.set_index("time").close
    for v, name in versions.items():
        cells = []
        for sw in (False, True):
            r, held, n = R[(v, sw)]
            prevpx = px.shift(1)
            usd = (r * prevpx)[r.index >= "2015-01-01"].sum()
            cells.append(f"{usd:+,.0f}")
        L.append(f"| {name} | " + " | ".join(cells) + " |")
    # verdict
    full = {v: metrics(*[R[(v, True)][0], R[(v, True)][1]]) for v in versions}
    half = lambda v, a, b: metrics(R[(v, True)][0][(R[(v, True)][0].index >= a) & (R[(v, True)][0].index < b)], R[(v, True)][1][(R[(v, True)][1].index >= a) & (R[(v, True)][1].index < b)])
    L += ["", "## Verdict (swap B, rule in PLAN.md)", ""]
    for v in ("T200", "X50", "D55", "M12"):
        h1, h2 = half(v, "2001-01-01", "2013-01-01"), half(v, "2013-01-01", "2027-01-01")
        c1 = h1["cagr"] > 0 and h2["cagr"] > 0
        c2 = full[v]["dd"] >= 0.6 * full["BH"]["dd"]
        c3 = full[v]["mar"] >= full["BH"]["mar"]
        L.append(f"- {versions[v]}: CAGR>0 both halves {'yes' if c1 else 'no'} ({h1['cagr']:+.1f}% / {h2['cagr']:+.1f}%); drawdown <= 60% of buy-and-hold's {'yes' if c2 else 'no'} "
                 f"({full[v]['dd']:.0f}% vs {full['BH']['dd']:.0f}%); CAGR/drawdown >= buy-and-hold's {'yes' if c3 else 'no'} ({full[v]['mar']:.2f} vs {full['BH']['mar']:.2f}) "
                 f"-> **{'WORTH A DEMO TEST' if c1 and c2 and c3 else 'NOT BETTER'}**")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "REPORT.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    chart(R, versions)
    print("\n".join(L))


def chart(R, versions):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    cols = {"BH": "#257de0", "T200": "#f47230", "X50": "#00b894", "D55": "#f2a600", "M12": "#6a4ce2"}
    fig, ax = plt.subplots(figsize=(11, 5))
    for v, name in versions.items():
        r = R[(v, True)][0]
        eq = (1 + r).cumprod()
        ax.plot(eq.index, eq.values, color=cols[v], lw=2, label=name)
    ax.set_yscale("log")
    from matplotlib.ticker import FixedLocator, NullFormatter
    ax.yaxis.set_major_locator(FixedLocator([0.3, 0.5, 1, 2, 3]))
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"${v:g}"))
    ax.yaxis.set_minor_formatter(NullFormatter())
    ax.axhline(1, color="#c2c2c2", lw=1)
    ax.set_ylabel("growth of $1 (log scale), swap B", color="#666666")
    ax.set_title("Gold daily: buy-and-hold vs trend-following, 2001-2026 (costs and today's swap included)", loc="left", fontsize=10, color="#191919")
    ax.grid(axis="y", color="#e7e7e7", lw=0.6)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.legend(frameon=False, fontsize=8, loc="upper left")
    fig.tight_layout()
    fig.savefig(OUT / "equity.png", dpi=130)
    plt.close(fig)


if __name__ == "__main__":
    main()
