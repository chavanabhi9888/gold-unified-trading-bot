"""PLAN.md addendum. Research only, 2015-2022."""
import numpy as np
import pandas as pd

from run import ROOT, SPREAD, candles, load, rules


def run(m1, tf_bars, minutes, scale, cost):
    cross = rules.averages(tf_bars, 20, 50)[2]
    atr = rules.atr14(tf_bars).to_numpy()
    closes = (tf_bars.time + pd.Timedelta(minutes=minutes)).to_numpy()
    t1 = m1.time.to_numpy()
    o, h, l, c = (m1[k].to_numpy() for k in ("open", "high", "low", "close"))
    idx = np.flatnonzero(cross)
    rows = []
    for i, nxt in zip(idx[:-1], idx[1:]):
        at = pd.Timestamp(closes[i])
        minute = at.hour * 60 + at.minute
        if at < pd.Timestamp("2015-01-01") or not 0 < minute < rules.LATE_MINUTE or i < 500:
            continue
        j, end = int(np.searchsorted(t1, closes[i])), int(np.searchsorted(t1, closes[nxt])) - 1     # last minute of the opposite cross candle
        if j >= len(t1) or end <= j or t1[j] - closes[i] > np.timedelta64(2, "m"):
            continue
        s, u = int(cross[i]), scale[j - 1]
        spread = SPREAD * u if cost else 0.0
        entry = o[j] + (spread if s > 0 else 0.0)
        add = 0.0 if s > 0 else spread
        stop = entry - s * 3.0 * atr[i]
        hit = np.flatnonzero(s * ((l if s > 0 else h)[j:end + 1] + add - stop) <= 0)
        if len(hit):
            k = j + int(hit[0])
            price = (min if s > 0 else max)(o[k] + add, stop)
        else:
            k, price = end, c[end] + add
        rows.append((closes[i], s * (price - entry) / u, 3.0 * atr[i] / u, (t1[k] - t1[j]) / np.timedelta64(1, "h"), bool(len(hit))))
    return pd.DataFrame(rows, columns=["time", "usd", "risk", "hours", "stopped"])


def main():
    m1 = load()
    m5 = candles(m1, "5min")
    scale5 = (rules.atr14(m5).rolling(288, min_periods=50).median() / 5.11).to_numpy()
    pos = np.searchsorted((m5.time + pd.Timedelta(minutes=5)).to_numpy(), (m1.time + pd.Timedelta(minutes=1)).to_numpy(), side="right") - 1
    scale = np.nan_to_num(scale5[np.clip(pos, 0, None)], nan=1.0)
    lines = ["", "# Carry to the opposite cross", "",
             "| timeframe | cost | trades | win % | avg win $ | avg loss $ | $ per trade | total $ | without 10 best $ | profit factor | 2015-19 | 2020-22 | years positive | stopped % | middle hours | average stop $ |", "|" + "---|" * 16]
    for tf, minutes in (("M15", 15), ("M5", 5)):
        for cost in (False, True):
            x = run(m1, candles(m1, f"{minutes}min"), minutes, scale, cost)
            new, year = x.time >= "2020-01-01", x.groupby(x.time.dt.year).usd.sum()
            win, loss = x.usd[x.usd > 0], x.usd[x.usd <= 0]
            lines.append(f"| {tf} | {'today' if cost else 'none'} | {len(x)} | {100 * len(win) / len(x):.0f} | {win.mean():+.2f} | {loss.mean():+.2f} | {x.usd.mean():+.3f} | {x.usd.sum():+.0f} | {x.usd.sum() - x.usd.nlargest(10).sum():+.0f} | "
                         f"{win.sum() / -loss.sum():.2f} | {x.usd[~new].mean():+.3f} | {x.usd[new].mean():+.3f} | {(year > 0).sum()}/{len(year)} | {100 * x.stopped.mean():.0f} | {x.hours.median():.1f} | {x.risk.mean():.1f} |")
            print(lines[-1], flush=True)
    with open(ROOT / "reports" / "ma_m15" / "REPORT.md", "a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
