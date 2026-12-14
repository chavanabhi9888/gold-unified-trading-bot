"""Reel strategy (PLAN.md): M5 EMA 22/55 cross inside 07:00-16:00 UTC, daily Traditional pivot targets. Research only."""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
M1_FILE = ROOT / "work" / "repro_s4" / "src" / "datastore" / "GOLD_M1.parquet"
OUT = ROOT / "reports" / "ema_pivot_reel"
START, SPLIT = pd.Timestamp("2015-01-01"), pd.Timestamp("2023-01-01")
FAST, SLOW, OPEN_MIN, CLOSE_MIN, SWING, PENCIL = 22, 55, 7 * 60, 16 * 60, 10, 0.50
COSTS = {"main": (None, 0.10), "cheaper": (0.26, 0.0), "no costs": (0.0, 0.0)}
VERSIONS = {"MAIN: stop at the crossover level, next pivot": ("cross", 1), "stop $0.50 (pencil gap), next pivot": ("pencil", 1),
            "stop at 10-candle high/low, next pivot": ("swing", 1), "stop at the crossover level, second pivot": ("cross", 2)}


def load():
    d = pd.read_parquet(M1_FILE, columns=["time", "time_server", "open", "high", "low", "close", "spread"])
    d["utc"] = d.time.dt.tz_localize(None)
    d = d[(d.utc >= "2014-06-01")].sort_values("utc").drop_duplicates("utc").reset_index(drop=True)
    d["spread"] = d.spread.astype(float).where(d.spread > 0).ffill().fillna(35) * 0.01
    return d[["utc", "time_server", "open", "high", "low", "close", "spread"]]


def pivots(m1):
    """{server date: sorted array of the seven Traditional levels from the previous full server day}."""
    g = m1.groupby(m1.time_server.dt.normalize()).agg(high=("high", "max"), low=("low", "min"), close=("close", "last"), n=("close", "size"))
    full = g[g.n >= 600]
    out = {}
    dates = full.index.to_numpy()
    for day in g.index:
        i = int(np.searchsorted(dates, day.to_datetime64())) - 1                          # strictly earlier
        if i < 0:
            continue
        H, L, C = full.high.iat[i], full.low.iat[i], full.close.iat[i]
        P = (H + L + C) / 3
        out[day] = np.sort([L - 2 * (H - P), P - (H - L), 2 * P - H, P, 2 * P - L, P + (H - L), H + 2 * (P - L)])
    return out


def five(m1):
    g = m1.set_index("utc").resample("5min", label="left", closed="left")
    d = g.agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    d["fast"], d["slow"] = d.close.ewm(span=FAST, adjust=False).mean(), d.close.ewm(span=SLOW, adjust=False).mean()
    diff = (d.fast - d.slow).to_numpy()
    prev = np.r_[np.nan, diff[:-1]]
    d["side"] = np.where((diff > 0) & (prev <= 0), 1, np.where((diff < 0) & (prev >= 0), -1, 0))
    d.iloc[:300, d.columns.get_loc("side")] = 0
    d["swing_high"], d["swing_low"] = d.high.rolling(SWING).max(), d.low.rolling(SWING).min()
    return d.reset_index()


def signals(m1, m5):
    """One dict per cross: entry M1 index, side, levels, the index of the next opposite cross entry and of the window end."""
    t = m1.utc.to_numpy()
    k = np.flatnonzero(m5.side.to_numpy())
    closes = (m5.utc.iloc[k] + pd.Timedelta(minutes=5)).to_numpy()
    entry = np.searchsorted(t, closes)
    out = []
    for n, (i, a, c) in enumerate(zip(k, entry, closes)):
        stamp = pd.Timestamp(c)
        minute = stamp.hour * 60 + stamp.minute
        if not (OPEN_MIN < minute <= CLOSE_MIN) or a >= len(t) or stamp < START or t[a] - c > np.timedelta64(5, "m") or t[a] >= (stamp.normalize() + pd.Timedelta(minutes=CLOSE_MIN)).to_datetime64():
            continue
        side = int(m5.side.iat[i])
        cross_level = max(m5.fast.iat[i], m5.slow.iat[i]) if side < 0 else min(m5.fast.iat[i], m5.slow.iat[i])
        end = int(np.searchsorted(t, (stamp.normalize() + pd.Timedelta(minutes=CLOSE_MIN)).to_datetime64()))
        opposite = int(entry[n + 1]) if n + 1 < len(entry) else len(t)
        out.append(dict(a=int(a), side=side, cross=float(cross_level), swing=float(m5.swing_high.iat[i] if side < 0 else m5.swing_low.iat[i]), end=end, opposite=opposite, close=float(m5.close.iat[i])))
    return out


class Prices:
    def __init__(self, m1, cost):
        fixed, self.slip = COSTS[cost]
        self.o, self.h, self.l, self.c = (m1[k].to_numpy(float) for k in ("open", "high", "low", "close"))
        self.sp = m1.spread.to_numpy(float) if fixed is None else np.full(len(m1), fixed)
        self.t = m1.utc.to_numpy()
        self.day = m1.time_server.dt.normalize().to_numpy()


def trade(P, x, levels, stop_kind, nth):
    """Returns a dict, or a string saying why the signal is not traded."""
    a, side = x["a"], x["side"]
    bid0, spread = P.o[a], P.sp[a]
    beyond = levels[levels > bid0] if side > 0 else levels[levels < bid0][::-1]
    if len(beyond) < nth:
        return "no pivot level beyond the price"
    target = float(beyond[nth - 1])
    chart_stop = {"cross": x["cross"], "swing": x["swing"], "pencil": bid0 - side * PENCIL}[stop_kind]
    stop = chart_stop if side > 0 else chart_stop + spread                              # a SELL is stopped on the Ask
    fill = bid0 + spread + P.slip if side > 0 else bid0 - P.slip
    now = bid0 if side > 0 else bid0 + spread                                           # the price a stop is tested against
    if side * (now - stop) <= 1e-9:
        return "stop already reached at entry"
    if side * (target - fill) <= 1e-9:
        return "target would not give a profit after costs"
    last = min(x["opposite"], x["end"], len(P.o))
    add = np.zeros(max(last - a, 0)) if side > 0 else P.sp[a:last]
    op, hi, lo = P.o[a:last] + add, P.h[a:last] + add, P.l[a:last] + add
    if not len(op):
        return "no candle to trade"
    stopped = (lo <= stop) if side > 0 else (hi >= stop)
    reached = (hi >= target) if side > 0 else (lo <= target)
    hit = stopped | reached
    if hit.any():
        k = int(hit.argmax())
        j = a + k
        if stopped[k]:
            raw = op[k] if k > 0 and side * (op[k] - stop) < 0 else stop
            slip_out, rule = P.slip, "stop"
        else:
            raw, slip_out, rule = target, 0.0, "target"
        exit_time = P.t[j]
    else:
        rule = "opposite cross" if x["opposite"] <= x["end"] else "London end"
        if last < len(P.o) and P.t[last] - P.t[last - 1] <= np.timedelta64(5, "m"):
            j, raw = last, P.o[last] + (0.0 if side > 0 else P.sp[last])
        else:
            j, raw = last - 1, P.c[last - 1] + (0.0 if side > 0 else P.sp[last - 1])
        slip_out, exit_time = P.slip, P.t[j]
    exit_fill = raw - side * slip_out
    net = side * (exit_fill - fill)
    spread_cost = spread if side > 0 else P.sp[j]
    slippage = P.slip + slip_out
    return dict(a=a, j=j, entry_time=P.t[a], exit_time=exit_time, side=side, entry=fill, stop=stop, target=target, exit=exit_fill, rule=rule, net=net, gross=net + spread_cost + slippage,
                spread_cost=spread_cost, slippage=slippage, risk=side * (fill - stop) + P.slip, reward=side * (target - fill))


def run(P, sigs, piv, stop_kind, nth):
    rows, funnel, free = [], {"crosses in the London window": len(sigs)}, -1
    for x in sigs:
        if x["a"] < free:
            funnel["a trade was already open"] = funnel.get("a trade was already open", 0) + 1
            continue
        levels = piv.get(pd.Timestamp(P.day[x["a"]]))
        got = "no pivots" if levels is None else trade(P, x, levels, stop_kind, nth)
        if isinstance(got, str):
            funnel[got] = funnel.get(got, 0) + 1
            continue
        free = got["j"]
        rows.append(got)
    funnel["trades"] = len(rows)
    return pd.DataFrame(rows), funnel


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


def month_range(d):
    g = d.groupby(d.entry_time.dt.to_period("M")).net.agg(["sum", "size"]).to_numpy()
    pick = np.random.default_rng(20261129).integers(0, len(g), (20000, len(g)))
    v = g[:, 0][pick].sum(1) / g[:, 1][pick].sum(1)
    return float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))


def numbers(d, days):
    if not len(d):
        return {"Trades": 0}
    u = d.net.to_numpy()
    w, l = u[u > 0], u[u <= 0]
    daily = d.groupby(d.exit_time.dt.normalize()).net.sum().reindex(days.union(pd.DatetimeIndex(d.exit_time.dt.normalize().unique())), fill_value=0.0)
    yearly = d.groupby(d.entry_time.dt.year).net.sum()
    monthly = d.groupby(d.entry_time.dt.to_period("M")).net.sum()
    lo, hi = month_range(d)
    hold = (d.exit_time - d.entry_time).dt.total_seconds() / 60
    rules = d.rule.value_counts()
    return {"Trades": len(d), "BUY / SELL": f"{int((d.side > 0).sum())} / {int((d.side < 0).sum())}", "Win rate %": f"{100 * len(w) / len(d):.1f}",
            "Win rate needed to break even %": f"{100 * -l.mean() / (w.mean() - l.mean()):.1f}" if len(w) and len(l) else "-", "Average win / loss $": f"{w.mean() if len(w) else 0:+.2f} / {l.mean() if len(l) else 0:+.2f}",
            "Gross before costs $": f"{d.gross.sum():+.0f}", "Spread $": f"{-d.spread_cost.sum():.0f}", "Slippage $": f"{-d.slippage.sum():.0f}", "NET $": f"{u.sum():+.0f}", "Average per trade $": f"{u.mean():+.3f}",
            "95% range of average $": f"{lo:+.3f} to {hi:+.3f}", "Profit factor": f"{pf(u):.2f}", "Largest fall, closed trades $": f"{fall(u):.0f}", "Losses in a row": streak(u),
            "Best / worst trade $": f"{u.max():+.2f} / {u.min():+.2f}", "Net without 10 best trades $": f"{u.sum() - np.sort(u)[-10:].sum():+.0f}", "Profitable years": f"{int((yearly > 0).sum())} of {len(yearly)}",
            "Profitable months": f"{int((monthly > 0).sum())} of {len(monthly)}", "Planned risk / reward, middle $": f"{d.risk.median():.2f} / {d.reward.median():.2f}", "Holding time, middle minutes": f"{hold.median():.0f}",
            "Exits: target / stop / opposite cross / London end": f"{rules.get('target', 0)} / {rules.get('stop', 0)} / {rules.get('opposite cross', 0)} / {rules.get('London end', 0)}",
            "Trades per trading day": f"{len(d) / len(days):.2f}", "Average / middle day $": f"{daily.mean():+.3f} / {daily.median():+.2f}", "Profitable days %": f"{100 * (daily > 0).mean():.1f}",
            "Best / worst day $": f"{daily.max():+.2f} / {daily.min():+.2f}", "BUY net / SELL net $": f"{d[d.side > 0].net.sum():+.0f} / {d[d.side < 0].net.sum():+.0f}"}


def table(cols):
    keys = list(dict.fromkeys(k for c in cols.values() for k in c))
    return ["| | " + " | ".join(cols) + " |", "|---" * (len(cols) + 1) + "|"] + [f"| {k} | " + " | ".join(str(c.get(k, "-")) for c in cols.values()) + " |" for k in keys] + [""]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    m1 = load()
    m5, piv = five(m1), pivots(m1)
    sigs = signals(m1, m5)
    cut = len(m1) // 2                                                                  # no look-ahead
    part = m1.iloc[:cut].reset_index(drop=True)
    early = signals(part, five(part))[:-2]
    assert all(a == b or {k: v for k, v in a.items() if k != "opposite"} == {k: v for k, v in b.items() if k != "opposite"} for a, b in zip(early, sigs))
    pp = pivots(part)
    assert all(np.allclose(pp[k], piv[k]) for k in list(pp)[:-2])
    per_day = m1[m1.utc >= START].groupby(m1.utc.dt.normalize()).size()
    days = pd.DatetimeIndex(per_day[per_day >= 600].index)
    periods = {"2015-2022": (START, SPLIT), "2023-2026": (SPLIT, pd.Timestamp("2027-01-01")), "All 2015-2026": (START, pd.Timestamp("2027-01-01"))}
    res, funnels = {}, {}
    for cost in COSTS:
        P = Prices(m1, cost)
        for name, (stop_kind, nth) in VERSIONS.items():
            res[(cost, name)], funnels[(cost, name)] = run(P, sigs, piv, stop_kind, nth)
    part_of = lambda d, p: d[(d.entry_time >= periods[p][0]) & (d.entry_time < periods[p][1])]
    days_of = lambda p: days[(days >= periods[p][0]) & (days < periods[p][1])]
    main_name = next(iter(VERSIONS))
    d = res[("main", main_name)]
    a, b = part_of(d, "2015-2022"), part_of(d, "2023-2026")
    yearly = d.groupby(d.entry_time.dt.year).net.sum()
    checks = {f"At least 300 trades: {len(d)}": len(d) >= 300, f"Net above $0 in 2015-2022 ({a.net.sum():+.0f}) and 2023-2026 ({b.net.sum():+.0f})": a.net.sum() > 0 and b.net.sum() > 0,
              f"Profit factor at least 1.20: {pf(d.net.to_numpy()):.2f}": pf(d.net.to_numpy()) >= 1.2, f"At least 9 of 12 years positive: {int((yearly > 0).sum())} of {len(yearly)}": int((yearly > 0).sum()) >= 9,
              f"Net without the 10 best trades above $0: {d.net.sum() - d.net.nlargest(10).sum():+.0f}": d.net.sum() - d.net.nlargest(10).sum() > 0}
    verdict = "INCONCLUSIVE" if len(d) < 300 else ("PASS" if all(checks.values()) else "FAIL")
    L = ["# Reel strategy: M5 EMA 22/55, London box, pivot targets (XAUUSD 0.01 lot)", "", f"## VERDICT (main version, main costs): {verdict}", ""] + [f"- {k}: **{'met' if v else 'not met'}**" for k, v in checks.items()] + [""]
    L += [f"Rules written first: `research/ema_pivot_reel/PLAN.md`. XM Standard M1 candles, 1 Jan 2015 to {m1.utc.iloc[-1]:%d %b %Y}.", ""]
    for cost in COSTS:
        for p in periods:
            L += [f"## {cost if cost == 'no costs' else cost + ' costs'}: {p}", ""] + table({n: numbers(part_of(res[(cost, n)], p), days_of(p)) for n in VERSIONS})
    ys, ms = [], []
    for n in VERSIONS:
        x = res[("main", n)]
        ys.append(x.groupby(x.entry_time.dt.year).net.sum().rename(n))
        ms.append(x.groupby(x.entry_time.dt.to_period("M")).net.sum().rename(n))
    y = pd.concat(ys, axis=1).fillna(0)
    L += ["## Net by year, main costs ($)", "", "| year | " + " | ".join(y.columns) + " | main version trades |", "|---" * (len(y.columns) + 2) + "|"]
    L += [f"| {i} | " + " | ".join(f"{v:+.0f}" for v in r) + f" | {int((d.entry_time.dt.year == i).sum())} |" for i, r in zip(y.index, y.to_numpy())] + [""]
    pd.concat(ms, axis=1).fillna(0).to_csv(OUT / "monthly_main_costs.csv", index_label="month")
    L += ["## Setups not traded (main costs)", ""] + table({n: funnels[("main", n)] for n in VERSIONS})
    L += ["## Limits", "", "- M1 candles with one recorded spread; inside a minute the order is unknown, so the stop is counted first. With very tight stops this matters a lot.",
          "- XM Standard prices; the reel used OANDA on TradingView. The 2023-2026 spread on this account was mostly $0.30 to $0.55.", "- Both periods were studied before by other tests. Four versions are shown; only the main one decides the verdict. No news filter; no demo orders.", ""]
    (OUT / "REPORT.md").write_text("\n".join(L), encoding="utf-8")
    pd.concat([res[("main", n)].assign(version=n) for n in VERSIONS]).drop(columns=["a", "j"]).to_csv(OUT / "trades_main_costs.csv.gz", index=False)
    print("\n".join(L[:L.index("## cheaper costs: 2015-2022")]))
    print("\n".join(L[L.index("## cheaper costs: All 2015-2026"):L.index("## no costs: 2015-2022")]))
    print("\n".join(L[L.index("## no costs: All 2015-2026"):]))
    ex = d[d.entry_time.dt.date == pd.Timestamp("2025-02-14").date()]
    print("\nOWNER'S EXAMPLE DAY, main version:")
    print(ex[["entry_time", "exit_time", "side", "entry", "stop", "target", "exit", "rule", "net"]].round(2).to_string(index=False))


if __name__ == "__main__":
    main()
