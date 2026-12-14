"""NEW h4b-style idea (owner, 3 Dec 2026): take every session breakout, trail the stop and the target. Rules fixed BEFORE the first run; nothing is tuned afterwards. 2015-2022 only. Research only.

Ranges : London 07:00-08:00 and New York 13:30-14:30 UTC. Breakouts until the New York range starts / until 16:00 New York time (the demo's longer hours).
Entry  : the first M5 CLOSE outside the range, once per session and direction; entry at the next candle's open. No range-size or cost filter. Not in the last 30 minutes before the daily rollover.
Stop   : 2 x ATR(14) of M5 from the entry (R = that distance).
Trail  : once the best price is +1R, the stop follows 1R behind it (so it starts at break-even) and never moves back. The target keeps moving ahead, so the trailing stop is the exit.
Exit   : stop, or flat before the daily rollover, or after 96 M5 candles.
Variants: A = as above.  B = A, but the breakout candle must also have volume above 1.5 x its 20-candle average.
Costs  : spread (recorded, or a constant 0.26) plus 0.10 slippage at entry and at the stop. Stop is checked first inside a candle; the trail moves only after a candle closes."""
from datetime import timedelta
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

import compare as C

OUT = C.ROOT / "reports" / "h4b_hours" / "TRAILING_BREAKOUT.md"
SERVER, NY = ZoneInfo("Europe/Athens"), ZoneInfo("America/New_York")
SLIP, ATR_MULT, HOLD = 0.10, 2.0, 96


def prepare(m1):
    d = C.bars(m1, "5min")
    pc = d.close.shift(1)
    d["atr"] = pd.concat([d.high - d.low, (d.high - pc).abs(), (d.low - pc).abs()], axis=1).max(axis=1).ewm(alpha=1 / 14, adjust=False).mean()
    d["vavg"] = d.tick_volume.rolling(20).mean()
    utc = d.time.dt.tz_localize(SERVER, ambiguous="NaT", nonexistent="NaT").dt.tz_convert("UTC")
    d["date"], d["mins"] = utc.dt.date, utc.dt.hour * 60 + utc.dt.minute
    d["ny_min"] = utc.dt.tz_convert(NY).dt.hour * 60 + utc.dt.tz_convert(NY).dt.minute
    return d


def entries(d, volume: bool):
    out = []
    for _, g in d.dropna(subset=["date"]).groupby("date", sort=True):
        for sess, a, b in (("london", 420, 480), ("new_york", 810, 870)):
            rng = g[(g.mins >= a) & (g.mins < b)]
            if not len(rng):
                continue
            hi, lo = rng.high.max(), rng.low.min()
            win = g[(g.mins >= b) & (g.mins < 810)] if sess == "london" else g[(g.mins >= b) & (g.ny_min < 16 * 60) & (g.ny_min >= 9 * 60)]
            if volume:
                win = win[win.tick_volume > 1.5 * win.vavg]
            for side, beyond in ((1, win.close > hi), (-1, win.close < lo)):
                if beyond.any():
                    out.append((int(win.index[beyond.to_numpy().argmax()]), side))
    return sorted(out)


def trade(arr, i, side, spread):
    t, o, h, l, c, atr = arr["time"], arr["open"], arr["high"], arr["low"], arr["close"], arr["atr"]
    j = i + 1
    if j >= len(t) or t[j] - t[i] != np.timedelta64(5, "m"):
        return None
    closes = pd.Timestamp(t[i]) + timedelta(minutes=5)
    if (1440 - (closes.hour * 60 + closes.minute)) % 1440 < 30:
        return None
    risk = ATR_MULT * atr[i]
    fill = o[j] + side * SLIP + (spread[j] if side > 0 else 0.0)
    stop, best, armed = fill - side * risk, fill, False
    for k in range(j, min(j + HOLD, len(t))):
        ex = 0.0 if side > 0 else spread[k]                                   # a SELL closes at the Ask
        worst = (l[k] if side > 0 else h[k]) + ex
        if (worst - stop) * side <= 0:
            gap = (o[k] + ex - stop) * side < 0
            px = (o[k] + ex if gap else stop) - side * SLIP
            return dict(bar=pd.Timestamp(t[i]), pnl=(px - fill) * side, r=(px - fill) * side / risk, locked=armed)
        fav = (h[k] if side > 0 else l[k]) + ex
        best = max(best, fav) if side > 0 else min(best, fav)
        if (best - fill) * side >= risk:
            new = best - side * risk
            if (new - stop) * side > 0:
                stop, armed = new, True
        end = pd.Timestamp(t[k]) + timedelta(minutes=5)
        rollover = (1440 - (end.hour * 60 + end.minute)) % 1440 <= 5 or (k + 1 < len(t) and t[k + 1] - t[k] >= np.timedelta64(60, "m"))
        if rollover or k == min(j + HOLD, len(t)) - 1:
            px = c[k] + ex
            return dict(bar=pd.Timestamp(t[i]), pnl=(px - fill) * side, r=(px - fill) * side / risk, locked=armed)
    return None


def main():
    m1 = C.learn.load()
    m1 = m1[m1.time >= "2014-10-01"]
    d = prepare(m1)
    L = ["# Every session breakout with trailing stop and target, 2015-2022, 0.01 lot", "", __doc__.split("Costs")[0].strip(), ""]
    variants = [("A: every breakout", entries(d, False)), ("B: breakout with volume", entries(d, True))]
    base = {k: d[k].to_numpy() for k in ("time", "open", "high", "low", "close", "atr")}
    for title, spread in (("Recorded historical spread", d.spread.to_numpy() * 0.01), ("Constant 0.26 spread", np.full(len(d), 0.26))):
        L += [f"## {title}", "", "| rules | trades | trades a day | win % | net $ | avg $ | avg R | profit factor | years positive |", "|---|---|---|---|---|---|---|---|---|"]
        for name, e in variants:
            rows = [r for r in (trade(base, i, s, spread) for i, s in e) if r and r["bar"] >= pd.Timestamp("2015-01-01")]
            t = pd.DataFrame(rows)
            s = C.stats(t)
            days = d[d.time >= "2015-01-01"].time.dt.date.nunique()
            L.append(f"| {name} | {s['n']} | {s['n'] / days:.1f} | {s['win']:.1f} | {s['net']:+.0f} | {s['avg']:+.3f} | {s['r']:+.3f} | {s['pf']:.2f} | {s['pos']} of {len(s['years'])} |")
        zero = [r for r in (trade(base, i, s, np.zeros(len(d))) for i, s in variants[0][1]) if r and r["bar"] >= pd.Timestamp("2015-01-01")]
        L.append("")
    z = C.stats(pd.DataFrame(zero))
    L.append(f"Variant A with no spread (slippage only): {z['n']} trades, net {z['net']:+.0f} $, average {z['avg']:+.3f} $, years positive {z['pos']} of {len(z['years'])}.")
    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
