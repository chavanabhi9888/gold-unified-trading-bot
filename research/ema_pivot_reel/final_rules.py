"""Rule choice per timeframe (PLAN_filters.md). 2015-2022 only: choose on 2015-2019, check once on 2020-2022. Research only."""
import json

import numpy as np
import pandas as pd

import backtest as bt

START, CHECK, END = pd.Timestamp("2015-01-01"), pd.Timestamp("2020-01-01"), pd.Timestamp("2023-01-01")
TFS = {"M1": (1, "15min", "daily", True), "M5": (5, "60min", "daily", True), "M15": (15, "240min", "daily", True), "H1": (60, "1D", "weekly", False)}
BASES = [("cross", 1), ("cross", 2), ("swing", 1), ("swing", 2)]
FLAGS = {"trend": "Close on the trade's side of the chart's EMA200", "htf": "Higher chart agrees (close on the trade's side of its EMA55)", "pivot_side": "BUY only above the daily pivot P, SELL only below",
         "skip_early": "No entries 07:00-10:00 UTC", "skip_middle": "No entries 10:00-13:00 UTC", "skip_late": "No entries 13:00-16:00 UTC", "calm": "No other cross in the previous 20 candles",
         "body": "Signal candle body in the trade's direction at least 0.5 x ATR", "volume": "Signal candle volume above its 20-candle average", "atr_high": "ATR at or above its 100-candle median",
         "atr_low": "ATR below its 100-candle median"}
GATES = {"rr1": ("Planned reward at least 1 x the risk", lambda r, w, c: w >= 1.0 * r), "rr2": ("Planned reward at least 2 x the risk", lambda r, w, c: w >= 2.0 * r),
         "cost15": ("Costs at most 15% of the risk", lambda r, w, c: c <= 0.15 * r), "cost25": ("Costs at most 25% of the risk", lambda r, w, c: c <= 0.25 * r)}


def load():
    m1 = pd.read_parquet(bt.M1_FILE, columns=["time", "time_server", "open", "high", "low", "close", "spread", "volume"])
    m1["utc"] = m1.time.dt.tz_localize(None)
    m1 = m1[(m1.utc >= "2014-06-01") & (m1.utc < END)].sort_values("utc").drop_duplicates("utc").reset_index(drop=True)
    m1["spread"] = m1.spread.astype(float).where(m1.spread > 0).ffill().fillna(35) * 0.01
    assert m1.utc.max() < END
    return m1


def weekly_pivots(m1):
    week = m1.time_server.dt.to_period("W")
    g = m1.groupby(week).agg(high=("high", "max"), low=("low", "min"), close=("close", "last"))
    prev = g.shift(1).dropna()
    out = {}
    days = m1.time_server.dt.normalize().unique()
    for day in pd.DatetimeIndex(days):
        key = day.to_period("W")
        if key in prev.index:
            H, L, C = prev.loc[key, ["high", "low", "close"]]
            P = (H + L + C) / 3
            out[day] = np.sort([L - 2 * (H - P), P - (H - L), 2 * P - H, P, 2 * P - L, P + (H - L), H + 2 * (P - L)])
    return out


def prepare(m1, minutes, higher, daily_piv):
    """Signals of one timeframe with every condition flag, from completed candles only."""
    g = m1.set_index("utc").resample(f"{minutes}min", label="left", closed="left")
    d = g.agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna()
    c = d.close
    fast, slow, e200 = (c.ewm(span=n, adjust=False).mean() for n in (22, 55, 200))
    diff = (fast - slow).to_numpy()
    prev = np.r_[np.nan, diff[:-1]]
    side = np.where((diff > 0) & (prev <= 0), 1, np.where((diff < 0) & (prev >= 0), -1, 0))
    side[:300] = 0
    pc = c.shift(1)
    atr = pd.concat([d.high - d.low, (d.high - pc).abs(), (d.low - pc).abs()], axis=1).max(axis=1).ewm(alpha=1 / 14, adjust=False).mean()
    atr_mid = atr.rolling(100).median().shift(1)
    vavg = d.volume.astype(float).rolling(20).mean().shift(1)
    recent = pd.Series((side != 0).astype(float), index=d.index).rolling(20).sum().shift(1)
    swing_hi, swing_lo = d.high.rolling(10).max(), d.low.rolling(10).min()
    hg = m1.set_index("utc").close.resample(higher, label="left", closed="left").last().dropna()
    h_diff = hg - hg.ewm(span=55, adjust=False).mean()
    h_close = (hg.index + pd.Timedelta(higher)).to_numpy()
    t = m1.utc.to_numpy()
    k = np.flatnonzero(side)
    closes = (d.index[k] + pd.Timedelta(minutes=minutes)).to_numpy()
    entry = np.searchsorted(t, closes)
    out = []
    for n, (i, a, when) in enumerate(zip(k, entry, closes)):
        stamp = pd.Timestamp(when)
        minute = stamp.hour * 60 + stamp.minute
        s = int(side[i])
        window_end = (stamp.normalize() + pd.Timedelta(hours=16)).to_datetime64()
        if not (7 * 60 < minute <= 16 * 60) or stamp < START or a >= len(t) or t[a] - when > np.timedelta64(5, "m"):
            continue
        if minutes < 60 and t[a] >= window_end:
            continue
        j = int(np.searchsorted(h_close, when, side="right")) - 1
        day = m1.time_server.iat[a].normalize()
        levels = daily_piv.get(day)
        flags = dict(trend=bool(s * (c.iat[i] - e200.iat[i]) > 0), htf=bool(j >= 0 and s * h_diff.iat[j] > 0), pivot_side=bool(levels is not None and s * (c.iat[i] - levels[3]) > 0),
                     skip_early=minute > 10 * 60, skip_middle=not (10 * 60 < minute <= 13 * 60), skip_late=minute <= 13 * 60, calm=bool(recent.iat[i] == 0), body=bool(s * (c.iat[i] - d.open.iat[i]) >= 0.5 * atr.iat[i]),
                     volume=bool(d.volume.iat[i] > vavg.iat[i]), atr_high=bool(atr.iat[i] >= atr_mid.iat[i]), atr_low=bool(atr.iat[i] < atr_mid.iat[i]))
        cross = max(fast.iat[i], slow.iat[i]) if s < 0 else min(fast.iat[i], slow.iat[i])
        out.append(dict(a=int(a), side=s, cross=float(cross), swing=float(swing_hi.iat[i] if s < 0 else swing_lo.iat[i]),
                        end=int(np.searchsorted(t, window_end)) if minutes < 60 else len(t), opposite=int(entry[n + 1]) if n + 1 < len(entry) else len(t), day=day, flags=flags))
    return out


def run(P, sigs, piv, base, conditions):
    stop_kind, nth = base
    flags = [x for x in conditions if x in FLAGS]
    gates = [GATES[x][1] for x in conditions if x in GATES]
    rows, free = [], -1
    for x in sigs:
        if x["a"] < free or not all(x["flags"][f] for f in flags):
            continue
        levels = piv.get(x["day"])
        if levels is None:
            continue
        if gates:                                                                      # planned risk, reward and cost at the entry quote
            a, side = x["a"], x["side"]
            bid, spread = P.o[a], P.sp[a]
            beyond = levels[levels > bid] if side > 0 else levels[levels < bid][::-1]
            if len(beyond) < nth:
                continue
            chart_stop = {"cross": x["cross"], "swing": x["swing"]}[stop_kind]
            stop = chart_stop if side > 0 else chart_stop + spread
            fill = bid + spread + P.slip if side > 0 else bid - P.slip
            risk, reward = side * (fill - stop) + P.slip, side * (beyond[nth - 1] - fill)
            if risk <= 0 or not all(g(risk, reward, spread + 0.20) for g in gates):
                continue
        got = bt.trade(P, x, levels, stop_kind, nth)
        if isinstance(got, str):
            continue
        free = got["j"]
        rows.append(got)
    return pd.DataFrame(rows, columns=["a", "j", "entry_time", "exit_time", "side", "entry", "stop", "target", "exit", "rule", "net", "gross", "spread_cost", "slippage", "risk", "reward"])


def info(d, lo, hi):
    x = d[(d.entry_time >= lo) & (d.entry_time < hi)]
    if not len(x):
        return dict(trades=0, avg=float("nan"), net=0.0, pf=float("nan"), win=0.0, years_pos=0, fall=0.0, yearly={}, per_week=0.0)
    u = x.net.to_numpy()
    y = x.groupby(x.entry_time.dt.year).net.sum()
    return dict(trades=len(x), avg=float(u.mean()), net=float(u.sum()), pf=bt.pf(u), win=float(100 * (u > 0).mean()), years_pos=int((y > 0).sum()), fall=bt.fall(u),
                yearly={int(k): round(float(v)) for k, v in y.items()}, per_week=len(x) / ((hi - lo).days / 7), gross=float(x.gross.sum()),
                without10=float(u.sum() - np.sort(u)[-10:].sum()), buy=float(x[x.side > 0].net.sum()), sell=float(x[x.side < 0].net.sum()), risk=float(x.risk.median()), reward=float(x.reward.median()),
                target_hit=float(100 * (x.rule == "target").mean()), streak=bt.streak(u))


def yearly_avg(d):
    x = d[d.entry_time < CHECK]
    return x.groupby(x.entry_time.dt.year).net.mean()


def main():
    m1 = load()
    P = bt.Prices(m1, "main")
    daily, weekly = bt.pivots(m1), weekly_pivots(m1)
    out, L = {}, ["# Chosen rules per timeframe: reel strategy (2015-2022 only)", "", "Method fixed first: `research/ema_pivot_reel/PLAN_filters.md`. Choose on 2015-2019, check once on 2020-2022. No 2023-2026 data was loaded.", ""]
    for tf, (minutes, higher, kind, _) in TFS.items():
        sigs = prepare(m1, minutes, higher, daily)
        piv = daily if kind == "daily" else weekly
        choose = [x for x in sigs if m1.utc.iat[x["a"]] < CHECK]                            # selection sees only 2015-2019 signals
        tried = 0
        bases = {}
        for base in BASES:
            d = run(P, choose, piv, base, [])
            bases[base] = (info(d, START, CHECK), d)
            tried += 1
        base = max(bases, key=lambda b: bases[b][0]["avg"] if bases[b][0]["trades"] >= 150 else -1e9)
        chosen, best, best_d, steps = [], bases[base][0], bases[base][1], []
        while len(chosen) < 3:
            options = []
            for c in list(FLAGS) + list(GATES):
                if c in chosen:
                    continue
                d = run(P, choose, piv, base, chosen + [c])
                tried += 1
                s = info(d, START, CHECK)
                if s["trades"] < 150 or not s["avg"] - best["avg"] >= 0.05:
                    continue
                a, b = yearly_avg(d), yearly_avg(best_d)
                if int((a.reindex(range(2015, 2020)) > b.reindex(range(2015, 2020))).sum()) < 4:
                    continue
                options.append((s["avg"], c, s, d))
            if not options:
                break
            _, c, best, best_d = max(options, key=lambda z: z[0])
            chosen.append(c)
            steps.append((c, best))
        final = run(P, sigs, piv, base, chosen)                                             # the single check run
        plain = run(P, sigs, piv, base, [])
        a, b = info(final, START, CHECK), info(final, CHECK, END)
        usable = a["net"] > 0 and b["net"] > 0 and b["pf"] >= 1.2 and b["years_pos"] >= 2 and b["trades"] >= 100
        out[tf] = dict(base=base, conditions=chosen, tried=tried, choose=a, check=b, plain_choose=info(plain, START, CHECK), plain_check=info(plain, CHECK, END), usable=bool(usable),
                       steps=[(c, s["avg"], s["trades"]) for c, s in steps], bases={f"{k[0]}/{k[1]}": v[0]["avg"] for k, v in bases.items()})
        names = {"cross": "crossover level", "swing": "10-candle high/low"}
        L += [f"## {tf}: {'USABLE under the rule' if usable else 'NO USABLE RULE (best found, not for trading)'}", "",
              f"- Pivots: {kind}. Stop: {names[base[0]]}. Target: {'first' if base[1] == 1 else 'second'} pivot level.",
              "- Added conditions: " + (", ".join((FLAGS.get(c) or GATES[c][0]) for c in chosen) if chosen else "none qualified"), f"- Combinations tried: {tried}.", "",
              "| | 2015-2019 plain | 2015-2019 chosen | 2020-2022 plain | **2020-2022 chosen** |", "|---|---|---|---|---|"]
        for label, key, fmt in (("trades", "trades", "{:,}"), ("trades per week", "per_week", "{:.1f}"), ("win %", "win", "{:.1f}"), ("before costs $", "gross", "{:+.0f}"), ("net $", "net", "{:+.0f}"), ("average $", "avg", "{:+.3f}"),
                                ("profit factor", "pf", "{:.2f}"), ("largest fall $", "fall", "{:.0f}"), ("losses in a row", "streak", "{}"), ("net without 10 best $", "without10", "{:+.0f}"), ("BUY net $", "buy", "{:+.0f}"),
                                ("SELL net $", "sell", "{:+.0f}"), ("middle planned risk $", "risk", "{:.2f}"), ("middle planned reward $", "reward", "{:.2f}"), ("target reached %", "target_hit", "{:.1f}"), ("yearly net $", "yearly", "{}")):
            L.append(f"| {label} | " + " | ".join(fmt.format(z.get(key, 0)) for z in (out[tf]["plain_choose"], a, out[tf]["plain_check"], b)) + " |")
        L.append("")
        final.drop(columns=["a", "j"]).to_csv(bt.OUT / f"filtered_trades_{tf}_2015_2022.csv", index=False)
        print(f"{tf}: base {base} conditions {chosen} | choose net {a['net']:+.0f} avg {a['avg']:+.3f} PF {a['pf']:.2f} n {a['trades']} | CHECK net {b['net']:+.0f} avg {b['avg']:+.3f} PF {b['pf']:.2f} n {b['trades']} | usable {usable} | tried {tried}", flush=True)
    (bt.OUT / "FINAL_RULES_REPORT.md").write_text("\n".join(L), encoding="utf-8")
    (bt.OUT / "final_rules.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
