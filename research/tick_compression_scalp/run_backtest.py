"""Runs the frozen TCS rules (PLAN.md) and the baseline on all four data runs and writes reports/tick_compression_scalp/REPORT.md. Research only."""
import hashlib
import importlib.util
import json
from datetime import date, datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, HERE / file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


e = _load("tcs_engine", "engine.py")
dm = _load("tcs_dev_measure", "dev_measure.py")
STD, ULTRA = ROOT / "work" / "vwap_mr_ticks", ROOT / "work" / "m15m5m1_ticks"
OUT = ROOT / "reports" / "tick_compression_scalp"
FREEZE = HERE / "freeze.json"
FROZEN_FILES = ("PLAN.md", "engine.py", "dev_thresholds.json")
SLIPS, SEED, DRAWS = (0.0, 0.10, 0.15), 20261128, 20000
ms_of = lambda s: int(datetime.fromisoformat(s).replace(tzinfo=timezone.utc).timestamp() * 1000)
VAL_FIRST, VAL_END, DEV_END = ms_of("2025-08-18"), ms_of("2026-11-28"), ms_of("2025-08-01")
RUNS = {  # name: (folder, months test, first trade ms, end ms, modelled spread, spread cap)
    "dev main": (STD, lambda m: m < "2025-08", 0, DEV_END, 0.26, True),
    "dev raw Standard": (STD, lambda m: m < "2025-08", 0, DEV_END, None, False),
    "validation main (Ultra Low)": (ULTRA, lambda m: m >= "2025-08", VAL_FIRST, VAL_END, None, True),
    "validation Standard": (STD, lambda m: m >= "2025-08", VAL_FIRST, VAL_END, None, False),
}


def sha(name):
    return hashlib.sha256((HERE / name).read_bytes()).hexdigest()


def freeze():
    now = {f: sha(f) for f in FROZEN_FILES}
    if FREEZE.exists():
        old = json.loads(FREEZE.read_text(encoding="utf-8"))["files"]
        assert old == now, "a frozen rule file changed after the first run"
        return
    FREEZE.write_text(json.dumps(dict(frozen_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"), note="written before the first run on real data", files=now), indent=1), encoding="utf-8")


def ticks(folder, wanted):
    files = [f for f in sorted(folder.glob("*.npz")) if wanted(f.stem)]
    parts = [np.load(f) for f in files]
    ms = np.concatenate([p["ms"] for p in parts])
    bid = np.concatenate([p["bid"] for p in parts])
    ask = np.concatenate([p["ask"] for p in parts])
    assert (np.diff(ms) >= 0).all()
    return ms, bid, ask


def session_days(mk, first, end, sessions):
    """Server dates with at least 60 one-minute candles inside the sessions."""
    t = mk.m_id * 60000
    k = (t >= first) & (t < end) & e.inside(sessions, t)
    days, n = np.unique(t[k] // 86400000, return_counts=True)
    return days[n >= 60]


# ------------------------------------------------------------------------------------------------ numbers
def pf(u):
    lost = -u[u < 0].sum()
    return float(u[u > 0].sum() / lost) if lost > 0 else float("inf")


def fall(u):
    eq = np.r_[0.0, np.cumsum(u)]
    return float((np.maximum.accumulate(eq) - eq).max())


def streak(u):
    best = cur = 0
    for v in u:
        cur = cur + 1 if v < 0 else 0
        best = max(best, cur)
    return best


def months_of(d):
    return pd.to_datetime(d.entry_ms, unit="ms").dt.to_period("M")


def month_range(d, col):
    if not len(d):
        return float("nan"), float("nan")
    g = d.groupby(months_of(d))[col].agg(["sum", "size"]).to_numpy()
    pick = np.random.default_rng(SEED).integers(0, len(g), (DRAWS, len(g)))
    v = g[:, 0][pick].sum(1) / g[:, 1][pick].sum(1)
    return float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))


def difference_range(a, b, col="net"):
    """95% range of mean(a) - mean(b), resampling whole months jointly."""
    ga, gb = a.groupby(months_of(a))[col].agg(["sum", "size"]), b.groupby(months_of(b))[col].agg(["sum", "size"])
    idx = ga.index.union(gb.index)
    x, y = ga.reindex(idx).fillna(0).to_numpy(), gb.reindex(idx).fillna(0).to_numpy()
    pick = np.random.default_rng(SEED).integers(0, len(idx), (DRAWS, len(idx)))
    v = x[:, 0][pick].sum(1) / np.maximum(x[:, 1][pick].sum(1), 1) - y[:, 0][pick].sum(1) / np.maximum(y[:, 1][pick].sum(1), 1)
    return float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))


def daily(d, days):
    g = d.groupby(d.entry_ms // 86400000).net.agg(["sum", "size"])
    idx = pd.Index(days).union(g.index)
    out = g.reindex(idx).fillna(0)
    out.columns = ["net", "trades"]
    out.index = pd.to_datetime(out.index * 86400000, unit="ms")
    return out


def numbers(d, days):
    dd = daily(d, days)
    x = dd.net.to_numpy()
    out = {"Session days": len(dd), "Trades": len(d)}
    if not len(d):
        return out
    u, g = d.net.to_numpy(), d.gross.to_numpy()
    lo, hi = month_range(d, "net")
    glo, ghi = month_range(d, "gross")
    wins = u > 0.005
    reason = d.reason.value_counts()
    out.update({"BUY / SELL": f"{int((d.side > 0).sum())} / {int((d.side < 0).sum())}", "Winning / losing / zero trades": f"{int(wins.sum())} / {int((u < -0.005).sum())} / {int((np.abs(u) <= 0.005).sum())}",
                "Win rate": f"{100 * wins.mean():.1f}%", "GROSS average, mid to mid $": f"{g.mean():+.3f}", "Gross 95% range $": f"{glo:+.3f} to {ghi:+.3f}", "Gross total $": f"{g.sum():+.2f}",
                "Spread cost $": f"{-d.spread_cost.sum():.2f}", "Slippage $": f"{-d.slippage.sum():.2f}", "Commission $": "0.00", "NET total $": f"{u.sum():+.2f}", "NET average per trade $": f"{u.mean():+.3f}",
                "Net 95% range $": f"{lo:+.3f} to {hi:+.3f}", "Profit factor": f"{pf(u):.2f}", "Average winner / loser $": f"{u[wins].mean() if wins.any() else 0:+.2f} / {u[u < -0.005].mean() if (u < -0.005).any() else 0:+.2f}",
                "Median planned risk R $": f"{d.r.median():.2f}", "Average result in R": f"{(d.net / d.r).mean():+.3f}", "Largest fall, closed trades $": f"{fall(u):.2f}", "Longest losing streak": streak(u),
                "Average holding time": f"{(d.exit_ms - d.entry_ms).mean() / 60000:.1f} min", "Trades per session day": f"{len(d) / len(dd):.2f}",
                "AVERAGE net per session day $": f"{x.mean():+.3f}", "Median day $": f"{np.median(x):+.2f}", "Profitable / losing / zero days": f"{100 * (x > 0.005).mean():.1f}% / {100 * (x < -0.005).mean():.1f}% / {100 * (np.abs(x) <= 0.005).mean():.1f}%",
                "Days at +$10 or more": f"{int((x >= 10).sum())} ({100 * (x >= 10).mean():.1f}%)", "Best / worst day $": f"{x.max():+.2f} / {x.min():+.2f}", "Days below -$10.00": int((x < -10.005).sum()),
                "Days with 0 / 1 / 2-5 / over 5 trades": f"{int((dd.trades == 0).sum())} / {int((dd.trades == 1).sum())} / {int(dd.trades.between(2, 5).sum())} / {int((dd.trades > 5).sum())}",
                "Exits": ", ".join(f"{k} {v}" for k, v in reason.items()), "Worst trade $": f"{u.min():+.2f}"})
    return out


def robustness(d, days):
    dd = daily(d, days)
    m = d.groupby(months_of(d)).net.sum()
    q = d.groupby(pd.to_datetime(d.entry_ms, unit="ms").dt.to_period("Q")).net.sum()
    return dict(net=float(d.net.sum()), without_best_5_days=float(d.net.sum() - dd.net.nlargest(5).sum()), without_best_10_trades=float(d.net.sum() - d.net.nlargest(10).sum()),
                positive_months=int((m > 0).sum()), months=len(m), positive_quarters=int((q > 0).sum()), quarters=len(q), best_month=float(m.max()), worst_month=float(m.min()))


def table(cols):
    keys = list(dict.fromkeys(k for c in cols.values() for k in c))
    return ["| | " + " | ".join(cols) + " |", "|---" * (len(cols) + 1) + "|"] + [f"| {k} | " + " | ".join(str(c.get(k, "-")) for c in cols.values()) + " |" for k in keys] + [""]


def grouped(d, key, label):
    L = [f"| {label} | trades | win % | gross $ | net $ | net average $ | PF |", "|---" * 7 + "|"]
    for k, x in d.groupby(key):
        L.append(f"| {k} | {len(x)} | {100 * (x.net > 0.005).mean():.1f} | {x.gross.sum():+.2f} | {x.net.sum():+.2f} | {x.net.mean():+.3f} | {pf(x.net.to_numpy()):.2f} |")
    return L + [""]


def main():
    freeze()
    OUT.mkdir(parents=True, exist_ok=True)
    th = json.loads((HERE / "dev_thresholds.json").read_text(encoding="utf-8"))
    sessions = e.session_intervals(date(2023, 11, 1), date(2026, 11, 30))
    news = e.news_intervals(dm.news_events(), th["news_buffers"])
    results, funnels, days, info = {}, {}, {}, {}
    cache = (None, None)
    for run_name, (folder, wanted, first, end, model, cap) in RUNS.items():
        key = (folder, wanted(("2024-01")))
        if cache[0] != key:
            cache = (None, None)
            cache = (key, ticks(folder, wanted))
        ms, bid, ask = cache[1]
        mk = e.Market(ms, bid, ask, th, sessions, news, model_spread=model)
        start = first or int(ms[0])
        days[run_name] = session_days(mk, start, end, sessions)
        k = (ms >= start) & (ms < end)
        info[run_name] = f"{int(k.sum()):,} quotes, {datetime.fromtimestamp(ms[k][0] / 1000, timezone.utc):%d %b %Y} to {datetime.fromtimestamp(ms[k][-1] / 1000, timezone.utc):%d %b %Y} (server dates), {len(days[run_name])} session days"
        for variant, flt in (("filtered", True), ("baseline", False)):
            for slip in SLIPS:
                d, f = e.run(mk, flt, slip, cap, start, end)
                results[(run_name, variant, slip)], funnels[(run_name, variant, slip)] = d, f
                if slip == 0.10:
                    d.assign(entry_time=pd.to_datetime(d.entry_ms, unit="ms"), exit_time=pd.to_datetime(d.exit_ms, unit="ms")).to_csv(OUT / f"trades_{run_name.split()[0]}_{'ultra' if 'Ultra' in run_name else ('raw' if 'raw' in run_name else ('standard' if 'Standard' in run_name else 'main'))}_{variant}.csv", index=False)
                print(f"done {run_name} | {variant} | slip {slip:.2f}: {len(d)} trades", flush=True)
        del mk
    R = lambda run_name, variant="filtered", slip=0.10: results[(run_name, variant, slip)]
    dev, val = R("dev main"), R("validation main (Ultra Low)")
    vd = days["validation main (Ultra Low)"]
    nbuy, nsell = int((val.side > 0).sum()), int((val.side < 0).sum())
    enough = len(val) >= 300 and nbuy >= 100 and nsell >= 100
    rob = robustness(val, vd) if len(val) else None
    glo = month_range(val, "gross")[0]
    breaches = {n: int((daily(R(n), days[n]).net < -10.005).sum()) for n in ("dev main", "validation main (Ultra Low)")}
    gates = {
        f"Sample: {len(val)} validation trades, {nbuy} BUY, {nsell} SELL (need 300 / 100 / 100)": enough,
        f"1. Gross average in validation {val.gross.mean():+.3f}, lower 95% bound {glo:+.3f} (both must be above 0)": bool(val.gross.mean() > 0 and glo > 0),
        f"2. Net average above 0: development {dev.net.mean():+.3f}, validation {val.net.mean():+.3f}": bool(dev.net.mean() > 0 and val.net.mean() > 0),
        f"3. Validation profit factor {pf(val.net.to_numpy()):.2f} (need 1.25)": pf(val.net.to_numpy()) >= 1.25,
        f"4. Without best 5 days {rob['without_best_5_days']:+.2f}; without best 10 trades {rob['without_best_10_trades']:+.2f} (both above 0)": rob["without_best_5_days"] > 0 and rob["without_best_10_trades"] > 0,
        f"5. Positive months {rob['positive_months']} of {rob['months']}, quarters {rob['positive_quarters']} of {rob['quarters']} (more than half of each)": rob["positive_months"] * 2 > rob["months"] and rob["positive_quarters"] * 2 > rob["quarters"],
        f"6. Days below -$10.00: development {breaches['dev main']}, validation {breaches['validation main (Ultra Low)']}": sum(breaches.values()) == 0}
    verdict = "INCONCLUSIVE" if not enough else ("PASS" if all(gates.values()) else "FAIL")
    edge = {}
    for n in ("dev main", "validation main (Ultra Low)"):
        a, b = R(n), R(n, "baseline")
        edge[n] = dict(diff=float(a.net.mean() - b.net.mean()), range=difference_range(a, b), gross_diff=float(a.gross.mean() - b.gross.mean()), gross_range=difference_range(a, b, "gross"))
    added = edge["dev main"]["diff"] > 0 and edge["validation main (Ultra Low)"]["diff"] > 0 and edge["validation main (Ultra Low)"]["range"][0] > 0
    L = ["# TCS: micro-compression + tick-speed breakout, XAUUSD 0.01 lot", "", f"## VERDICT: {verdict}", ""] + [f"- {k}: **{'met' if ok else 'not met'}**" for k, ok in gates.items()] + [""]
    L += [f"## Does the tick filter add edge over the same tight range without it? **{'YES' if added else 'NOT SHOWN'}** (rule in PLAN.md 6b)", "",
          "| Data | filtered net average | baseline net average | difference | 95% range of difference | gross difference | 95% range |", "|---" * 7 + "|"]
    for n, x in edge.items():
        L.append(f"| {n} | {R(n).net.mean():+.3f} | {R(n, 'baseline').net.mean():+.3f} | {x['diff']:+.3f} | {x['range'][0]:+.3f} to {x['range'][1]:+.3f} | {x['gross_diff']:+.3f} | {x['gross_range'][0]:+.3f} to {x['gross_range'][1]:+.3f} |")
    L += ["", "Rules frozen before the first run: `research/tick_compression_scalp/PLAN.md`, `freeze.json`. Development measurements: `DEV_MEASURE.md`. Feed check: `FEED_CHECK.md`.", "",
          "## Data runs", ""] + [f"- **{n}:** {v}" for n, v in info.items()] + ["- Forward period from 28 Nov 2026: not opened.", ""]
    L += ["## Filtered strategy (slippage $0.10)", ""] + table({n: numbers(R(n), days[n]) for n in RUNS})
    L += ["## Baseline without the tick filters (slippage $0.10)", ""] + table({n: numbers(R(n, 'baseline'), days[n]) for n in RUNS})
    L += ["## Slippage sensitivity", "", "| Data | variant | slippage | trades | net total $ | net average $ | PF | gross average $ | average per day $ |", "|---" * 9 + "|"]
    for n in RUNS:
        for v in ("filtered", "baseline"):
            for s in SLIPS:
                d = R(n, v, s)
                L.append(f"| {n} | {v} | {s:.2f} | {len(d)} | {d.net.sum():+.2f} | {d.net.mean():+.3f} | {pf(d.net.to_numpy()):.2f} | {d.gross.mean():+.3f} | {daily(d, days[n]).net.mean():+.3f} |")
    L += ["", "## Outliers and consistency (filtered, slippage $0.10)", ""] + table({n: {k: (f"{v:+.2f}" if isinstance(v, float) else v) for k, v in robustness(R(n), days[n]).items()} for n in RUNS})
    for n in ("dev main", "validation main (Ultra Low)"):
        d = R(n)
        stamp = pd.to_datetime(d.entry_ms, unit="ms")
        zone = pd.DatetimeIndex(stamp).tz_localize("Europe/Athens").tz_convert("America/New_York")
        d = d.assign(month=months_of(d).astype(str), quarter=stamp.dt.to_period("Q").astype(str), direction=np.where(d.side > 0, "BUY", "SELL"),
                     session=np.where((zone.hour >= 8) & (zone.hour < 12), "New York window", "London window"), exit_kind=d.reason,
                     risk=pd.cut(d.r, [0, 1.5, 2.0, 3.0, 4.01], labels=["R up to $1.50", "$1.50-2.00", "$2.00-3.00", "$3.00-4.00"]).astype(str))
        for key, label in (("direction", "side"), ("session", "session"), ("exit_kind", "exit"), ("risk", "planned risk"), ("quarter", "quarter"), ("month", "month")):
            L += [f"## {n}: by {label}", ""] + grouped(d, key, label)
        dd = daily(R(n), days[n])
        bins = pd.cut(dd.net, [-1e9, -10.005, -7.5, -5, -2, -0.005, 0.005, 2, 5, 10, 1e9], labels=["below -10", "-10 to -7.5", "-7.5 to -5", "-5 to -2", "-2 to 0", "zero", "0 to 2", "2 to 5", "5 to 10", "over 10"]).value_counts(sort=False)
        L += [f"## {n}: daily net distribution", "", "| daily net $ | days |", "|---|---|"] + [f"| {k} | {v} |" for k, v in bins.items()] + [""]
        dd.to_csv(OUT / f"daily_{'dev' if n.startswith('dev') else 'validation'}.csv", index_label="server_date")
    L += ["## Funnel (slippage $0.10)", ""] + table({f"{n} {v}": funnels[(n, v, 0.10)] for n in RUNS for v in ("filtered", "baseline")})
    L += ["## Limits", "",
          "- Quotes are not trades: 'direction pressure' is mid-price upticks and downticks, not order flow. Real fills, queueing and rejections cannot be tested; slippage is an assumption.",
          "- Development 'main' uses a modelled $0.26 spread around the Standard mid. The two feeds share almost the same quote stream, so the Standard validation run is a cost comparison, not independent evidence.",
          "- The validation dates were used by earlier studies of other rules. No result of this rule set existed before this run.",
          "- The news calendar holds only NFP, CPI, FOMC and ISM. Swap is not included (trades last at most 15 minutes).", ""]
    (OUT / "REPORT.md").write_text("\n".join(L), encoding="utf-8")
    cut = L.index("## dev main: by quarter") if "## dev main: by quarter" in L else len(L)
    print("\n".join(L[:cut]))
    i, j = L.index("## validation main (Ultra Low): by quarter"), L.index("## validation main (Ultra Low): daily net distribution")
    print("\n".join(L[i:j + 14]))
    print("\n".join(L[L.index("## Funnel (slippage $0.10)"):]))


if __name__ == "__main__":
    main()
