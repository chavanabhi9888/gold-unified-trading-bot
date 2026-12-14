"""Runs the frozen strategy (PLAN.md) on data set A (M1 candles) and B (real ticks) and writes reports/m15_m5_m1/. Research only."""
import hashlib
from pathlib import Path

import numpy as np
import pandas as pd

import engine as e

ROOT = Path(__file__).resolve().parents[2]
M1_FILE = ROOT / "work" / "repro_s4" / "src" / "datastore" / "GOLD_M1.parquet"
TICKS = ROOT / "work" / "m15m5m1_ticks"
OUT = ROOT / "reports" / "m15_m5_m1"
DEV, VAL = pd.Timestamp("2015-01-01"), pd.Timestamp("2023-01-01")
POINT = 0.01
SEED, DRAWS = 20261128, 20000


def load_candles():
    d = pd.read_parquet(M1_FILE, columns=["time", "open", "high", "low", "close", "spread"])
    d["time"] = d.time.dt.tz_localize(None)                                            # UTC
    d = d[d.time >= DEV - pd.Timedelta(days=200)].sort_values("time").drop_duplicates("time").reset_index(drop=True)
    d["spread"] = d.spread.astype(float).where(d.spread > 0).ffill().fillna(35) * POINT
    return d


def load_ticks():
    files = sorted(TICKS.glob("*.npz"))
    parts = [np.load(f) for f in files]
    ms = np.concatenate([p["ms"] for p in parts])
    bid = np.concatenate([p["bid"] for p in parts]) / 100.0
    ask = np.concatenate([p["ask"] for p in parts]) / 100.0
    assert (np.diff(ms) >= 0).all()
    return ms, bid, ask


def tick_candles(ms, bid, ask):
    minute = ms // 60000
    first = np.flatnonzero(np.r_[True, np.diff(minute) != 0])
    last = np.r_[first[1:], len(ms)] - 1
    return pd.DataFrame(dict(time=(minute[first] * 60000).astype("datetime64[ms]").astype("datetime64[ns]"), open=bid[first], high=np.maximum.reduceat(bid, first),
                             low=np.minimum.reduceat(bid, first), close=bid[last], spread=ask[first] - bid[first]))


# ------------------------------------------------------------------------------------------------ numbers
def fall_and_streak(d):
    u = d.sort_values("exit_time").net.to_numpy()
    eq = np.r_[0.0, u.cumsum()]
    run = best = 0
    for v in u:
        run = run + 1 if v < 0 else 0
        best = max(best, run)
    return float((np.maximum.accumulate(eq) - eq).max()), best


def month_range(d):
    g = d.groupby(d.entry_time.dt.to_period("M")).net.agg(["sum", "size"]).to_numpy()
    pick = np.random.default_rng(SEED).integers(0, len(g), (DRAWS, len(g)))
    means = g[:, 0][pick].sum(1) / g[:, 1][pick].sum(1)
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def wilson(k, n):
    z = 1.96
    p = k / n
    mid = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return 100 * (mid - half), 100 * (mid + half)


def profit_factor(u):
    lost = -u[u < 0].sum()
    return float(u[u > 0].sum() / lost) if lost > 0 else float("inf")


def numbers(d):
    if not len(d):
        return {"Total trades": 0}
    u = d.net.to_numpy()
    fall, streak = fall_and_streak(d)
    wins = int((u > 0).sum())
    lo, hi = month_range(d)
    wl, wh = wilson(wins, len(d))
    losses = u[u <= 0]
    need = 100 * -losses.mean() / (u[u > 0].mean() - losses.mean()) if wins and len(losses) else float("nan")
    share = lambda r: f"{int((d.rule == r).sum())} ({100 * (d.rule == r).mean():.1f}%)"
    return {"Total trades": len(d), "BUY trades": int((d.side == "BUY").sum()), "SELL trades": int((d.side == "SELL").sum()), "Winning trades": wins, "Losing trades": len(d) - wins,
            "Win rate": f"{100 * wins / len(d):.1f}% (95% range {wl:.1f} to {wh:.1f})", "Win rate needed to break even": f"{need:.1f}%",
            "Gross P/L (Bid to Bid, before costs) $": f"{d.gross.sum():+.2f}", "Spread cost $": f"{-d.spread_cost.sum():.2f}", "Commission $": f"{-d.commission.sum():.2f}",
            "Slippage $": f"{-d.slippage.sum():.2f}", "Net P/L $": f"{u.sum():+.2f}", "Average net per trade $": f"{u.mean():+.3f}", "95% range of the average (months resampled) $": f"{lo:+.3f} to {hi:+.3f}",
            "Average gross per trade $": f"{d.gross.mean():+.3f}", "Profit factor": f"{profit_factor(u):.2f}", "Largest fall, closed trades $": f"{fall:.2f}", "Longest losing streak": streak,
            "Average holding time": f"{d.hold_seconds.mean():.0f} seconds", "Target hit": share("target"), "Stop hit": share("stop"), "Time exit": share("time"),
            "Average winning trade $": f"{u[u > 0].mean():+.3f}" if wins else "-", "Average losing trade $": f"{losses.mean():+.3f}" if len(losses) else "-",
            "Worst trade $": f"{u.min():+.2f}", "Trades that lost more than $3 (gaps)": int((u < -3.005).sum())}


def side_table(columns):
    keys = list(dict.fromkeys(k for c in columns.values() for k in c))
    return ["| | " + " | ".join(columns) + " |", "|---" * (len(columns) + 1) + "|"] + [f"| {k} | " + " | ".join(str(c.get(k, "-")) for c in columns.values()) + " |" for k in keys]


def group_table(d, key, label, order=None):
    L = [f"| {label} | trades | win % | net $ | average $ | profit factor |", "|---" * 6 + "|"]
    groups = {k: x for k, x in d.groupby(key, observed=True)}
    for k in (order if order is not None else sorted(groups)):
        if k not in groups:
            L.append(f"| {k} | 0 | - | - | - | - |")
            continue
        u = groups[k].net.to_numpy()
        L.append(f"| {k} | {len(u)} | {100 * (u > 0).mean():.1f} | {u.sum():+.2f} | {u.mean():+.3f} | {profit_factor(u):.2f} |")
    return L


def concentration(d):
    by_month = d.groupby(d.entry_time.dt.to_period("M")).net.sum()
    best = by_month.idxmax()
    top = d.net.sort_values(ascending=False)
    return {"net": float(d.net.sum()), "best month": f"{best} ({by_month.max():+.2f})", "worst month": f"{by_month.idxmin()} ({by_month.min():+.2f})", "months": len(by_month),
            "profitable months": int((by_month > 0).sum()), "without best month": float(d.net.sum() - by_month.max()), "without worst month": float(d.net.sum() - by_month.min()),
            "without 5 best trades": float(top.iloc[5:].sum()), "without 10 best trades": float(top.iloc[10:].sum())}


def details(d, funnel, title):
    L = [f"## {title}: setups and rejections", "", "| Step | count |", "|---|---|"] + [f"| {k} | {v:,} |" for k, v in funnel.items()] + [""]
    L += [f"**Skipped because the structural stop would lose more than $3: {funnel['rejected: structural stop would lose more than $3']:,}.**", ""]
    if not len(d):
        return L + ["No completed trades.", ""]
    d = d.assign(year=d.entry_time.dt.year, month=d.entry_time.dt.strftime("%Y-%m"),
                 bucket=pd.cut(d.entry_spread.round(2), [-1, 0.20, 0.30, 0.40], labels=["$0.20 or less", "$0.21 to $0.30", "$0.31 to $0.40"]))
    L += [f"## {title}: BUY and SELL", ""] + side_table({s: numbers(d[d.side == s]) for s in ("BUY", "SELL")}) + [""]
    L += [f"## {title}: by spread at entry", ""] + group_table(d, "bucket", "spread", ["$0.20 or less", "$0.21 to $0.30", "$0.31 to $0.40"]) + [""]
    c = concentration(d)
    L += [f"## {title}: dependence on one month or a few trades", "", "| | value |", "|---|---|"] + [f"| {k} | {f'{v:+.2f}' if isinstance(v, float) else v} |" for k, v in c.items()] + [""]
    L += [f"## {title}: by year", ""] + group_table(d, "year", "year") + [""]
    L += [f"## {title}: by month", ""] + group_table(d, "month", "month") + [""]
    return L


def verdict(a, dev, val, b):
    n, buy, sell = len(a), int((a.side == "BUY").sum()), int((a.side == "SELL").sum())
    enough = n >= 300 and buy >= 100 and sell >= 100
    c = concentration(a) if n else None
    checks = {
        f"Sample: {n} trades (need 300), {buy} BUY and {sell} SELL (need 100 each)": enough,
        f"Net expectancy above $0: {a.net.mean():+.3f} per trade": n > 0 and a.net.mean() > 0,
        f"Profit factor at least 1.20: {profit_factor(a.net.to_numpy()):.2f}": n > 0 and profit_factor(a.net.to_numpy()) >= 1.20,
        f"Net positive in development ({dev.net.sum():+.2f}) and validation ({val.net.sum():+.2f})": dev.net.sum() > 0 and val.net.sum() > 0,
        f"No heavy dependence: without best month {c['without best month']:+.2f}, without 10 best trades {c['without 10 best trades']:+.2f}": n > 0 and c["without best month"] > 0 and c["without 10 best trades"] > 0,
        f"Real Bid/Ask check (data set B) average above $0: {b.net.mean():+.3f} on {len(b)} trades" if len(b) else "Real Bid/Ask check (data set B): no trades": len(b) > 0 and b.net.mean() > 0}
    result = "INCONCLUSIVE" if not enough else ("PASS" if all(checks.values()) else "FAIL")
    return result, checks


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    m1 = load_candles()
    a, fa = e.run(m1[["time", "open", "high", "low", "close"]], e.Candles(m1), first=DEV)
    dev, val = a[a.entry_time < VAL], a[a.entry_time >= VAL]
    ms, bid, ask = load_ticks()
    tm1 = tick_candles(ms, bid, ask)
    start = tm1.time.iloc[0] + pd.Timedelta(days=7)                                     # a week to warm up the averages
    b, fb = e.run(tm1[["time", "open", "high", "low", "close"]], e.Ticks(ms.astype("datetime64[ms]"), bid, ask), first=start)
    result, checks = verdict(a, dev, val, b)
    per_day = tm1.groupby(tm1.time.dt.date).size()
    spreads_a = {label: f"{100 * (x.spread <= 0.40 + 1e-9).mean():.1f}%" for label, x in (("development", m1[(m1.time >= DEV) & (m1.time < VAL)]), ("validation", m1[m1.time >= VAL]))}
    L = ["# M15 trend + M5 breakout-retest + M1 momentum: backtest", "", f"## VERDICT: {result}", ""] + [f"- {k}: **{'met' if ok else 'not met'}**" for k, ok in checks.items()] + [""]
    L += ["Rules, definitions and verdict rule (written before any result): `research/m15_m5_m1/PLAN.md`.", "",
          f"- **A (long run):** M1 candles of the Standard terminal, UTC. Development {DEV:%d %b %Y} to 31 Dec 2022; validation 1 Jan 2023 to {m1.time.iloc[-1]:%d %b %Y}. "
          f"Candles with a recorded spread of $0.40 or less: development {spreads_a['development']}, validation {spreads_a['validation']}.",
          f"- **B (real Bid/Ask):** {len(ms):,} GOLD.i# ticks, {tm1.time.iloc[0]:%d %b %Y} to {tm1.time.iloc[-1]:%d %b %Y} (server time), {len(per_day)} days, "
          f"{int((per_day < 600).sum())} of them with fewer than 600 one-minute candles. Trades from {start:%d %b %Y}.",
          "- **Forward period** from 28 Nov 2026: reserved, not run.",
          f"- Parameters: target +${e.TARGET:.2f} net, planned loss at most ${e.MAX_LOSS:.2f}, spread at most ${e.MAX_SPREAD:.2f}, slippage ${e.SLIP:.2f} (entry, stop, time exit), commission ${e.COMMISSION:.2f}, "
          f"stop buffer ${e.BUFFER:.2f}, hold {e.HOLD_SECONDS // 60} minutes, EMA 20/50 on M15, 2/2 M5 pivot.", ""]
    L += ["## Results (0.01 lot)", ""] + side_table({"A development": numbers(dev), "A validation": numbers(val), "A overall": numbers(a), "B real ticks": numbers(b)}) + [""]
    L += details(a, fa, "A") + details(b, fb, "B")
    L += ["## Limits of this test", "",
          "- Data A is candle data with one recorded spread per candle (usually the spread at its lowest or first quote, so a real fill can pay more). The order of prices inside a candle is unknown: stop first was used, and the 5-minute limit is counted in whole candles.",
          "- The recorded Standard-account spread decides which trades pass the $0.40 filter in A. In 2026 it was usually above $0.40, so A has few 2026 trades. The Ultra Low account is cheaper, which is why B was run.",
          "- B covers only the time the terminal keeps ticks, inside the validation dates. Ticks show quotes, not whether an order of ours would have been filled at them. The $0.10 slippage is an assumption.",
          "- The 95% ranges resample whole months. They assume future months behave like past ones and are not a guarantee.",
          "- No news filter, as the specification has none. No demo order has tested this strategy.", ""]
    files = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()[:16] for p in sorted(Path(__file__).parent.glob("*.py"))}
    L += ["## Code used (SHA-256, first 16)", ""] + [f"- {k}: {v}" for k, v in files.items()] + [""]
    (OUT / "REPORT.md").write_text("\n".join(L), encoding="utf-8")
    a.assign(data="A").to_csv(OUT / "trades_A.csv", index=False)
    b.assign(data="B").to_csv(OUT / "trades_B.csv", index=False)
    print("\n".join(L[:L.index("## A: by month")] if "## A: by month" in L else L))
    print("\n--- B sections ---")
    s = L.index("## B: setups and rejections")
    print("\n".join(L[s:L.index("## B: by month")] if "## B: by month" in L else L[s:]))


if __name__ == "__main__":
    main()
