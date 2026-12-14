"""Step 1 for the tick-compression idea: are the Standard and Ultra Low tick feeds comparable, and what do DEVELOPMENT features look like?
NO TRADE OUTCOME IS COMPUTED ANYWHERE IN THIS FILE: nothing looks at what price does after a break. Reads saved ticks only (no MT5). Writes reports/tick_compression_scalp/.
Tick times are broker server time (Europe/Athens). Development = Standard ticks, Nov 2023 to Jul 2025."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
STD, ULTRA = ROOT / "work" / "vwap_mr_ticks", ROOT / "work" / "m15m5m1_ticks"
OUT = ROOT / "reports" / "tick_compression_scalp"
DEV_END = "2025-08"                                   # months before this are development
OVERLAP = ("2025-09", "2026-11")                      # whole months present in both feeds


def load(folder, month):
    p = np.load(folder / f"{month}.npz")
    return p["ms"], p["bid"].astype(np.int64), p["ask"].astype(np.int64)          # prices in cents


def utc_hour(ms):
    t = pd.DatetimeIndex(ms.astype("datetime64[ms]")).tz_localize("Europe/Athens", ambiguous="NaT", nonexistent="NaT").tz_convert("UTC")
    return t.hour.to_numpy(), t


def weighted_quantile(values, weights, q):
    o = np.argsort(values, kind="stable")
    c = np.cumsum(weights[o]) / weights.sum()
    return values[o][np.minimum(np.searchsorted(c, q), len(values) - 1)]


def month_profile(folder, month):
    """Quote statistics of one month, by 10-second bucket."""
    ms, bid, ask = load(folder, month)
    spread = ask - bid
    mid2 = bid + ask                                    # twice the mid, exact integers
    step = np.sign(np.diff(mid2, prepend=mid2[0]))
    gap = np.diff(ms, prepend=ms[0])
    step[gap > 60000] = 0
    hold = np.clip(np.diff(ms, append=ms[-1]), 0, 60000).astype(float)             # how long each quote stood
    bucket = ms // 10000
    starts = np.flatnonzero(np.r_[True, np.diff(bucket) != 0])
    n = np.diff(np.r_[starts, len(ms)])
    up = np.add.reduceat((step > 0).astype(np.int64), starts)
    down = np.add.reduceat((step < 0).astype(np.int64), starts)
    frame = pd.DataFrame(dict(bucket=bucket[starts], quotes=n, up=up, down=down, mid=mid2[starts] / 200.0))
    hour, _ = utc_hour(ms)
    return dict(ms=ms, spread=spread, hold=hold, hour=hour, mid_changed=float((step != 0).mean()), frame=frame)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    months_std = sorted(f.stem for f in STD.glob("*.npz"))
    L = ["# Feed check and development features (no trade outcome computed)", ""]

    # ---------------------------------------------------------------- 1. same period, two feeds
    rows, hour_rows, joined = [], [], []
    spread_pool = {"Standard": ([], [], []), "Ultra Low": ([], [], [])}
    for month in [m for m in months_std if OVERLAP[0] <= m <= OVERLAP[1]]:
        a, b = month_profile(STD, month), month_profile(ULTRA, month)
        for name, x in (("Standard", a), ("Ultra Low", b)):
            spread_pool[name][0].append(x["spread"]); spread_pool[name][1].append(x["hold"]); spread_pool[name][2].append(x["hour"])
        days_a, days_b = len(np.unique(a["ms"] // 86400000)), len(np.unique(b["ms"] // 86400000))
        j = a["frame"].merge(b["frame"], on="bucket", suffixes=("_s", "_u"))
        same_time = np.isin(a["ms"][::50], b["ms"]).mean()
        ia, ib = (j.up_s - j.down_s) / j.quotes_s, (j.up_u - j.down_u) / j.quotes_u
        busy = (j.quotes_s >= j.quotes_s.quantile(0.9))
        rows.append(dict(month=month, quotes_per_day_std=len(a["ms"]) // days_a, quotes_per_day_ultra=len(b["ms"]) // days_b, same_timestamp_pct=round(100 * same_time, 1),
                         count_corr_10s=round(float(j.quotes_s.corr(j.quotes_u)), 4), count_ratio_ultra_to_std=round(float(j.quotes_u.sum() / j.quotes_s.sum()), 3),
                         imbalance_corr_10s=round(float(ia.corr(ib)), 3), imbalance_corr_busy_10s=round(float(ia[busy].corr(ib[busy])), 3),
                         same_sign_busy_pct=round(100 * float((np.sign(ia[busy]) == np.sign(ib[busy])).mean()), 1), mid_diff_median=round(float((j.mid_u - j.mid_s).median()), 3),
                         mid_diff_p99_abs=round(float((j.mid_u - j.mid_s).abs().quantile(0.99)), 3), mid_changed_pct_std=round(100 * a["mid_changed"], 1), mid_changed_pct_ultra=round(100 * b["mid_changed"], 1)))
    over = pd.DataFrame(rows)
    over.to_csv(OUT / "feed_overlap_by_month.csv", index=False)
    L += ["## 1. Standard against Ultra Low, same months", "", over.to_markdown(index=False), ""]
    spread_table = []
    for name, (s, w, h) in spread_pool.items():
        s, w, h = np.concatenate(s) / 100.0, np.concatenate(w), np.concatenate(h)
        row = dict(feed=name, median=weighted_quantile(s, w, 0.5), p90=weighted_quantile(s, w, 0.9), p99=weighted_quantile(s, w, 0.99))
        for lim in (0.30, 0.35):
            row[f"time_at_or_below_{lim:.2f}_pct"] = round(100 * w[s <= lim + 1e-9].sum() / w.sum(), 1)
        spread_table.append(row)
        for hr in range(24):
            k = h == hr
            if k.any():
                hour_rows.append(dict(feed=name, utc_hour=hr, quotes=int(k.sum()), spread_median=weighted_quantile(s[k], w[k], 0.5), spread_p90=weighted_quantile(s[k], w[k], 0.9)))
    L += ["Spread, time-weighted, overlap months:", "", pd.DataFrame(spread_table).to_markdown(index=False), ""]
    pd.DataFrame(hour_rows).to_csv(OUT / "feed_overlap_by_hour.csv", index=False)
    print("\n".join(L), flush=True)

    # ---------------------------------------------------------------- 2. development only: stability, sessions, compression, speed
    D = ["## 2. Development (Standard, Nov 2023 to Jul 2025): stability by month", ""]
    stab, hours, minute_parts, tens = [], [], [], []
    for month in [m for m in months_std if m < DEV_END]:
        x = month_profile(STD, month)
        s, w = x["spread"] / 100.0, x["hold"]
        days = len(np.unique(x["ms"] // 86400000))
        stab.append(dict(month=month, days=days, quotes_per_day=len(x["ms"]) // days, spread_median=weighted_quantile(s, w, 0.5), spread_p90=weighted_quantile(s, w, 0.9),
                         time_spread_le_035_pct=round(100 * w[s <= 0.35 + 1e-9].sum() / w.sum(), 1)))
        for hr in range(24):
            k = x["hour"] == hr
            if k.any():
                hours.append(dict(month=month, utc_hour=hr, quotes=int(k.sum()), days=days, w=float(w[k].sum()), spread_median=weighted_quantile(s[k], w[k], 0.5)))
        ms, bid, ask = load(STD, month)
        minute = ms // 60000
        st = np.flatnonzero(np.r_[True, np.diff(minute) != 0])
        end = np.r_[st[1:], len(ms)] - 1
        minute_parts.append(pd.DataFrame(dict(minute=minute[st], open=bid[st] / 100.0, high=np.maximum.reduceat(bid, st) / 100.0, low=np.minimum.reduceat(bid, st) / 100.0, close=bid[end] / 100.0,
                                              quotes=end - st + 1, spread=(ask[st] - bid[st]) / 100.0)))
        tens.append(x["frame"][["bucket", "quotes", "up", "down"]])
    stab = pd.DataFrame(stab)
    D += [stab.to_markdown(index=False), ""]
    h = pd.DataFrame(hours)
    by_hour = h.groupby("utc_hour").apply(lambda g: pd.Series(dict(quotes_per_second=g.quotes.sum() / (3600 * g.days.sum()), spread_median_typical=np.median(g.spread_median))), include_groups=False).reset_index()
    D += ["## 3. Development: activity and spread by UTC hour", "", by_hour.round(3).to_markdown(index=False), ""]

    m1 = pd.concat(minute_parts, ignore_index=True)
    m1["time"] = pd.to_datetime(m1.minute * 60000, unit="ms")
    utc = pd.DatetimeIndex(m1.time).tz_localize("Europe/Athens", ambiguous="NaT", nonexistent="NaT").tz_convert("UTC")
    m1["utc_hour"] = utc.hour
    hourly = m1.set_index("time").resample("60min").agg({"high": "max", "low": "min", "close": "last"}).dropna()
    pc = hourly.close.shift(1)
    atr = pd.concat([hourly.high - hourly.low, (hourly.high - pc).abs(), (hourly.low - pc).abs()], axis=1).max(axis=1).ewm(alpha=1 / 14, adjust=False).mean()
    atr_known = pd.Series(atr.to_numpy(), index=atr.index + pd.Timedelta(hours=1))                      # usable from the hour's close
    m1["atr_h1"] = atr_known.reindex(m1.time, method="ffill").to_numpy()
    liquid = m1.utc_hour.between(7, 16)
    comp = []
    for n in (5, 10, 15):
        contiguous = (m1.minute - m1.minute.shift(n - 1)) == n - 1
        height = m1.high.rolling(n).max() - m1.low.rolling(n).min()
        ratio = height / m1.atr_h1
        k = contiguous & liquid & m1.atr_h1.notna()
        for q in (0.05, 0.10, 0.20):
            cut = float(ratio[k].quantile(q))
            tight = k & (ratio <= cut)
            # planned loss for a stop just beyond the far side: box height + $0.01 + entry spread + two slippages of $0.10
            planned = height[tight] + 0.01 + 0.26 + 0.20
            planned_std = height[tight] + 0.01 + m1.spread[tight] + 0.20
            comp.append(dict(N_minutes=n, quantile=q, ratio_cut=round(cut, 4), median_box_usd=round(float(height[tight].median()), 2), p90_box_usd=round(float(height[tight].quantile(0.9)), 2),
                             stop_fits_400_ultra_pct=round(100 * float((planned <= 4.0).mean()), 1), stop_fits_300_ultra_pct=round(100 * float((planned <= 3.0).mean()), 1),
                             stop_fits_400_std_pct=round(100 * float((planned_std <= 4.0).mean()), 1)))
    comp = pd.DataFrame(comp)
    D += ["## 4. Development: how tight is 'compressed' (07:00-16:59 UTC, range of N one-minute candles / last finished H1 ATR14)", "", comp.to_markdown(index=False), ""]

    ten = pd.concat(tens, ignore_index=True).set_index("bucket")
    full = ten.reindex(np.arange(ten.index.min(), ten.index.max() + 1))
    open_market = full.quotes.notna()
    full = full.fillna(0)
    base = full.quotes.where(open_market).rolling(180, min_periods=90).median().shift(1)               # the 30 minutes before, this bucket excluded
    rel = (full.quotes / base).where(open_market & (base > 0))
    imb = ((full.up - full.down) / full.quotes.where(full.quotes > 0)).abs()
    t = pd.DatetimeIndex((full.index.to_numpy() * 10000).astype("datetime64[ms]")).tz_localize("Europe/Athens", ambiguous="NaT", nonexistent="NaT").tz_convert("UTC")
    k = pd.Series(t.hour, index=full.index).between(7, 16) & rel.notna()
    speed = pd.DataFrame(dict(percentile=[50, 75, 90, 95, 99], quotes_in_10s=[full.quotes[k].quantile(q / 100) for q in (50, 75, 90, 95, 99)],
                              speed_vs_prior_30min=[rel[k].quantile(q / 100) for q in (50, 75, 90, 95, 99)], abs_direction_imbalance=[imb[k & (full.quotes >= 10)].quantile(q / 100) for q in (50, 75, 90, 95, 99)]))
    D += ["## 5. Development: 10-second quote speed and direction imbalance (07:00-16:59 UTC)", "", speed.round(3).to_markdown(index=False), ""]
    print("\n".join(D), flush=True)
    (OUT / "FEED_CHECK.md").write_text("\n".join(L + D), encoding="utf-8")


if __name__ == "__main__":
    main()
