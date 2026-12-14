"""The demo's CURRENT h4b rules (trailing breakout, longer hours) on BTCUSD, 2018-2026 (owner's request, 4 Dec 2026). One run, nothing tuned. Research only: no order, no bot change.

Signals : the live adapter's own function (adapters/h4b_trail_live_adapter.candidates): first M5 close outside the London 07-08 / New York 13:30-14:30 UTC range, once per session and direction.
Entry   : next candle's open. Stop 2 x ATR(14) M5 from the fill (R). Target 3R.
Trail   : after a candle closes with the best price at +1R or more, stop = 1R behind the best (never back), target = at least 2R ahead of the best.
Exit    : stop, target, flat before server midnight, or after 96 candles. No new entry in the last 30 minutes before server midnight. Weekdays (as on gold); weekends shown separately.
Costs   : Base = recorded spread. Stress = recorded spread + 0.02% slippage on entry and stop. Gross = no cost. Stop is checked before the target inside a candle. 0.01 lot = 0.01 BTC."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "adapters"))
import h4b_trail_live_adapter as H  # noqa: E402

OUT = ROOT / "reports" / "btc" / "H4B.md"
LOTS, START, STEP = 0.01, pd.Timestamp("2018-01-01"), np.timedelta64(5, "m")


def signals(d):
    """Month by month (with 5 days before it for the ATR) through the live function, so the entry rules are exactly the bot's."""
    out = []
    for month in pd.period_range(START, d.time.iat[-1], freq="M"):
        part = d[(d.time >= month.start_time - pd.Timedelta(days=5)) & (d.time <= month.end_time)].reset_index(drop=True)
        inside = int((part.time >= month.start_time).sum())
        if inside:
            out += [c for c in H.candidates(part, lookback=inside) if pd.Timestamp(c["bar_time"]) >= month.start_time]
    return out


def trade(a, i, side, risk, cost, slip_frac):
    t, o, h, l, c, sp = a["time"], a["open"], a["high"], a["low"], a["close"], a["spread"] * cost
    j = i + 1
    if j >= len(t) or t[j] - t[i] != STEP:
        return None
    closes = pd.Timestamp(t[i]) + pd.Timedelta(minutes=5)
    if (1440 - (closes.hour * 60 + closes.minute)) % 1440 < 30:
        return None
    slip = slip_frac * o[j]
    fill = o[j] + side * slip + (sp[j] if side > 0 else 0.0)
    stop, target, best = fill - side * risk, fill + side * 3 * risk, fill
    last = min(j + 96, len(t)) - 1
    for k in range(j, last + 1):
        ex = 0.0 if side > 0 else sp[k]                                       # a SELL closes at the Ask
        worst, fav, opened = (l[k] if side > 0 else h[k]) + ex, (h[k] if side > 0 else l[k]) + ex, o[k] + ex
        px = rule = None
        if (worst - stop) * side <= 0:
            px, rule = (opened if (opened - stop) * side < 0 else stop) - side * slip, "stop" if (stop - fill) * side < 0 else "trail"
        elif (fav - target) * side >= 0:
            px, rule = target, "target"
        else:
            best = max(best, fav) if side > 0 else min(best, fav)
            if (best - fill) * side >= risk:
                stop = max(stop, best - risk) if side > 0 else min(stop, best + risk)
                target = max(target, best + 2 * risk) if side > 0 else min(target, best - 2 * risk)
            end = pd.Timestamp(t[k]) + pd.Timedelta(minutes=5)
            if end.hour == 0 and end.minute == 0 or k == last or (k + 1 < len(t) and t[k + 1] - t[k] >= np.timedelta64(60, "m")):
                px, rule = c[k] + ex, "time"
        if px is not None:
            pnl = (px - fill) * side
            return dict(time=pd.Timestamp(t[i]), side=side, risk=risk, usd=pnl * LOTS, r=pnl / risk, rule=rule, spread_ratio=a["spread"][j] / risk)
    return None


def row(name, t):
    if not len(t):
        return f"| {name} | 0 | | | | | | |"
    win, loss = t.usd[t.usd > 0].sum(), -t.usd[t.usd < 0].sum()
    eq = t.sort_values("time").usd.cumsum()
    return (f"| {name} | {len(t)} | {100 * (t.usd > 0).mean():.0f} | {t.usd.sum():+.0f} | {t.r.mean():+.3f} | {t.r.sum():+.0f} | {win / loss if loss else 0:.2f} | {(eq - eq.cummax().clip(lower=0)).min():.0f} |")


HEAD = "| | trades | win % | net $ | average R | total R | profit factor | worst fall $ |\n|---|---|---|---|---|---|---|---|"


def main():
    d = pd.read_parquet(ROOT / "data" / "btc" / "BTCUSD_M5.parquet")
    d = d[d.time >= START - pd.Timedelta(days=10)].reset_index(drop=True)
    sig = signals(d)
    index = {t: i for i, t in enumerate(d.time)}
    a = {k: d[k].to_numpy() for k in ("time", "open", "high", "low", "close")}
    a["spread"] = d.spread.to_numpy() * 0.01
    runs = {}
    for name, cost, slip in (("Base", 1.0, 0.0), ("Stress", 1.0, 0.0002), ("Gross", 0.0, 0.0)):
        rows = []
        for s in sig:
            r = trade(a, index[pd.Timestamp(s["bar_time"])], s["side"], s["sl_dist"], cost, slip)
            if r:
                rows.append(dict(r, session=s["session"]))
        t = pd.DataFrame(rows)
        runs[name] = (t[t.time.dt.day_of_week < 5], t[t.time.dt.day_of_week >= 5])
    base, weekend = runs["Base"]
    L = ["# h4b (current demo rules) on BTCUSD", "", __doc__, "", f"Data {START.date()} to {d.time.iat[-1].date()}.", "", "## Weekdays", "", HEAD]
    L += [row(n, runs[n][0]) for n in ("Base", "Stress", "Gross")]
    L += ["", "## Weekdays by year (Base)", "", HEAD] + [row(str(y), g) for y, g in base.groupby(base.time.dt.year)]
    L += ["", "## Split (Base, weekdays)", "", HEAD, row("BUY", base[base.side > 0]), row("SELL", base[base.side < 0]), row("London", base[base.session == "london"]), row("New York", base[base.session == "new_york"])]
    L += ["", "## Weekends (Base)", "", HEAD, row("Saturday + Sunday", weekend)]
    days = base.time.dt.date.nunique()
    L += ["", f"Trades per signal day: {len(base) / days:.1f}. Exits: " + ", ".join(f"{k} {100 * v:.0f}%" for k, v in base.rule.value_counts(normalize=True).items()) + ".",
          f"Spread as a share of the stop distance: middle value {100 * base.spread_ratio.median():.0f}%; above the BTC bot's 15% safety limit on {100 * (base.spread_ratio > 0.15).mean():.0f}% of trades.",
          f"Middle stop distance in 2026: ${base[base.time.dt.year == 2026].risk.median():.0f} (= ${base[base.time.dt.year == 2026].risk.median() * LOTS:.2f} at 0.01 lot)."]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
    base.to_csv(OUT.with_name("trades_h4b_demo_rules.csv"), index=False)
    print("\n".join(L[L.index("## Weekdays") :]))


if __name__ == "__main__":
    main()
