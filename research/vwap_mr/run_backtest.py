"""VWAP-MR (PLAN.md). Step 1: `python run_backtest.py freeze` measures K, E, R and the ATR thirds on development candles only and writes frozen.json (refuses to overwrite).
Step 2: `python run_backtest.py` runs the frozen rules on data A (candles) and B (ticks) and writes reports/vwap_mr/."""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine as e  # noqa: E402

ROOT = HERE.parents[1]
M1_FILE = ROOT / "work" / "repro_s4" / "src" / "datastore" / "GOLD_M1.parquet"
TICKS = ROOT / "work" / "vwap_mr_ticks"
OUT = ROOT / "reports" / "vwap_mr"
FROZEN = HERE / "frozen.json"
DEV, VAL = pd.Timestamp("2015-01-01"), pd.Timestamp("2023-01-01")
SEED, DRAWS = 20261128, 20000


def load_candles():
    d = pd.read_parquet(M1_FILE, columns=["time", "time_server", "open", "high", "low", "close", "volume", "spread"])
    d = d[d.time_server >= DEV - pd.Timedelta(days=200)].sort_values("time_server").drop_duplicates("time_server").reset_index(drop=True)
    d["utc"] = d.time.dt.tz_localize(None)
    d["time"] = d.time_server.astype("datetime64[ns]")
    d["spread"] = d.spread.astype(float).where(d.spread > 0).ffill().fillna(35) * 0.01
    d["volume"] = d.volume.astype("int64")
    return d[["time", "utc", "open", "high", "low", "close", "volume", "spread"]]


def load_month(key):
    f = TICKS / f"{key}.npz"
    if not f.exists():
        return None
    p = np.load(f)
    return p["ms"].astype("datetime64[ms]"), p["bid"] / 100.0, p["ask"] / 100.0


def freeze(m1):
    if FROZEN.exists():
        raise SystemExit(f"{FROZEN} already exists: the definitions are frozen")
    dev_m1 = m1[m1.time < VAL].reset_index(drop=True)                                   # validation candles are not even loaded into the measurement
    m5 = e.five(dev_m1)
    p = e.calibrate(m5[m5.time >= DEV])
    p.update(measured_on=f"{DEV:%Y-%m-%d} to {dev_m1.time.iloc[-1]:%Y-%m-%d} (development only)", quantiles="K = 95th pct |z|, E = 80th pct efficiency ratio, R = 95th pct range/ATR; ATR thirds",
             engine_sha256=hashlib.sha256((HERE / "engine.py").read_bytes()).hexdigest(), plan_sha256=hashlib.sha256((HERE / "PLAN.md").read_bytes()).hexdigest())
    FROZEN.write_text(json.dumps(p, indent=1), encoding="utf-8")
    print(FROZEN.read_text(encoding="utf-8"))


# ------------------------------------------------------------------------------------------------ numbers
def profit_factor(u):
    lost = -u[u < 0].sum()
    return float(u[u > 0].sum() / lost) if lost > 0 else float("inf")


def max_fall(u):
    eq = np.r_[0.0, np.cumsum(u)]
    return float((np.maximum.accumulate(eq) - eq).max())


def streak(u):
    run = best = 0
    for v in u:
        run = run + 1 if v < 0 else 0
        best = max(best, run)
    return best


def month_range(frame, col, when):
    g = frame.groupby(pd.DatetimeIndex(frame[when]).to_period("M"))[col].agg(["sum", "size"]).to_numpy()
    pick = np.random.default_rng(SEED).integers(0, len(g), (DRAWS, len(g)))
    means = g[:, 0][pick].sum(1) / g[:, 1][pick].sum(1)
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def daily(trades, days):
    x = trades.groupby("day").agg(net=("net", "sum"), trades=("net", "size"))
    all_days = sorted(set(days) | set(x.index))
    d = x.reindex(all_days).fillna(0.0)
    d.index = pd.to_datetime(d.index)
    return d


def numbers(t, d):
    u = t.net.to_numpy()
    out = {"Trading days": len(d), "Days with at least one trade": int((d.trades > 0).sum()), "Total trades": len(t), "Average trades per day": f"{len(t) / max(len(d), 1):.2f}",
           "Days with 2 to 5 trades": f"{100 * d.trades.between(2, 5).mean():.1f}%"}
    if not len(t):
        return out
    wins = int((u > 0).sum())
    lo, hi = month_range(t, "net", "entry_time")
    dlo, dhi = month_range(d.reset_index(names="date"), "net", "date")
    losses, gains = u[u <= 0], u[u > 0]
    need = 100 * -losses.mean() / (gains.mean() - losses.mean()) if len(gains) and len(losses) else float("nan")
    dn = d.net.to_numpy()
    share = lambda r: f"{int((t.rule == r).sum())} ({100 * (t.rule == r).mean():.1f}%)"
    out.update({"BUY / SELL": f"{int((t.side == 'BUY').sum())} / {int((t.side == 'SELL').sum())}", "Winning / losing trades": f"{wins} / {len(t) - wins}", "Win rate": f"{100 * wins / len(t):.1f}%",
                "Win rate needed to break even": f"{need:.1f}%", "Average winner / loser $": f"{gains.mean() if len(gains) else 0:+.2f} / {losses.mean() if len(losses) else 0:+.2f}",
                "Gross P/L before costs $": f"{t.gross.sum():+.2f}", "Spread cost $": f"{-t.spread_cost.sum():.2f}", "Commission $": f"{-t.commission.sum():.2f}", "Slippage $": f"{-t.slippage.sum():.2f}",
                "Net P/L $": f"{u.sum():+.2f}", "Net expectancy per trade $": f"{u.mean():+.3f}", "95% range per trade (months resampled) $": f"{lo:+.3f} to {hi:+.3f}",
                "Profit factor": f"{profit_factor(u):.2f}", "Largest fall, closed trades $": f"{max_fall(u):.2f}", "Longest losing streak": streak(u),
                "AVERAGE daily net $": f"{dn.mean():+.3f}", "95% range of the daily average $": f"{dlo:+.3f} to {dhi:+.3f}", "MEDIAN daily net $": f"{np.median(dn):+.2f}",
                "Profitable days (of all days)": f"{100 * (dn > 0).mean():.1f}%", "Losing / flat days": f"{100 * (dn < 0).mean():.1f}% / {100 * (dn == 0).mean():.1f}%",
                "Profitable days (of days with trades)": f"{100 * (dn[d.trades > 0] > 0).mean():.1f}%", "Days at +$10 or more": f"{int((dn >= 10).sum())} ({100 * (dn >= 10).mean():.1f}%)",
                "Best / worst day $": f"{dn.max():+.2f} / {dn.min():+.2f}", "Days below -$10.00 (limit breaches)": int((dn < -10.005).sum()),
                "Days stopped by the risk budget (day at -$8 or worse)": int((dn <= -8).sum()), "Largest fall of daily equity $": f"{max_fall(dn):.2f}",
                "Target / stop / time exits": f"{share('target')} / {share('stop')} / {share('time')}", "Average holding time": f"{t.hold_seconds.mean() / 60:.1f} minutes",
                "Planned loss / planned reward, average $": f"{t.planned_loss.mean():.2f} / {t.reward_planned.mean():.2f}"})
    return out


def side_table(columns):
    keys = list(dict.fromkeys(k for c in columns.values() for k in c))
    return ["| | " + " | ".join(columns) + " |", "|---" * (len(columns) + 1) + "|"] + [f"| {k} | " + " | ".join(str(c.get(k, "-")) for c in columns.values()) + " |" for k in keys]


def group_table(t, key, label, order=None):
    L = [f"| {label} | trades | win % | net $ | average $ | profit factor |", "|---" * 6 + "|"]
    groups = {k: x for k, x in t.groupby(key, observed=True)}
    for k in (order if order is not None else sorted(groups)):
        if k not in groups:
            L.append(f"| {k} | 0 | - | - | - | - |")
            continue
        u = groups[k].net.to_numpy()
        L.append(f"| {k} | {len(u)} | {100 * (u > 0).mean():.1f} | {u.sum():+.2f} | {u.mean():+.3f} | {profit_factor(u):.2f} |")
    return L


def period_table(d, freq, label):
    g = d.groupby(d.index.to_period(freq))
    L = [f"| {label} | days | trades | net $ | average per day $ | profitable days % | worst day $ |", "|---" * 7 + "|"]
    for k, x in g:
        L.append(f"| {k} | {len(x)} | {int(x.trades.sum())} | {x.net.sum():+.2f} | {x.net.mean():+.3f} | {100 * (x.net > 0).mean():.1f} | {x.net.min():+.2f} |")
    return L


def distribution(d):
    edges = [-1e9, -10.005, -8, -5, -2, -0.005, 0.005, 2, 5, 10, 20, 1e9]
    labels = ["below -$10 (breach)", "-$10 to -$8", "-$8 to -$5", "-$5 to -$2", "-$2 to just below $0", "exactly $0", "above $0 to $2", "$2 to $5", "$5 to $10", "$10 to $20", "over $20"]
    counts = pd.cut(d.net, edges, labels=labels).value_counts().reindex(labels)
    q = d.net.quantile([0.05, 0.25, 0.5, 0.75, 0.95])
    return ["| daily net | days | share |", "|---|---|---|"] + [f"| {k} | {int(v)} | {100 * v / len(d):.1f}% |" for k, v in counts.items()] + [
        "", "Percentiles: " + ", ".join(f"{int(100 * k)}th {v:+.2f}" for k, v in q.items())]


def dependence(d):
    m = d.net.groupby(d.index.to_period("M")).sum()
    top = d.net.sort_values(ascending=False)
    return {"net": float(d.net.sum()), "without 5 best days": float(top.iloc[5:].sum()), "without 20 best days": float(top.iloc[20:].sum()), "without best month": float(d.net.sum() - m.max()),
            "best month": f"{m.idxmax()} ({m.max():+.2f})", "worst month": f"{m.idxmin()} ({m.min():+.2f})", "profitable months": f"{int((m > 0).sum())} of {len(m)}"}


def tag(t, utc_of, p):
    x = t.copy()
    when = pd.DataFrame(dict(time=x.entry_time.astype("datetime64[ns]")))
    utc = pd.merge_asof(when.reset_index().sort_values("time"), utc_of, on="time", direction="backward").sort_values("index")
    hour = (utc.time + (utc.utc - utc.time)).dt.hour.to_numpy()
    x["session"] = np.select([hour < 7, hour < 13, hour < 17], ["Asia 00-07 UTC", "London 07-13 UTC", "London + New York 13-17 UTC"], "New York 17-24 UTC")
    x["volatility"] = np.select([x.atr < p["atr_low"], x.atr < p["atr_high"]], [f"low (M5 ATR under ${p['atr_low']:.2f})", f"middle (${p['atr_low']:.2f} to ${p['atr_high']:.2f})"], f"high (over ${p['atr_high']:.2f})")
    return x


def main():
    m1 = load_candles()
    if sys.argv[1:] == ["freeze"]:
        return freeze(m1)
    p = json.loads(FROZEN.read_text(encoding="utf-8"))
    assert p["engine_sha256"] == hashlib.sha256((HERE / "engine.py").read_bytes()).hexdigest(), "engine changed after the freeze"
    assert p["plan_sha256"] == hashlib.sha256((HERE / "PLAN.md").read_bytes()).hexdigest(), "plan changed after the freeze"
    OUT.mkdir(parents=True, exist_ok=True)
    m5 = e.five(m1)
    found, funnel = e.triggers(m1, m5, p)
    inside = lambda a, b: [x for x in found if np.datetime64(a) <= x["time"] < np.datetime64(b)]
    end = m1.time.iloc[-1] + pd.Timedelta(minutes=1)
    fa = dict(funnel)
    used = inside(DEV, end)
    fa["triggers inside the test dates"] = len(used)
    a = e.simulate(used, e.Candles(m1), fa)
    first_tick_day = pd.Timestamp(load_month(sorted(TICKS.glob("*.npz"))[0].stem)[0][0]).normalize() + pd.Timedelta(days=1)
    used_b = inside(first_tick_day, m1.time.iloc[-1].normalize())                       # whole sessions only: the candle data stop during 24 Nov
    fb = {"triggers inside the tick dates": len(used_b)}
    b = e.simulate(used_b, e.Ticks(load_month), fb)
    per_day = m1.groupby(m1.time.dt.strftime("%Y-%m-%d")).size()
    full = per_day[per_day >= 600].index
    in_range = lambda lo, hi: [d for d in full if lo <= pd.Timestamp(d) < hi]
    days_a = in_range(DEV, end)
    days_b = in_range(first_tick_day, m1.time.iloc[-1].normalize())
    da = daily(a, days_a)
    db = daily(b, days_b)
    dev_t, val_t = a[a.entry_time < VAL], a[a.entry_time >= VAL]
    dev_d, val_d = da[da.index < VAL], da[da.index >= VAL]
    yearly_val = val_d.net.groupby(val_d.index.year).sum()
    dep = dependence(val_d)
    enough = len(val_t) >= 300
    breaches = int((da.net < -10.005).sum()), int((db.net < -10.005).sum())
    checks = {
        f"Sample: {len(val_t)} validation trades (need 300)": enough,
        f"Net per trade above $0: development {dev_t.net.mean():+.3f}, validation {val_t.net.mean():+.3f}, real ticks {b.net.mean():+.3f}": bool(len(a) and len(b) and dev_t.net.mean() > 0 and val_t.net.mean() > 0 and b.net.mean() > 0),
        f"Profit factor at least 1.20: validation {profit_factor(val_t.net.to_numpy()):.2f}, long history {profit_factor(a.net.to_numpy()):.2f}": profit_factor(val_t.net.to_numpy()) >= 1.2 and profit_factor(a.net.to_numpy()) >= 1.2,
        f"Average daily net on validation at least $10: {val_d.net.mean():+.3f}": val_d.net.mean() >= 10,
        f"No day below -$10.00: {breaches[0]} in long history, {breaches[1]} on real ticks": sum(breaches) == 0,
        "Every validation year positive: " + ", ".join(f"{y} {v:+.2f}" for y, v in yearly_val.items()): bool((yearly_val > 0).all()),
        f"No dependence on a few days: validation without 5 best days {dep['without 5 best days']:+.2f}, without best month {dep['without best month']:+.2f}": dep["without 5 best days"] > 0 and dep["without best month"] > 0}
    verdict = "INCONCLUSIVE" if not enough else ("PASS" if all(checks.values()) else "FAIL")
    utc_of = m1[["time", "utc"]]
    L = ["# VWAP mean reversion with M1 reversal: backtest (XM Standard GOLD, 0.01 lot)", "", f"## VERDICT: {verdict}", ""] + [f"- {k}: **{'met' if ok else 'not met'}**" for k, ok in checks.items()] + [""]
    n_ticks = sum(len(np.load(f)["ms"]) for f in sorted(TICKS.glob("*.npz")))
    L += ["Rules and verdict rule (written before any measurement): `research/vwap_mr/PLAN.md`.", "",
          "## Frozen definitions (measured on development only, `research/vwap_mr/frozen.json`)", "",
          f"- **K** = {p['K']:.3f} ATR from the session VWAP. **E** = efficiency ratio {p['E']:.3f}. **R** = {p['R']:.3f} x ATR. Re-arm below K/2 = {p['K'] / 2:.3f}. Eligible development candles: {p['candles']:,}.", "",
          "## Data", "",
          f"- A: M1 candles, server time. Development 1 Jan 2015 to 31 Dec 2022 ({len(dev_d):,} trading days); validation 1 Jan 2023 to {m1.time.iloc[-1]:%d %b %Y %H:%M} ({len(val_d):,} days).",
          f"- B: XM Standard Bid/Ask ticks ({n_ticks:,} downloaded, Nov 2023 to 27 Nov 2026); tested {days_b[0]} to {days_b[-1]} ({len(db):,} trading days). It overlaps validation.",
          "- Forward from 28 Nov 2026: reserved, not run.", "",
          "## Daily and trade results", ""] + side_table({"A development": numbers(dev_t, dev_d), "A validation": numbers(val_t, val_d), "A overall": numbers(a, da), "B real ticks": numbers(b, db)}) + [""]
    for name, t, d, f in (("A (long history)", a, da, fa), ("B (real ticks)", b, db, fb)):
        L += [f"## {name}: setups and rejections", "", "| step | count |", "|---|---|"] + [f"| {k} | {v:,} |" for k, v in f.items()] + [""]
        L += [f"## {name}: daily net distribution", ""] + distribution(d) + [""]
        if not len(t):
            continue
        x = tag(t, utc_of, p)
        sides = {}
        for s in ("BUY", "SELL"):
            sides[s] = numbers(x[x.side == s], daily(x[x.side == s], d.index.strftime("%Y-%m-%d")))
        L += [f"## {name}: BUY and SELL (daily figures count only that side's trades)", ""] + side_table(sides) + [""]
        L += [f"## {name}: by volatility at entry (thirds measured on development)", ""] + group_table(x, "volatility", "M5 ATR",
              [f"low (M5 ATR under ${p['atr_low']:.2f})", f"middle (${p['atr_low']:.2f} to ${p['atr_high']:.2f})", f"high (over ${p['atr_high']:.2f})"]) + [""]
        L += [f"## {name}: by session at entry", ""] + group_table(x, "session", "session", ["Asia 00-07 UTC", "London 07-13 UTC", "London + New York 13-17 UTC", "New York 17-24 UTC"]) + [""]
        x["spread band"] = pd.cut(x.entry_spread.round(2), [-1, 0.30, 0.40, 0.50, 99], labels=["$0.30 or less", "$0.31-0.40", "$0.41-0.50", "over $0.50"])
        L += [f"## {name}: by spread at entry", ""] + group_table(x, "spread band", "spread", ["$0.30 or less", "$0.31-0.40", "$0.41-0.50", "over $0.50"]) + [""]
        L += [f"## {name}: dependence", "", "| | value |", "|---|---|"] + [f"| {k} | {f'{v:+.2f}' if isinstance(v, float) else v} |" for k, v in dependence(d).items()] + [""]
        L += [f"## {name}: by year", ""] + period_table(d, "Y", "year") + [""]
        L += [f"## {name}: by month", ""] + period_table(d, "M", "month") + [""]
    L += ["## Limits", "",
          "- A is candle data with one recorded spread per candle; the order of prices inside a candle is unknown (stop first). B uses real quotes but cannot show whether an order would have filled; the $0.10 slippage is an assumption.",
          "- VWAP uses the broker's tick volume (number of price changes at this broker), not traded volume.",
          "- The development percentiles are measured on candles; related VWAP ideas were looked at before on this history (see PLAN.md). The 95% ranges resample months and are not a forecast.",
          "- No news filter and no spread filter (the specification has none). No demo or live order has tested this.", ""]
    files = {f.name: hashlib.sha256(f.read_bytes()).hexdigest()[:16] for f in sorted(HERE.glob("*")) if f.suffix in (".py", ".json", ".md")}
    L += ["## Files used (SHA-256, first 16)", ""] + [f"- {k}: {v}" for k, v in files.items()] + [""]
    (OUT / "REPORT.md").write_text("\n".join(L), encoding="utf-8")
    a.to_csv(OUT / "trades_A.csv", index=False)
    b.to_csv(OUT / "trades_B.csv", index=False)
    da.to_csv(OUT / "daily_A.csv", index_label="day")
    db.to_csv(OUT / "daily_B.csv", index_label="day")
    skip = False
    for line in L:
        if line.startswith("## "):
            skip = line.endswith("by month")
        if not skip:
            print(line)


if __name__ == "__main__":
    main()
