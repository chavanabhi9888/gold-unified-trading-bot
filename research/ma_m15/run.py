"""PLAN.md. Research only, 2015-2022."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research" / "ma_learn_m1"))
from learn import load  # noqa: E402
from ma_demo import rules, sr  # noqa: E402

NAMES = ("BUFFER", "MIN_TARGET", "MIN_STOP", "M5_LOCK_START", "M5_LOCK_MIN", "M5_TRAIL")
BASE = {n: getattr(sr, n) for n in NAMES}
SPREAD = 0.26


def candles(d, rule):
    return d.set_index("time").resample(rule, label="left", closed="left").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna().reset_index()


def run(m1, m5, tf, minutes, scale, cost):
    bars = candles(m1, f"{minutes}min") if minutes != 5 else m5
    cross = rules.averages(bars, 20, 50)[2]
    atr = rules.atr14(bars).to_numpy()
    closes = (bars.time + pd.Timedelta(minutes=minutes)).to_numpy()
    t1 = m1.time.to_numpy()
    o, h, l, c = (m1[k].to_numpy() for k in ("open", "high", "low", "close"))
    t5 = m5.time.to_numpy()
    idx = np.flatnonzero(cross)
    opposite = dict(zip(idx[:-1], idx[1:]))                                            # crosses alternate: the next one is the opposite one
    rows, free = [], np.datetime64("2015-01-01")
    for i in idx[:-1]:
        at = pd.Timestamp(closes[i])
        minute = at.hour * 60 + at.minute
        if closes[i] < free or not 0 < minute < rules.LATE_MINUTE or i < 500:
            continue
        j = int(np.searchsorted(t1, closes[i]))
        if j >= len(t1) or t1[j] - closes[i] > np.timedelta64(2, "m"):
            continue
        s = int(cross[i])
        u = scale[j - 1]
        for n in NAMES:
            setattr(sr, n, BASE[n] * u)
        spread = SPREAD * u if cost else 0.0
        k5 = int(np.searchsorted(t5, closes[i]))
        recent = m5.iloc[max(0, k5 - 1500):k5]
        bid = float(c[j - 1])
        support, resistance = sr.nearest(*sr.levels(recent, closes[i]), bid)
        p = sr.plan(s, bid, spread, support, resistance, float(atr[i]))
        if not p["ok"]:
            continue
        entry = o[j] + (spread if s > 0 else 0.0)
        add = 0.0 if s > 0 else spread
        stop, target, risk = p["sl"], p["tp"], p["risk"]
        best, gap = None, None
        out_at = closes[opposite[i]]
        k = j
        while True:
            worst, fav, opened, close = (l[k] if s > 0 else h[k]) + add, (h[k] if s > 0 else l[k]) + add, o[k] + add, c[k] + add
            if s * (worst - stop) <= 0:
                price = opened if s * (opened - stop) < 0 else stop
                break
            if s * (fav - target) >= 0:
                price = target
                break
            if t1[k] + np.timedelta64(1, "m") >= out_at or k + 1 >= len(t1):
                price = close
                break
            best = fav if best is None else (max if s > 0 else min)(best, fav)
            new = sr.lock_stop_r(s, entry, best, stop, risk)
            if new is not None:
                if s * (close - new) <= 0:
                    price = close
                    break
                stop = new
            wider = sr.m5_tp_extension(s, target, close, risk, gap)
            if wider is not None:
                target = wider
            gap = s * (target - close)
            k += 1
        free = t1[k]
        rows.append((closes[i], s * (price - entry) / u, risk / u, (t1[k] - t1[j]) / np.timedelta64(1, "h")))
    return pd.DataFrame(rows, columns=["time", "usd", "risk", "hours"])


def main():
    m1 = load()
    m5 = candles(m1, "5min")
    typical = rules.atr14(m5).rolling(288, min_periods=50).median()
    scale5 = (typical / float(sys.argv[1])).to_numpy()
    done = (m5.time + pd.Timedelta(minutes=5)).to_numpy()
    pos = np.searchsorted(done, (m1.time + pd.Timedelta(minutes=1)).to_numpy(), side="right") - 1
    scale = np.nan_to_num(scale5[np.clip(pos, 0, None)], nan=1.0)
    lines = ["# MA 5m rules on M15, 2015-2022", "", f"Dollars at today's size (typical M5 ATR now ${float(sys.argv[1]):.2f}).", "",
             "| timeframe | cost | trades | per day | win % | $ per trade | total $ | profit factor | 2015-19 | 2020-22 | years positive | average stop $ | average hours |", "|" + "---|" * 13]
    for tf, minutes in (("M5", 5), ("M15", 15)):
        for cost in (False, True):
            x = run(m1, m5, tf, minutes, scale, cost)
            new, year = x.time >= "2020-01-01", x.groupby(x.time.dt.year).usd.sum()
            lines.append(f"| {tf} | {'today' if cost else 'none'} | {len(x)} | {len(x) / x.time.dt.date.nunique():.1f} | {100 * (x.usd > 0).mean():.0f} | {x.usd.mean():+.3f} | {x.usd.sum():+.0f} | "
                         f"{x.usd[x.usd > 0].sum() / -x.usd[x.usd <= 0].sum():.2f} | {x.usd[~new].mean():+.3f} | {x.usd[new].mean():+.3f} | {(year > 0).sum()}/{len(year)} | {x.risk.mean():.1f} | {x.hours.mean():.1f} |")
            print(lines[-1], flush=True)
    (ROOT / "reports" / "ma_m15" / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
