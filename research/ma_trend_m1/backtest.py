"""Owner's MA 9/21 M1 strategy with sideways filter and trailing stop (PLAN.md). Research only. 2015-2022 only."""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
M1_FILE = ROOT / "work" / "repro_s4" / "src" / "datastore" / "GOLD_M1.parquet"
OUT = ROOT / "reports" / "ma_trend_m1"
START, END = pd.Timestamp("2015-01-01"), pd.Timestamp("2023-01-01")
WAIT, SLOPE_BARS, SLOPE_ATR, GAP_ATR, TANGLE_BARS, TANGLE_MAX, ER_BARS, ER_MIN, SWING, BUFFER, RR = 10, 5, 0.25, 0.25, 30, 1, 20, 0.30, 10, 0.01, 2.0
COSTS = {"main": (None, 0.10), "cheaper": (0.26, 0.0), "no costs": (0.0, 0.0)}
EXITS = {"trail (MT5 style)": "price", "trail along the 21 line": "ma", "no trail": "none"}


def load():
    d = pd.read_parquet(M1_FILE, columns=["time_server", "open", "high", "low", "close", "spread"]).rename(columns={"time_server": "time"})
    d = d[(d.time >= "2014-06-01") & (d.time < END)].sort_values("time").drop_duplicates("time").reset_index(drop=True)
    d["spread"] = d.spread.astype(float).where(d.spread > 0).ffill().fillna(35) * 0.01
    assert d.time.max() < END
    return d


def indicators(d, kind):
    c = d.close
    if kind == "SMA":
        fast, slow = c.rolling(9).mean(), c.rolling(21).mean()
    else:
        fast, slow = c.ewm(span=9, adjust=False).mean(), c.ewm(span=21, adjust=False).mean()
    pc = c.shift(1)
    atr = pd.concat([d.high - d.low, (d.high - pc).abs(), (d.low - pc).abs()], axis=1).max(axis=1).ewm(alpha=1 / 14, adjust=False).mean()
    diff = (fast - slow).to_numpy()
    prev = np.r_[np.nan, diff[:-1]]
    cross = np.where((diff > 0) & (prev <= 0), 1, np.where((diff < 0) & (prev >= 0), -1, 0))
    cross[:300] = 0
    er = (c - c.shift(ER_BARS)).abs() / c.diff().abs().rolling(ER_BARS).sum()
    other = pd.Series((cross != 0).astype(float)).rolling(TANGLE_BARS).sum().shift(1)
    return dict(fast=fast.to_numpy(), slow=slow.to_numpy(), atr=atr.to_numpy(), cross=cross, er=er.to_numpy(), other=other.to_numpy(),
                swing_low=d.low.rolling(SWING).min().to_numpy(), swing_high=d.high.rolling(SWING).max().to_numpy())


def entries(I, filtered):
    """[(signal candle index, side, cross candle index)] using only candles up to the signal candle."""
    fast, slow, atr, er, other = I["fast"], I["slow"], I["atr"], I["er"], I["other"]
    n = len(fast)
    out = []
    for k in np.flatnonzero(I["cross"]):
        side = int(I["cross"][k])
        if not filtered:
            out.append((int(k), side, int(k)))
            continue
        if other[k] > TANGLE_MAX:
            continue
        for i in range(k, min(k + WAIT + 1, n)):
            if side * (fast[i] - slow[i]) <= 0:
                break
            if (side * (fast[i] - fast[i - SLOPE_BARS]) > 0 and side * (slow[i] - slow[i - SLOPE_BARS]) >= SLOPE_ATR * atr[i]
                    and side * (fast[i] - slow[i]) >= GAP_ATR * atr[i] and er[i] >= ER_MIN):
                out.append((int(i), side, int(k)))
                break
    return out


class Prices:
    def __init__(self, d, cost):
        fixed, self.slip = COSTS[cost]
        self.t = d.time.to_numpy()
        self.o, self.h, self.l = (d[k].tolist() for k in ("open", "high", "low"))
        self.sp = d.spread.tolist() if fixed is None else [fixed] * len(d)


def run(P, I, signals, exit_kind, first_index):
    rows, free = [], -1
    o, h, l, sp, slip = P.o, P.h, P.l, P.sp, P.slip
    slow, n = I["slow"].tolist(), len(o)
    low10, high10 = I["swing_low"], I["swing_high"]
    for i, side, k in signals:
        a = i + 1
        if i < first_index or a >= n or a <= free:
            continue
        spread = sp[a]
        fill = o[a] + spread + slip if side > 0 else o[a] - slip
        chart_stop = low10[i] - BUFFER if side > 0 else high10[i] + BUFFER
        stop = chart_stop if side > 0 else chart_stop + sp[i]
        if side * ((o[a] if side > 0 else o[a] + spread) - stop) <= 1e-9:
            continue
        distance = side * (fill - stop)
        risk = distance + slip
        if distance <= 1e-9:
            continue
        target = fill + side * RR * risk
        level, moved, best = float(stop), False, None
        j = a
        result = None
        while j < n:
            add = 0.0 if side > 0 else sp[j]
            op, hi, lo = o[j] + add, h[j] + add, l[j] + add
            if (lo <= level) if side > 0 else (hi >= level):
                raw = op if j > a and side * (op - level) < 0 else level
                result = (j, raw, slip, "trailed stop" if moved else "first stop")
                break
            if (hi >= target) if side > 0 else (lo <= target):
                result = (j, target, 0.0, "target")
                break
            new = None
            if exit_kind == "price":
                reach = hi if side > 0 else lo
                best = reach if best is None else (max(best, reach) if side > 0 else min(best, reach))
                new = best - side * distance
            elif exit_kind == "ma":
                new = slow[j] if side > 0 else slow[j] + sp[j]
            if new is not None and side * (new - level) > 1e-9:
                level, moved = new, True
            j += 1
        if result is None:
            break
        j, raw, slip_out, rule = result
        net = side * (raw - side * slip_out - fill)
        spread_cost = spread if side > 0 else sp[j]
        slippage = slip + slip_out
        rows.append((i, k, a, j, side, fill, stop, target, raw - side * slip_out, rule, net, net + spread_cost + slippage, spread_cost, slippage, risk))
        free = j
    d = pd.DataFrame(rows, columns=["signal", "cross", "a", "j", "side", "entry", "stop", "target", "exit", "rule", "net", "gross", "spread_cost", "slippage", "risk"])
    d["entry_time"], d["exit_time"] = P.t[d.a], P.t[d.j]
    return d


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


def numbers(d, days):
    u = d.net.to_numpy()
    w, l = u[u > 0], u[u <= 0]
    daily = d.groupby(d.exit_time.dt.normalize()).net.sum().reindex(days.union(pd.DatetimeIndex(d.exit_time.dt.normalize().unique())), fill_value=0.0)
    y = d.groupby(d.entry_time.dt.year).net.sum()
    m = d.groupby(d.entry_time.dt.to_period("M")).net.sum()
    hold = (d.exit_time - d.entry_time).dt.total_seconds() / 60 + 1
    r = d.rule.value_counts()
    return {"Trades": len(d), "BUY / SELL": f"{int((d.side > 0).sum())} / {int((d.side < 0).sum())}", "Trades per day": round(len(d) / len(days), 1), "Win rate %": round(100 * len(w) / len(d), 1),
            "Win rate needed %": round(100 * -l.mean() / (w.mean() - l.mean()), 1), "Average win $": round(w.mean(), 2), "Average loss $": round(l.mean(), 2), "Gross before costs $": round(d.gross.sum()),
            "Spread $": round(-d.spread_cost.sum()), "Slippage $": round(-d.slippage.sum()), "NET $": round(u.sum()), "Average per trade $": round(u.mean(), 3), "Profit factor": round(pf(u), 2),
            "Largest fall $": round(fall(u)), "Losses in a row": streak(u), "Best trade $": round(u.max(), 2), "Worst trade $": round(u.min(), 2), "Net without 10 best $": round(u.sum() - np.sort(u)[-10:].sum()),
            "Profitable years": f"{int((y > 0).sum())} of {len(y)}", "years_pos": int((y > 0).sum()), "Profitable months": f"{int((m > 0).sum())} of {len(m)}", "Middle planned risk $": round(d.risk.median(), 2),
            "Middle holding minutes": round(hold.median()), "Reached 2R target %": round(100 * r.get("target", 0) / len(d), 1), "Trailed stop %": round(100 * r.get("trailed stop", 0) / len(d), 1),
            "First stop %": round(100 * r.get("first stop", 0) / len(d), 1), "Average day $": round(daily.mean(), 2), "Profitable days %": round(100 * (daily > 0).mean(), 1), "Worst day $": round(daily.min()),
            "BUY net $": round(d[d.side > 0].net.sum()), "SELL net $": round(d[d.side < 0].net.sum())}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    m1 = load()
    first = int(np.searchsorted(m1.time.to_numpy(), START.to_datetime64()))
    per_day = m1[m1.time >= START].groupby(m1.time.dt.normalize()).size()
    days = pd.DatetimeIndex(per_day[per_day >= 600].index)
    inds = {k: indicators(m1, k) for k in ("SMA", "EMA")}
    sigs = {(k, f): entries(inds[k], f) for k in inds for f in (True, False)}
    cut = len(m1) // 2                                                                  # no look-ahead
    part = m1.iloc[:cut].reset_index(drop=True)
    for k in inds:
        for f in (True, False):
            early = entries(indicators(part, k), f)
            assert early == [x for x in sigs[(k, f)] if x[0] < cut][:len(early)] and len(early) > 1000
    res, trades, yearly, monthly = {}, {}, {}, {}
    for cost in COSTS:
        P = Prices(m1, cost)
        for kind in ("SMA", "EMA"):
            for filtered in (True, False):
                for label, how in EXITS.items():
                    name = f"{kind}, {'sideways filter' if filtered else 'no filter'}, {label}"
                    d = run(P, inds[kind], sigs[(kind, filtered)], how, first)
                    res[(cost, name)] = numbers(d, days)
                    if cost == "main":
                        trades[name] = d
                        yearly[name] = d.groupby(d.entry_time.dt.year).net.sum()
                        monthly[name] = d.groupby(d.entry_time.dt.to_period("M")).net.sum()
                    x = res[(cost, name)]
                    print(f"{cost:8s} {name:48s} trades {x['Trades']:6d} win {x['Win rate %']:5.1f}% gross {x['Gross before costs $']:7d} net {x['NET $']:7d} PF {x['Profit factor']}", flush=True)
    main_name = "SMA, sideways filter, trail (MT5 style)"
    x = res[("main", main_name)]
    checks = {f"At least 300 trades: {x['Trades']:,}": x["Trades"] >= 300, f"Net above $0: {x['NET $']:+,}": x["NET $"] > 0, f"Profit factor at least 1.20: {x['Profit factor']}": x["Profit factor"] >= 1.2,
              f"At least 6 of 8 years positive: {x['Profitable years']}": x["years_pos"] >= 6, f"Net without the 10 best trades above $0: {x['Net without 10 best $']:+,}": x["Net without 10 best $"] > 0}
    verdict = "PASS" if all(checks.values()) else "FAIL"
    L = ["# Owner's MA 9/21 M1 strategy (sideways filter, trailing stop, 1:2): 2015-2022", "", f"## VERDICT (main version, main costs): {verdict}", ""] + [f"- {k}: **{'met' if v else 'not met'}**" for k, v in checks.items()] + [""]
    L += ["Rules written first: `research/ma_trend_m1/PLAN.md`. No 2023-2026 data was loaded. Dollars at 0.01 lot.", ""]
    for cost in COSTS:
        names = [n for c, n in res if c == cost]
        keys = [k for k in res[(cost, names[0])] if k != "years_pos"]
        for kind in ("SMA", "EMA"):
            cols = [n for n in names if n.startswith(kind)]
            L += [f"## {cost}: {kind}", "", "| | " + " | ".join(c[len(kind) + 2:] for c in cols) + " |", "|---" * (len(cols) + 1) + "|"] + [f"| {k} | " + " | ".join(str(res[(cost, c)][k]) for c in cols) + " |" for k in keys] + [""]
    y = pd.DataFrame(yearly).fillna(0)
    L += ["## Net by year, main costs ($)", "", "| version | " + " | ".join(str(i) for i in y.index) + " |", "|---" * (len(y.index) + 1) + "|"] + [f"| {c} | " + " | ".join(f"{v:+.0f}" for v in y[c]) + " |" for c in y.columns] + [""]
    pd.DataFrame(monthly).fillna(0).to_csv(OUT / "monthly_main_costs.csv", index_label="month")
    trades[main_name].drop(columns=["signal", "cross", "a", "j"]).to_csv(OUT / "trades_main_version.csv", index=False)
    f = sigs[("SMA", True)]
    L += ["## How strict the sideways filter is (SMA)", "", f"- Crosses from 2015 to 2022: {sum(1 for i, _, _ in sigs[('SMA', False)] if i >= first):,}. Passing the filter: {sum(1 for i, _, _ in f if i >= first):,}.",
          f"- Middle wait after the cross: {int(np.median([i - k for i, _, k in f if i >= first]))} candles.", "", "## Limits", "",
          "- M1 candles: the order of prices inside a minute is unknown (stop first; the trail moves only after a candle closes). A real MT5 trailing stop moves on every tick, so live results would differ.",
          "- One recorded spread per candle. The filter numbers are my translation of the screenshots. No news filter; no demo orders.", ""]
    (OUT / "REPORT.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L[:L.index("## cheaper: SMA")]))
    print("\n".join(L[L.index("## Net by year, main costs ($)"):]))
    return m1, inds, sigs, trades[main_name]


if __name__ == "__main__":
    main()
