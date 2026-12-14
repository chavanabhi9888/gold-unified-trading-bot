"""Portfolio audit of the six registry strategies from EXISTING records only. No backtest, replay or simulation: every trade, price and result below is read from a saved file; this script only adds them up.
Reads sources read-only (SQLite in mode=ro) and writes only inside reports/portfolio_audit/."""
import hashlib
import itertools
import json
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(r"C:\GOLD_UNIFIED")
OUT = ROOT / "reports" / "portfolio_audit"
OLD = Path.home() / "OneDrive" / "Desktop"
START, END = pd.Timestamp("2018-06-18"), pd.Timestamp("2026-11-19")        # common window: every trade file covers these whole days
TODAY = pd.Timestamp("2026-11-28")

FILES = {
    "P6": ROOT / "work/repro_p6/offline_out2/trades_P6.csv",
    "P9b": ROOT / "work/repro_p6/offline_out2/trades_P9b.csv",
    "P6 untouched 2014-18": ROOT / "work/repro_p6/p6_2014_2018/trades_P6.csv",
    "P9b untouched 2014-18": ROOT / "work/repro_p6/p9b_2014_2018_once/trades_P9b.csv",
    "P6 per-bar spread 2018-26": ROOT / "work/repro_p6_perbar/p6_tuned_perbar/trades_P6.csv",
    "P6 per-bar spread 2014-18": ROOT / "work/repro_p6_perbar/p6_pre2018_perbar/trades_P6.csv",
    "S4": ROOT / "work/repro_s4/S4_regen_trades.csv",
    "S4 original stored": OLD / "fresh development/reports/strategy_reports/S4_all_trades.csv",
    "S4N summaries": OLD / "fresh development/reports/experiments/runs/RUN-S4N-20261123-1948/results.json",
    "H4B": ROOT / "tests/data/h4b_frozen_trades.csv",
    "H4PB": ROOT / "reports/h4pb_concurrency/trades.csv",
}
DOCS = [ROOT / "registry/STRATEGY_REGISTRY.md", ROOT / "gold_unified/registry.py", ROOT / "config/demo_execution.toml", ROOT / "docs/PROJECT_REVIEW.md", ROOT / "docs/REPRODUCTION_REPORT.md",
        ROOT / "reports/h4pb_concurrency/REPORT.md", ROOT / "reports/h4pb_concurrency/PLAN.md", ROOT / "reports/demo/DEMO_DAILY_latest.md", ROOT / "work/repro_p6/backtest.py", ROOT / "data/gold/D1.parquet",
        OLD / "scalping project/scalp_system/PHASE2_RESULTS.md", OLD / "scalping project/scalp_system/PHASE2_PLAN.md", OLD / "scalping project/research_v2/REPORT.md",
        OLD / "scalping project/research_v2/forward/FROZEN_SPEC.md", OLD / "scalping project/research_v2/forward/AMENDMENT_1.md", OLD / "scalping project/research_v2/results/forward/state.json",
        OLD / "scalping project/scalp_system/reports/forward_h4b/state.json", OLD / "fresh development/STRATEGY_S4N.md", OLD / "fresh development/RESEARCH_REPORT.md"]
DBS = [ROOT / "data/ledger.db", ROOT / "data/demo_ledger.db"]               # live ledgers the bots may write to; opened read-only, not hashed
SIX = ["P6", "P9b", "S4", "S4N", "H4B", "H4PB"]
DOLLAR = ["P6", "P9b", "S4", "H4PB"]                                        # records with enough to give exact dollars at 0.01 lot
RSET = ["P6", "P9b", "S4", "H4B", "H4PB"]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def sources():
    return {str(p): sha(p) for p in list(FILES.values()) + [d for d in DOCS if d.exists()]}


# ------------------------------------------------------------------------------------------------ records -> one shape
def key_cols(d):
    return d.time.astype(str) + "|" + d.side.astype(str) + "|" + d.entry.round(2).astype(str) + "|" + d.sl.round(2).astype(str) + "|" + d.tp.round(2).astype(str)


def p6_frame(path, name):
    d = pd.read_csv(path, parse_dates=["time", "exit_time"])
    return pd.DataFrame(dict(strategy=name, signal=d.time, entry_time=d.time + pd.Timedelta(minutes=15), exit_time=d.exit_time + pd.Timedelta(minutes=15), side=d.side.map({"BUY": 1, "SELL": -1}),
                             r=d.R, usd=d.R * d.risk, stop_usd=d.risk, key=key_cols(d)))


def load():
    t = {"P6": p6_frame(FILES["P6"], "P6"), "P9b": p6_frame(FILES["P9b"], "P9b")}
    d = pd.read_csv(FILES["S4"])
    server = lambda s: pd.to_datetime(s, utc=True).dt.tz_convert("Europe/Athens").dt.tz_localize(None)       # the S4 file is in UTC, the others in server time
    t["S4"] = pd.DataFrame(dict(strategy="S4", signal=server(d.signal_time), entry_time=server(d.entry_time), exit_time=server(d.exit_time), side=d.direction, r=d.r, usd=d.r * d.risk, stop_usd=d.risk,
                                key=d.signal_time))
    d = pd.read_csv(FILES["H4PB"], parse_dates=["signal_time", "entry_time", "exit_time"])
    t["H4PB"] = pd.DataFrame(dict(strategy="H4PB", signal=d.signal_time, entry_time=d.entry_time, exit_time=d.exit_time, side=d.side, r=d.r, usd=d.r * d.d0, stop_usd=d.d0, key=d.signal_time.astype(str)))
    d = pd.read_csv(FILES["H4B"], parse_dates=["signal_time"])
    t["H4B"] = pd.DataFrame(dict(strategy="H4B", signal=d.signal_time, entry_time=d.signal_time + pd.Timedelta(minutes=5),
                                 exit_time=d.signal_time + pd.to_timedelta(5 * (d.bars_held + 1), unit="min"),     # derived from bars_held; the frozen rule closes before the day ends
                                 side=d.side, r=d.R, usd=np.nan, stop_usd=np.nan, key=d.signal_time.astype(str)))
    return t


# ------------------------------------------------------------------------------------------------ arithmetic
def pf(u):
    lost = -u[u < 0].sum()
    return float(u[u > 0].sum() / lost) if lost > 0 else np.nan


def fall(u):
    eq = np.r_[0.0, np.cumsum(u)]
    dd = np.maximum.accumulate(eq) - eq
    return float(dd.max())


def run_length(flags):
    best = cur = 0
    for f in flags:
        cur = cur + 1 if f else 0
        best = max(best, cur)
    return best


def calendar(a=START, b=END):
    d = pd.read_parquet(ROOT / "data/gold/D1.parquet", columns=["time"])
    days = pd.DatetimeIndex(d.time).normalize().unique()
    return days[(days >= a) & (days <= b) & (days.dayofweek < 5)]


def window(f, a=START, b=END):
    return f[(f.entry_time >= a) & (f.exit_time < b + pd.Timedelta(days=1))]


def daily(f, col, days):
    pnl = f.groupby(f.exit_time.dt.normalize())[col].sum()
    n = f.groupby(f.entry_time.dt.normalize()).size()
    idx = days.union(pnl.index).union(n.index)
    return pd.DataFrame(dict(pnl=pnl.reindex(idx).fillna(0.0), trades=n.reindex(idx).fillna(0).astype(int)), index=idx)


def trade_stats(f, col):
    f = f.sort_values(["exit_time", "entry_time"])
    u = f[col].to_numpy(float)
    if not len(u):
        return dict(trades=0)
    return dict(trades=len(u), buy=int((f.side > 0).sum()), sell=int((f.side < 0).sum()), win_pct=100 * (u > 0).mean(), net=u.sum(), gross_wins=u[u > 0].sum(), gross_losses=u[u < 0].sum(),
                average=u.mean(), profit_factor=pf(u), max_fall_closed=fall(u), max_losses_in_a_row=run_length(u < 0), worst_trade=u.min(), best_trade=u.max())


def day_stats(d):
    x = d.pnl.to_numpy()
    traded = d.trades > 0
    return dict(trading_days=len(d), average_daily=x.mean(), median_daily=float(np.median(x)), profitable_days_pct=100 * (x > 0).mean(), losing_days_pct=100 * (x < 0).mean(), flat_days_pct=100 * (x == 0).mean(),
                days_ge_10_pct=100 * (x >= 10).mean(), days_lt_minus10=int((x < -10).sum()), days_lt_minus10_pct=100 * (x < -10).mean(), worst_day=x.min(), best_day=x.max(),
                avg_trades_per_day=d.trades.mean(), days_0=int((d.trades == 0).sum()), days_1=int((d.trades == 1).sum()), days_2_5=int(d.trades.between(2, 5).sum()), days_over_5=int((d.trades > 5).sum()),
                days_with_trade_pct=100 * traded.mean(), max_losing_days_in_a_row=run_length(x < 0), max_losing_result_days_ignoring_flat=run_length(x[x != 0] < 0), daily_curve_fall=fall(x))


BINS = [-1e12, -100, -50, -20, -10, -1e-9, 1e-9, 10, 20, 50, 100, 1e12]
LABELS = ["below -100", "-100 to -50", "-50 to -20", "-20 to -10", "-10 to 0", "exactly 0", "0 to +10", "+10 to +20", "+20 to +50", "+50 to +100", "over +100"]


def distribution(d):
    return pd.cut(d.pnl, BINS, labels=LABELS).value_counts().reindex(LABELS)


def combine(t, names, dedupe=True):
    f = pd.concat([t[n] for n in names], ignore_index=True)
    if dedupe and "P6" in names and "P9b" in names:
        same = (f.strategy == "P9b") & f.key.isin(set(t["P6"].key))
        f = f[~same]
    return f


def exposure(f):
    ev = sorted([(r.entry_time, 1, r.side, r.stop_usd) for r in f.itertuples()] + [(r.exit_time, 0, r.side, r.stop_usd) for r in f.itertuples()], key=lambda x: (x[0], x[1]))
    n = net = 0
    risk = 0.0
    best = dict(max_open_positions=0, max_gross_lots=0.0, max_net_lots=0.0, max_open_planned_stop_usd=0.0)
    both = 0
    longs = shorts = 0
    for when, is_entry, side, stop in ev:
        k = 1 if is_entry else -1
        n += k
        net += k * side
        risk += k * (0 if np.isnan(stop) else stop)
        longs += k * (side > 0)
        shorts += k * (side < 0)
        best = dict(max_open_positions=max(best["max_open_positions"], n), max_gross_lots=max(best["max_gross_lots"], round(0.01 * n, 2)), max_net_lots=max(best["max_net_lots"], round(0.01 * abs(net), 2)),
                    max_open_planned_stop_usd=max(best["max_open_planned_stop_usd"], round(risk, 2)))
        both += int(bool(is_entry and longs and shorts))
    best["entries_made_while_BUY_and_SELL_were_both_open"] = both
    return best


def overlap(a, b):
    """Shares of A's trades that meet a trade of B."""
    days_b = {(x.entry_time.normalize(), x.side) for x in b.itertuples()}
    same_day = np.mean([(x.entry_time.normalize(), x.side) in days_b for x in a.itertuples()])
    opp_day = np.mean([(x.entry_time.normalize(), -x.side) in days_b for x in a.itertuples()])
    bs, be, bd = b.entry_time.to_numpy(), b.exit_time.to_numpy(), b.side.to_numpy()
    same_pos = opp_pos = 0
    for x in a.itertuples():
        m = (bs < x.exit_time.to_datetime64()) & (be > x.entry_time.to_datetime64())
        same_pos += bool((bd[m] == x.side).any())
        opp_pos += bool((bd[m] == -x.side).any())
    identical_signal_time = len(set(zip(a.signal, a.side)) & set(zip(b.signal, b.side)))
    return dict(same_day_same_side_pct=100 * same_day, same_day_opposite_pct=100 * opp_day, open_together_same_side_pct=100 * same_pos / len(a), open_together_opposite_pct=100 * opp_pos / len(a),
                same_signal_candle_and_side=identical_signal_time)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    before = sources()
    t = load()
    days = calendar()
    checks = []

    def check(name, got, want, tol=0.01):
        ok = abs(got - want) <= tol
        checks.append(dict(check=name, recorded_official=want, recalculated=round(float(got), 4), match=bool(ok)))

    for n, count, total in (("P6", 718, 81.93), ("P9b", 361, 91.09), ("S4", 291, 38.21), ("H4PB", 978, 201.6)):
        check(f"{n} trades", len(t[n]), count, 0)
        check(f"{n} total R", t[n].r.sum(), total, 0.05)
    for label, count, total in (("P6 untouched 2014-18", 285, -44.39), ("P9b untouched 2014-18", 166, 0.53), ("P6 per-bar spread 2018-26", 716, 107.76), ("P6 per-bar spread 2014-18", 288, -30.95)):
        x = pd.read_csv(FILES[label])
        check(f"{label} trades", len(x), count, 0)
        check(f"{label} total R", x.R.sum(), total, 0.05)
    h = t["H4B"]
    for label, x, count, avg in (("H4B development 2014-24", h[h.signal < "2025-01-01"], 76, 0.045), ("H4B lockbox 2025-26", h[h.signal >= "2025-01-01"], 182, 0.058)):
        check(f"{label} trades", len(x), count, 0)
        check(f"{label} average R", x.r.mean(), avg, 0.0006)
    orig = pd.read_csv(FILES["S4 original stored"])
    check("S4 original stored file total R equals regenerated", orig.r.sum(), t["S4"].r.sum(), 0.001)

    # ---------------- periods as the records define them
    periods = []
    s4n = json.loads(FILES["S4N summaries"].read_text(encoding="utf-8"))["results"]

    def period(strategy, label, kind, f, source):
        a, b = trade_stats(f, "r"), (trade_stats(f, "usd") if f.usd.notna().all() and len(f) else {})
        periods.append(dict(strategy=strategy, period=label, kind=kind, trades=a.get("trades", 0), buy=a.get("buy"), sell=a.get("sell"), win_pct=a.get("win_pct"), net_R=a.get("net"), average_R=a.get("average"),
                            profit_factor_R=a.get("profit_factor"), max_fall_R=a.get("max_fall_closed"), max_losses_in_a_row=a.get("max_losses_in_a_row"), net_usd_001=b.get("net"), average_usd=b.get("average"),
                            profit_factor_usd=b.get("profit_factor"), max_fall_usd=b.get("max_fall_closed"), source=source))

    for n in ("P6", "P9b"):
        u = p6_frame(FILES[f"{n} untouched 2014-18"], n)
        period(n, "2014-05 to 2018-05", "untouched earlier sample (same code, run after the rules were chosen)", u, FILES[f"{n} untouched 2014-18"].name)
        period(n, "2018-06 to 2026-11", "IN-SAMPLE (rules tuned here); no separate validation", t[n], "offline_out2/" + FILES[n].name)
    y = t["S4"].signal.dt.year
    for label, a, b, kind in (("2014-2019", 2014, 2019, "development"), ("2020-2022", 2020, 2022, "validation (informational, after amendment A1)"), ("2023-2026", 2023, 2026, "out of sample, single look")):
        period("S4", label, kind, t["S4"][y.between(a, b)], "S4_regen_trades.csv")
    period("H4B", "2014-2024", "development", h[h.signal < "2025-01-01"], "h4b_frozen_trades.csv")
    period("H4B", "2025-01 to 2026-11", "lockbox, run once ('semi-clean')", h[h.signal >= "2025-01-01"], "h4b_frozen_trades.csv")
    period("H4PB", "2014-04 to 2026-11", "IN-SAMPLE pipeline-test hypothesis; no development/validation split exists", t["H4PB"], "h4pb_concurrency/trades.csv")
    for label, k, kind in (("2014-2019", "dev", "development"), ("2020-2022", "val", "validation"), ("2023-2026", "oos", "out of sample"), ("full", "full", "full")):
        s = s4n[k]["news"]
        periods.append(dict(strategy="S4N", period=label, kind=kind + " (SUMMARY ONLY, proxy news calendar)", trades=s["n"], win_pct=100 * s["win_rate"], net_R=s["total_r"], average_R=s["expectancy_r"],
                            profit_factor_R=s["profit_factor"], max_losses_in_a_row=s["max_consec_losses"], source="RUN-S4N results.json"))
    periods = pd.DataFrame(periods)
    periods.to_csv(OUT / "strategy_periods.csv", index=False)

    # ---------------- individual, full record and common window, with daily figures
    comp, monthly, yearly, dist = [], [], [], {}
    for n in RSET:
        for scope, f, cal in (("full record", t[n], calendar(t[n].entry_time.min().normalize(), min(t[n].exit_time.max().normalize(), pd.Timestamp("2026-11-23")))), ("common window", window(t[n]), days)):
            for unit, col in (("R", "r"), ("USD at 0.01 lot", "usd")):
                if col == "usd" and n not in DOLLAR:
                    continue
                dd = daily(f, col, cal)
                row = dict(strategy=n, scope=scope, unit=unit, first=f.entry_time.min().date(), last=f.exit_time.max().date())
                row.update(trade_stats(f, col))
                row.update(day_stats(dd))
                if unit == "R":
                    for k in ("days_ge_10_pct", "days_lt_minus10", "days_lt_minus10_pct"):
                        row[k] = np.nan
                comp.append(row)
                if scope == "full record":
                    for freq, store in (("M", monthly), ("Y", yearly)):
                        g = dd.groupby(dd.index.to_period(freq))
                        for k, x in g:
                            store.append(dict(portfolio=n, unit=unit, period=str(k), pnl=x.pnl.sum(), trades=int(x.trades.sum()), profitable_days_pct=100 * (x.pnl > 0).mean()))
                    if unit != "R":
                        dist[n] = distribution(dd)
    comp.append(dict(strategy="S4N", scope="summary only", unit="R", trades=s4n["full"]["news"]["n"], win_pct=100 * s4n["full"]["news"]["win_rate"], net=s4n["full"]["news"]["total_r"],
                     average=s4n["full"]["news"]["expectancy_r"], profit_factor=s4n["full"]["news"]["profit_factor"], max_losses_in_a_row=s4n["full"]["news"]["max_consec_losses"]))
    pd.DataFrame(comp).to_csv(OUT / "strategy_comparison.csv", index=False)

    # ---------------- portfolios
    ports = {"USD de-duplicated (P6, P9b, S4, H4PB)": (combine(t, DOLLAR), "usd"), "USD every order (P9b copies kept)": (combine(t, DOLLAR, dedupe=False), "usd"),
             "R de-duplicated (P6, P9b, S4, H4B, H4PB)": (combine(t, RSET), "r")}
    port_rows, combined_daily, port_dist, expo = [], pd.DataFrame(index=days), {}, {}
    for name, (f, col) in ports.items():
        f = window(f)
        dd = daily(f, col, days)
        check(f"{name}: daily total equals trade total", dd.pnl.sum(), f[col].sum(), 1e-6)
        row = dict(portfolio=name)
        row.update(trade_stats(f, col))
        row.update(day_stats(dd))
        if col == "r":
            for k in ("days_ge_10_pct", "days_lt_minus10", "days_lt_minus10_pct"):
                row[k] = np.nan
        port_rows.append(row)
        combined_daily = combined_daily.join(dd.rename(columns={"pnl": f"{name} | pnl", "trades": f"{name} | trades"}), how="outer")
        port_dist[name] = distribution(dd) if col == "usd" else None
        if col == "usd":
            expo[name] = exposure(f)
        for freq, store in (("M", monthly), ("Y", yearly)):
            for k, x in dd.groupby(dd.index.to_period(freq)):
                store.append(dict(portfolio=name, unit=col, period=str(k), pnl=x.pnl.sum(), trades=int(x.trades.sum()), profitable_days_pct=100 * (x.pnl > 0).mean(), average_daily=x.pnl.mean(),
                                  worst_day=x.pnl.min(), trading_days=len(x)))
    for n in DOLLAR:
        combined_daily[f"{n} | pnl usd"] = daily(window(t[n]), "usd", days).pnl.reindex(combined_daily.index).fillna(0)
    combined_daily["H4B | pnl R"] = daily(window(t["H4B"]), "r", days).pnl.reindex(combined_daily.index).fillna(0)
    combined_daily.index.name = "server_date"
    combined_daily.to_csv(OUT / "combined_daily.csv")
    pd.DataFrame(port_rows).to_csv(OUT / "portfolio_summary.csv", index=False)
    pd.DataFrame(monthly).to_csv(OUT / "monthly.csv", index=False)
    pd.DataFrame(yearly).to_csv(OUT / "yearly.csv", index=False)
    out_dist = pd.DataFrame(dist)
    for k, v in port_dist.items():
        if v is not None:
            out_dist[k] = v
    out_dist.to_csv(OUT / "daily_distribution_usd.csv", index_label="daily net USD")

    # ---------------- contribution and the portfolio's worst fall
    main_f = window(ports["USD de-duplicated (P6, P9b, S4, H4PB)"][0]).sort_values(["exit_time", "entry_time"]).reset_index(drop=True)
    eq = main_f.usd.cumsum()
    dd_series = np.maximum.accumulate(np.maximum(eq, 0)) - eq
    trough = int(dd_series.idxmax())
    peak = int(eq[:trough + 1].idxmax())
    inside = main_f.iloc[peak + 1:trough + 1]
    day_pnl = daily(main_f, "usd", days).pnl
    worst_days, best_days = day_pnl.nsmallest(20).index, day_pnl.nlargest(20).index
    contrib = []
    for n in DOLLAR:
        x = main_f[main_f.strategy == n]
        contrib.append(dict(strategy=n, trades_counted=len(x), net_usd=x.usd.sum(), share_of_net_pct=100 * x.usd.sum() / main_f.usd.sum(), winners_usd=x.usd[x.usd > 0].sum(), losers_usd=x.usd[x.usd < 0].sum(),
                            share_of_all_losses_pct=100 * x.usd[x.usd < 0].sum() / main_f.usd[main_f.usd < 0].sum(), in_worst_fall_usd=inside[inside.strategy == n].usd.sum(),
                            on_20_worst_days_usd=x[x.exit_time.dt.normalize().isin(worst_days)].usd.sum(), on_20_best_days_usd=x[x.exit_time.dt.normalize().isin(best_days)].usd.sum()))
    contrib = pd.DataFrame(contrib)
    contrib.to_csv(OUT / "contribution.csv", index=False)
    worst_fall = dict(usd=float(dd_series.max()), from_date=str(main_f.exit_time.iloc[peak].date()), to_date=str(main_f.exit_time.iloc[trough].date()))

    # ---------------- correlation, overlap, shared losses
    rows = []
    for a, b in itertools.permutations(RSET, 2):
        fa, fb = window(t[a]), window(t[b])
        da, db = daily(fa, "r", days).pnl.reindex(days).fillna(0), daily(fb, "r", days).pnl.reindex(days).fillna(0)
        ma, mb = da.groupby(da.index.to_period("M")).sum(), db.groupby(db.index.to_period("M")).sum()
        row = dict(a=a, b=b, daily_correlation_R=da.corr(db), monthly_correlation_R=ma.corr(mb), months_both_lost_pct=100 * ((ma < 0) & (mb < 0)).mean(),
                   expected_if_unrelated_pct=100 * (ma < 0).mean() * (mb < 0).mean())
        if a in DOLLAR and b in DOLLAR:
            ua, ub = daily(fa, "usd", days).pnl.reindex(days).fillna(0), daily(fb, "usd", days).pnl.reindex(days).fillna(0)
            row.update(daily_correlation_usd=ua.corr(ub), monthly_correlation_usd=ua.groupby(ua.index.to_period("M")).sum().corr(ub.groupby(ub.index.to_period("M")).sum()))
        row.update(overlap(fa, fb))
        rows.append(row)
    pairs = pd.DataFrame(rows)
    pairs.to_csv(OUT / "overlap_correlation.csv", index=False)

    # ---------------- market conditions available from the records themselves: year and direction
    cond = []
    for n in RSET:
        f = window(t[n])
        for (year, side), x in f.groupby([f.entry_time.dt.year, f.side]):
            cond.append(dict(strategy=n, year=int(year), side="BUY" if side > 0 else "SELL", trades=len(x), net_R=x.r.sum()))
    pd.DataFrame(cond).to_csv(OUT / "by_year_and_side.csv", index=False)

    # ---------------- every subset (selection-biased by construction)
    combos = []
    for unit, names, col in (("USD", DOLLAR, "usd"), ("R", RSET, "r")):
        for k in range(1, len(names) + 1):
            for sub in itertools.combinations(names, k):
                f = window(combine(t, list(sub)))
                dd = daily(f, col, days)
                a, b = trade_stats(f, col), day_stats(dd)
                combos.append(dict(unit=unit, strategies="+".join(sub), count=k, trades=a["trades"], net=a["net"], profit_factor=a["profit_factor"], max_fall=a["max_fall_closed"],
                                   net_per_fall=a["net"] / a["max_fall_closed"], average_daily=b["average_daily"], worst_day=b["worst_day"], trades_per_day=b["avg_trades_per_day"]))
    combos = pd.DataFrame(combos)
    combos.to_csv(OUT / "combinations.csv", index=False)

    # ---------------- recent windows: history, shadow, demo are never mixed
    recent = []
    for days_back in (30, 60, 90):
        since = TODAY - pd.Timedelta(days=days_back)
        for n in RSET:
            f = t[n][(t[n].exit_time >= since)]
            recent.append(dict(window_days=days_back, since=str(since.date()), kind="historical backtest records", strategy=n, trades=len(f), wins=int((f.r > 0).sum()), net_R=f.r.sum(),
                               net_usd=f.usd.sum() if n in DOLLAR else np.nan, last_record_exit=str(t[n].exit_time.max().date())))
    lc = sqlite3.connect(f"file:{ROOT / 'data/ledger.db'}?mode=ro", uri=True)
    shadow = pd.read_sql_query("select s.strategy,s.bar_time,s.direction,s.status,s.signal_class,r.entry_time,r.exit_time,r.r_net from signals s left join shadow_results r on r.signal_id=s.signal_id "
                               "where s.strategy in ('P6','P9b','S4','S4N','forward_h4b','forward_h4b_native','forward_h4pb','forward_h4pb_native') order by s.bar_time", lc)
    lc.close()
    shadow.to_csv(OUT / "shadow_records.csv", index=False)
    dc = sqlite3.connect(f"file:{ROOT / 'data/demo_ledger.db'}?mode=ro", uri=True)
    demo = pd.read_sql_query("select strategy,direction,lots,open_time,open_price,close_time,close_price,exit_type,spread_open,slippage_open,commission,swap,profit,fee,net_pnl,net_r,risk_price_usd from trades", dc)
    decisions = pd.read_sql_query("select strategy,decision,count(*) n from decisions group by 1,2", dc)
    snaps = pd.read_sql_query("select ts_utc,balance,equity from equity_snapshots order by ts_utc", dc)
    dc.close()
    demo.to_csv(OUT / "demo_trades.csv", index=False)
    check("Demo closed trades net USD", demo.net_pnl.sum(), -118.19, 0.005)
    for days_back in (30, 60, 90):
        for kind, f, rc in (("shadow (forward, no orders)", shadow[shadow.r_net.notna()], "r_net"), ("actual demo orders", demo, "net_r")):
            for n, x in f.groupby("strategy"):
                recent.append(dict(window_days=days_back, since=str((TODAY - pd.Timedelta(days=days_back)).date()), kind=kind, strategy=n, trades=len(x), wins=int((x[rc] > 0).sum()), net_R=x[rc].sum(),
                                   net_usd=x.net_pnl.sum() if "net_pnl" in x else np.nan, last_record_exit=str(pd.to_datetime(x.exit_time if "exit_time" in x else x.close_time, format="mixed", utc=True).max().date())))
    recent = pd.DataFrame(recent)
    recent.to_csv(OUT / "recent_30_60_90.csv", index=False)

    # ---------------- the $10 target and the -$10 limit
    target = []
    for name in ("USD de-duplicated (P6, P9b, S4, H4PB)", "USD every order (P9b copies kept)"):
        f = window(ports[name][0])
        dd = daily(f, "usd", days)
        roll = dd.pnl.rolling(60).mean().dropna()
        yr = dd.pnl.groupby(dd.index.year).mean()
        mo = dd.pnl.groupby(dd.index.to_period("M")).mean()
        met = (dd.pnl >= 10) & dd.trades.between(2, 5)
        target.append(dict(portfolio=name, average_daily=dd.pnl.mean(), years_averaging_10=f"{int((yr >= 10).sum())} of {len(yr)}", months_averaging_10=f"{int((mo >= 10).sum())} of {len(mo)}",
                           rolling_60_day_windows_averaging_10_pct=100 * (roll >= 10).mean(), days_ge_10_pct=100 * (dd.pnl >= 10).mean(), days_2_to_5_trades_pct=100 * dd.trades.between(2, 5).mean(),
                           days_ge_10_with_2_to_5_trades_pct=100 * met.mean(), days_below_minus10=int((dd.pnl < -10).sum()), days_below_minus10_pct=100 * (dd.pnl < -10).mean(), worst_day=dd.pnl.min(),
                           days_where_stops_of_new_trades_exceeded_10_pct=100 * (f.groupby(f.entry_time.dt.normalize()).stop_usd.sum().reindex(days).fillna(0) > 10).mean(),
                           trades_with_planned_stop_over_10_pct=100 * (f.stop_usd > 10).mean(), average_daily_by_year={int(k): round(v, 2) for k, v in yr.items()}))
    pd.DataFrame(target).to_csv(OUT / "target_feasibility.csv", index=False)
    stops = []
    for n in RSET:
        f = window(t[n])
        stops.append(dict(strategy=n, trades=len(f), median_stop_usd=f.stop_usd.median(), max_stop_usd=f.stop_usd.max(), stop_over_10_pct=100 * (f.stop_usd > 10).mean() if n in DOLLAR else np.nan,
                          losses_beyond_minus_1R=int((f.r < -1.0005).sum()), worst_R=f.r.min()))
    stops = pd.DataFrame(stops)
    stops.to_csv(OUT / "stop_and_loss_limit.csv", index=False)

    p6w = window(t["P6"])
    extra = dict(common_window=[str(START.date()), str(END.date()), len(days)], excluded_by_window={n: int(len(t[n]) - len(window(t[n]))) for n in RSET},
                 p9b_identical_to_p6=int(t["P9b"].key.isin(set(t["P6"].key)).sum()), p9b_identical_in_window=int(window(t["P9b"]).key.isin(set(t["P6"].key)).sum()),
                 p6_buys_in_window=int((p6w.side > 0).sum()), p9b_buys_in_window=int((window(t["P9b"]).side > 0).sum()), exposure=expo, worst_fall=worst_fall,
                 demo_equity=[snaps.ts_utc.iloc[0], snaps.ts_utc.iloc[-1], float(snaps.balance.iloc[0]), float(snaps.balance.iloc[-1])], demo_decisions=decisions.to_dict("records"))
    (OUT / "extra.json").write_text(json.dumps(extra, indent=1, default=str), encoding="utf-8")
    pd.DataFrame(checks).to_csv(OUT / "calculation_checks.csv", index=False)
    after = sources()
    assert before == after, "a source file changed while the audit ran"
    pd.DataFrame([dict(file=k, sha256=v) for k, v in before.items()] + [dict(file=str(p), sha256="live ledger, opened read-only") for p in DBS]).to_csv(OUT / "sources.csv", index=False)

    pd.set_option("display.width", 250)
    show = lambda title, d: print(f"\n=== {title}\n{d.round(3).to_string(index=False)}")
    show("checks", pd.DataFrame(checks))
    show("periods", periods.drop(columns="source"))
    c = pd.DataFrame(comp)
    show("individual (full record)", c[c.scope == "full record"][["strategy", "unit", "first", "last", "trades", "buy", "sell", "win_pct", "net", "average", "profit_factor", "max_fall_closed", "max_losses_in_a_row", "avg_trades_per_day", "profitable_days_pct", "average_daily", "median_daily", "worst_day", "days_lt_minus10"]])
    show("individual (common window)", c[c.scope == "common window"][["strategy", "unit", "trades", "net", "profit_factor", "max_fall_closed", "average_daily", "avg_trades_per_day"]])
    print("\n=== portfolios")
    for r in port_rows:
        print(json.dumps({k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items()}, default=str))
    print(out_dist.to_string())
    yy = pd.DataFrame(yearly)
    print("\n=== yearly");  print(yy.pivot_table(index="period", columns=["portfolio", "unit"], values="pnl", aggfunc="sum").round(1).to_string())
    show("contribution", contrib)
    print("worst fall", worst_fall)
    show("pairs", pairs[[x for x in ["a", "b", "daily_correlation_R", "monthly_correlation_R", "daily_correlation_usd", "monthly_correlation_usd", "months_both_lost_pct", "expected_if_unrelated_pct", "same_day_same_side_pct", "same_day_opposite_pct", "open_together_same_side_pct", "open_together_opposite_pct", "same_signal_candle_and_side"] if x in pairs]])
    cd = pd.DataFrame(cond)
    print("\n=== net R by year and side"); print(cd.pivot_table(index="year", columns=["strategy", "side"], values="net_R").round(1).to_string())
    show("combinations USD", combos[combos.unit == "USD"].sort_values("net_per_fall", ascending=False))
    show("combinations R (top 8, bottom 4)", pd.concat([combos[combos.unit == "R"].sort_values("net_per_fall", ascending=False).head(8), combos[combos.unit == "R"].sort_values("net_per_fall").head(4)]))
    show("leave one out", combos[(combos["count"] == combos.groupby("unit")["count"].transform("max") - 1) | (combos["count"] == combos.groupby("unit")["count"].transform("max"))])
    show("recent", recent)
    show("shadow", shadow)
    for r in target:
        print(r)
    show("stops", stops)
    print(json.dumps(extra, indent=1, default=str))


if __name__ == "__main__":
    main()
