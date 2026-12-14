"""MA 9/21 crossover (PLAN.md). Research only: reads saved candles, sends nothing. 2015-2022 only."""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
M1_FILE = ROOT / "work" / "repro_s4" / "src" / "datastore" / "GOLD_M1.parquet"
OUT = ROOT / "reports" / "ma_crossover"
START, STOP_BEFORE = pd.Timestamp("2015-01-01"), pd.Timestamp("2023-01-01")
TFS = {"M1": 1, "M5": 5, "M15": 15, "H1": 60}
SL_PCT, TP_PCT, FAST, SLOW = 0.01, 0.02, 9, 21
COSTS = {"main": (None, 0.10), "cheaper": (0.26, 0.0), "no costs": (0.0, 0.0)}


def load():
    d = pd.read_parquet(M1_FILE, columns=["time_server", "open", "high", "low", "close", "spread"])
    d = d.rename(columns={"time_server": "time"})
    d = d[(d.time >= "2014-06-01") & (d.time < STOP_BEFORE)].sort_values("time").drop_duplicates("time").reset_index(drop=True)
    d["spread"] = d.spread.astype(float).where(d.spread > 0).ffill().fillna(35) * 0.01
    assert d.time.max() < STOP_BEFORE
    return d


def crosses(m1, minutes, kind):
    """(M1 entry index, side) for every cross, using completed candles only."""
    g = m1.set_index("time").resample(f"{minutes}min", label="left", closed="left")
    c = g.close.last().dropna()
    if kind == "SMA":
        f, s = c.rolling(FAST).mean(), c.rolling(SLOW).mean()
    else:
        f, s = c.ewm(span=FAST, adjust=False).mean(), c.ewm(span=SLOW, adjust=False).mean()
    d = (f - s).to_numpy()
    prev = np.r_[np.nan, d[:-1]]
    side = np.where((d > 0) & (prev <= 0), 1, np.where((d < 0) & (prev >= 0), -1, 0))
    side[:200] = 0
    k = np.flatnonzero(side)
    closes = (c.index[k] + pd.Timedelta(minutes=minutes)).to_numpy()
    entry = np.searchsorted(m1.time.to_numpy(), closes)                                 # first M1 candle opening at or after the signal close
    ok = entry < len(m1)
    entry, side = entry[ok], side[k][ok]
    keep = m1.time.to_numpy()[entry] >= START.to_datetime64()
    return entry[keep], side[keep]


class Prices:
    def __init__(self, m1, cost):
        fixed, self.slip = COSTS[cost]
        self.o, self.h, self.l = (m1[k].to_numpy(float) for k in ("open", "high", "low"))
        self.sp = m1.spread.to_numpy(float) if fixed is None else np.full(len(m1), fixed)
        self.ah, self.al, self.ao = self.h + self.sp, self.l + self.sp, self.o + self.sp

    def trade(self, a, side, until):
        """Entry at the open of M1 candle a. `until`: M1 index of the opposite cross (reverse mode) or None. Returns a dict or None when unfinished."""
        n = len(self.o)
        fill = self.ao[a] + self.slip if side > 0 else self.o[a] - self.slip
        sl, tp = fill * (1 - side * SL_PCT), fill * (1 + side * TP_PCT)
        end = n if until is None else until
        low, high, op = (self.l, self.h, self.o) if side > 0 else (self.al, self.ah, self.ao)
        start, size = a, 256
        while start < end:
            stop_at = min(start + size, end)
            stopped = (low[start:stop_at] <= sl) if side > 0 else (high[start:stop_at] >= sl)
            reached = (high[start:stop_at] >= tp) if side > 0 else (low[start:stop_at] <= tp)
            hit = stopped | reached
            if hit.any():
                k = int(hit.argmax())
                j = start + k
                if stopped[k]:
                    raw = op[j] if j > a and side * (op[j] - sl) < 0 else sl
                    return self.close(a, j, side, fill, raw, self.slip, "stop")
                return self.close(a, j, side, fill, tp, 0.0, "target")
            start, size = stop_at, size * 2
        if until is None:
            return None
        return self.close(a, until, side, fill, self.o[until] if side > 0 else self.ao[until], self.slip, "opposite cross")

    def close(self, a, j, side, fill, raw, slip_out, rule):
        net = side * (raw - slip_out * side - fill)
        spread_cost = self.sp[a] if side > 0 else self.sp[j]
        slippage = self.slip + slip_out
        return dict(a=a, j=j, side=side, entry=fill, exit=raw - side * slip_out, net=net, gross=net + spread_cost + slippage, spread_cost=spread_cost, slippage=slippage, rule=rule)


def run(P, entry, side, mode):
    rows, free = [], -1
    if mode == "hold":
        for a, s in zip(entry, side):
            if a <= free:
                continue
            x = P.trade(int(a), int(s), None)
            if x is None:
                break
            rows.append(x)
            free = x["j"]
    else:
        for i, (a, s) in enumerate(zip(entry, side)):
            if i + 1 >= len(entry):
                break
            # crosses alternate in direction, so the next one is the opposite cross
            x = P.trade(int(a), int(s), int(entry[i + 1]))
            rows.append(x)
    return pd.DataFrame(rows)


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
    u = d.net.to_numpy()
    wins, losses = u[u > 0], u[u <= 0]
    daily = d.groupby(d.exit_time.dt.normalize()).net.sum().reindex(days, fill_value=0.0)
    yearly = d.groupby(d.entry_time.dt.year).net.sum()
    lo, hi = month_range(d)
    hold = (d.exit_time - d.entry_time).dt.total_seconds() / 3600
    return {"trades": len(d), "buy": int((d.side > 0).sum()), "sell": int((d.side < 0).sum()), "win_pct": 100 * (u > 0).mean(), "need_win_pct": 100 * -losses.mean() / (wins.mean() - losses.mean()),
            "avg_win": wins.mean(), "avg_loss": losses.mean(), "gross": d.gross.sum(), "spread_cost": d.spread_cost.sum(), "slippage": d.slippage.sum(), "net": u.sum(), "avg_net": u.mean(),
            "avg_low": lo, "avg_high": hi, "profit_factor": pf(u), "max_fall": fall(d.sort_values("exit_time").net.to_numpy()), "losses_in_a_row": streak(u), "best_trade": u.max(), "worst_trade": u.min(),
            "target_exits": int((d.rule == "target").sum()), "stop_exits": int((d.rule == "stop").sum()), "cross_exits": int((d.rule == "opposite cross").sum()),
            "hold_hours_median": hold.median(), "hold_hours_average": hold.mean(), "trades_per_day": len(d) / len(days), "avg_day": daily.mean(), "median_day": daily.median(),
            "profitable_days_pct": 100 * (daily > 0).mean(), "best_day": daily.max(), "worst_day": daily.min(), "years_positive": int((yearly > 0).sum()), "years": len(yearly),
            "months_positive": int((d.groupby(d.entry_time.dt.to_period("M")).net.sum() > 0).sum()), "months": int(d.entry_time.dt.to_period("M").nunique()),
            "net_without_10_best": u.sum() - np.sort(u)[-10:].sum(), "buy_net": d[d.side > 0].net.sum(), "sell_net": d[d.side < 0].net.sum(), "buy_win_pct": 100 * (d[d.side > 0].net > 0).mean(),
            "sell_win_pct": 100 * (d[d.side < 0].net > 0).mean()}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    m1 = load()
    t = m1.time.to_numpy()
    cut = len(m1) // 2                                                                  # no look-ahead
    for tf, minutes in TFS.items():
        for kind in ("SMA", "EMA"):
            a, s = crosses(m1, minutes, kind)
            pa, ps = crosses(m1.iloc[:cut].reset_index(drop=True), minutes, kind)
            n = max(len(pa) - 2, 0)
            assert (a[:n] == pa[:n]).all() and (s[:n] == ps[:n]).all()
            assert (s[1:] * s[:-1] == -1).mean() > 0.999
    per_day = m1[m1.time >= START].groupby(m1.time.dt.normalize()).size()
    days = pd.DatetimeIndex(per_day[per_day >= 600].index)
    rows, yearly, monthly, keep = [], [], [], {}
    for cost in COSTS:
        P = Prices(m1, cost)
        for tf, minutes in TFS.items():
            for kind in ("SMA", "EMA"):
                entry, side = crosses(m1, minutes, kind)
                for mode in ("hold", "reverse"):
                    d = run(P, entry, side, mode)
                    d["entry_time"], d["exit_time"] = t[d.a], t[d.j]
                    all_days = days.union(pd.DatetimeIndex(d.exit_time.dt.normalize().unique()))
                    row = dict(cost=cost, timeframe=tf, average=kind, mode=mode)
                    row.update(numbers(d, all_days))
                    rows.append(row)
                    if cost == "main":
                        keep[(tf, kind, mode)] = d
                        for k, v in d.groupby(d.entry_time.dt.year).net.agg(["sum", "size"]).iterrows():
                            yearly.append(dict(timeframe=tf, average=kind, mode=mode, year=k, net=v["sum"], trades=int(v["size"])))
                        for k, v in d.groupby(d.entry_time.dt.to_period("M")).net.agg(["sum", "size"]).iterrows():
                            monthly.append(dict(timeframe=tf, average=kind, mode=mode, month=str(k), net=v["sum"], trades=int(v["size"])))
                    print(f"{cost:8s} {tf:3s} {kind} {mode:7s} trades {row['trades']:6d} win {row['win_pct']:5.1f}% net {row['net']:9.0f} PF {row['profit_factor']:.2f}", flush=True)
    res = pd.DataFrame(rows)
    res.to_csv(OUT / "results_all.csv", index=False)
    pd.DataFrame(yearly).to_csv(OUT / "yearly_main.csv", index=False)
    pd.DataFrame(monthly).to_csv(OUT / "monthly_main.csv", index=False)
    pd.concat([d.assign(timeframe=k[0], average=k[1], mode=k[2]) for k, d in keep.items()]).drop(columns=["a", "j"]).to_csv(OUT / "trades_main.csv.gz", index=False)
    # ---------------------------------------------------------------- report
    main_rows = res[res.cost == "main"]
    ok = main_rows[(main_rows.net > 0) & (main_rows.profit_factor >= 1.2) & (main_rows.years_positive >= 6) & (main_rows.net_without_10_best > 0)]
    L = ["# Moving average 9/21 crossover: XAUUSD 0.01 lot, 2015-2022", "", "Rules and choices (written first): `research/ma_crossover/PLAN.md`. **No 2023-2026 data was used.** LuxAlgo levels were not tested. Swap is not included.", "",
         f"## Versions meeting the 'worth a further look' rule with main costs: {len(ok)} of {len(main_rows)}", ""]

    def table(frame, cols):
        head = ["timeframe", "average", "mode"] + [c for c, _, _ in cols]
        out = ["| " + " | ".join(head) + " |", "|---" * len(head) + "|"]
        for r in frame.itertuples():
            out.append("| " + " | ".join([r.timeframe, r.average, r.mode] + [format(getattr(r, k), f) for _, k, f in cols]) + " |")
        return out + [""]

    groups = {"Trades and win rate": [("trades", "trades", ",.0f"), ("BUY", "buy", ",.0f"), ("SELL", "sell", ",.0f"), ("win %", "win_pct", ".1f"), ("win % needed", "need_win_pct", ".1f"), ("avg win $", "avg_win", ".2f"), ("avg loss $", "avg_loss", ".2f"), ("best $", "best_trade", ".2f"), ("worst $", "worst_trade", ".2f")],
              "Money": [("gross $", "gross", ",.0f"), ("spread $", "spread_cost", ",.0f"), ("slippage $", "slippage", ",.0f"), ("net $", "net", ",.0f"), ("avg/trade $", "avg_net", ".3f"), ("95% low", "avg_low", ".3f"), ("95% high", "avg_high", ".3f"), ("profit factor", "profit_factor", ".2f")],
              "Risk and consistency": [("largest fall $", "max_fall", ",.0f"), ("losses in a row", "losses_in_a_row", ".0f"), ("years +", "years_positive", ".0f"), ("months +", "months_positive", ".0f"), ("of months", "months", ".0f"), ("net without 10 best $", "net_without_10_best", ",.0f")],
              "Exits, time and days": [("target", "target_exits", ",.0f"), ("stop", "stop_exits", ",.0f"), ("cross", "cross_exits", ",.0f"), ("median hold h", "hold_hours_median", ".2f"), ("avg hold h", "hold_hours_average", ".2f"), ("trades/day", "trades_per_day", ".2f"), ("avg day $", "avg_day", ".2f"), ("median day $", "median_day", ".2f"), ("profitable days %", "profitable_days_pct", ".1f"), ("best day $", "best_day", ".0f"), ("worst day $", "worst_day", ".0f")],
              "BUY and SELL": [("BUY net $", "buy_net", ",.0f"), ("BUY win %", "buy_win_pct", ".1f"), ("SELL net $", "sell_net", ",.0f"), ("SELL win %", "sell_win_pct", ".1f")]}
    for cost in COSTS:
        L += [f"## {cost} costs", ""]
        for title, cols in groups.items():
            L += [f"### {title}", ""] + table(res[res.cost == cost], cols)
    y = pd.DataFrame(yearly)
    y["version"] = y.timeframe + " " + y.average + " " + y["mode"]
    piv = y.pivot_table(index="year", columns="version", values="net", aggfunc="sum")
    L += ["## Net by year, main costs ($)", "", "| year | " + " | ".join(piv.columns) + " |", "|---" * (len(piv.columns) + 1) + "|"] + [f"| {i} | " + " | ".join(f"{v:+.0f}" for v in r) + " |" for i, r in zip(piv.index, piv.to_numpy())] + [""]
    L += ["Monthly figures: `monthly_main.csv`. Every main-cost trade: `trades_main.csv.gz`.", "", "## Limits", "",
          "- Candle data with one recorded spread per candle; inside one M1 candle the order is unknown (stop first).", "- Swap is not included; trades with a 1% stop and 2% target often last days, so real results would differ and are likely worse for BUY trades.",
          "- 2015-2022 was used by earlier studies. Sixteen versions were tried.", ""]
    (OUT / "REPORT.md").write_text("\n".join(L), encoding="utf-8")
    print("\nversions meeting the rule:", len(ok))
    if len(ok):
        print(ok[["timeframe", "average", "mode", "net", "profit_factor", "years_positive"]].to_string(index=False))


if __name__ == "__main__":
    main()
