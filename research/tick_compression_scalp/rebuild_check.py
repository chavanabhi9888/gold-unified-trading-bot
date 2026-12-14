"""Independent rebuild of the TCS trade lists from raw ticks. It does NOT import engine.py or run_backtest.py: candles, ATR, boxes, tick filters, sessions, news, daily limits and exits are written again,
differently (integer mid prices, per-timestamp time-zone conversion, direct window sums). It builds its own full trade list and compares it with the saved one, so missed or extra trades show up too."""
import json
from collections import deque
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import median
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "reports" / "tick_compression_scalp"
TH = json.loads((HERE / "dev_thresholds.json").read_text(encoding="utf-8"))
SRV, LDN, NYC = ZoneInfo("Europe/Athens"), ZoneInfo("Europe/London"), ZoneInfo("America/New_York")


def utc_of(server_ms):
    return datetime(1970, 1, 1) .__add__(timedelta(milliseconds=int(server_ms))).replace(tzinfo=SRV).astimezone(timezone.utc)


def in_session(server_ms):
    u = utc_of(server_ms)
    a, b = u.astimezone(LDN), u.astimezone(NYC)
    return 8 <= a.hour < 11 or 8 <= b.hour < 12


def load_events():
    rows = []
    for f in ("us_news_calendar_base.csv", "us_news_calendar_extension.csv"):
        d = pd.read_csv(ROOT / "data" / "calendar" / f)
        for r in d.itertuples():
            if isinstance(r.datetime_utc, str) and not str(r.verification_status).startswith("UNVERIFIED_INFERRED"):
                rows.append((datetime.fromisoformat(r.datetime_utc).astimezone(timezone.utc), r.event_type))
    out = []
    for when, kind in set(rows):
        if kind in ("NFP", "CPI", "FOMC_STATEMENT", "FOMC_PRESS_CONFERENCE"):
            out.append((when - timedelta(minutes=30), when + timedelta(minutes=TH["news_buffers"]["NFP, CPI, FOMC"]["after_min"])))
        elif kind in ("ISM_MANUFACTURING", "ISM_SERVICES"):
            out.append((when - timedelta(minutes=30), when + timedelta(minutes=TH["news_buffers"]["ISM"]["after_min"])))
    return sorted(out)


EVENTS = load_events()


def in_news(server_ms):
    u = utc_of(server_ms)
    return any(a <= u < b for a, b in EVENTS)


def rebuild(folder, months, first_ms, end_ms, model_spread, cap, tick_filter, slip=0.10):
    parts = [np.load(folder / f"{m}.npz") for m in months]
    ms = np.concatenate([p["ms"] for p in parts])
    bid_c = np.concatenate([p["bid"] for p in parts]).astype(np.int64)
    ask_c = np.concatenate([p["ask"] for p in parts]).astype(np.int64)
    mid2 = bid_c + ask_c                                                               # twice the mid in cents: exact integers

    def quote(j):
        if model_spread is None:
            return bid_c[j] / 100.0, ask_c[j] / 100.0
        m = mid2[j] / 200.0
        return m - model_spread / 2, m + model_spread / 2

    minute = ms // 60000
    g = pd.DataFrame(dict(minute=minute, mid=mid2)).groupby("minute", sort=True).mid.agg(["max", "min", "last"])
    ids = g.index.to_numpy()
    hi, lo, cl = (g[c].to_numpy() / 200.0 for c in ("max", "min", "last"))
    first_tick = np.searchsorted(minute, ids)
    # hourly candles and Wilder ATR by hand
    atr_after = {}
    value, prev_close = None, None
    hour_ids = ids // 60
    for h in np.unique(hour_ids):
        k = np.flatnonzero(hour_ids == h) if False else slice(np.searchsorted(hour_ids, h), np.searchsorted(hour_ids, h, side="right"))
        top, bottom, close = hi[k].max(), lo[k].min(), cl[k][-1]
        tr = top - bottom if prev_close is None else max(top - bottom, abs(top - prev_close), abs(bottom - prev_close))
        value = tr if value is None else value + (tr - value) / 14
        prev_close = close
        atr_after[int(h)] = value
    hours_sorted = np.array(sorted(atr_after))
    bucket = ms // 10000
    counts = np.bincount(bucket - bucket[0])
    base_cache = {}

    def reference(k):
        if k not in base_cache:
            window = counts[max(k - 180, 0):max(k, 0)]
            window = window[window > 0]
            base_cache[k] = float(np.median(window)) if len(window) >= 90 else None
        return base_cache[k]

    def filters_pass(j, side):
        w = j
        while w > 0 and ms[w - 1] > ms[j] - 10000:
            w -= 1
        n = j - w + 1
        ref = reference(int((ms[j] - 10000) // 10000 - bucket[0]))
        if n < TH["min_quotes_10s"] or ref is None or w < 1:
            return False
        signs = np.sign(mid2[w:j + 1] - mid2[w - 1:j])
        return n / ref >= TH["speed_ratio_cut"] and side * int(signs.sum()) / n >= TH["imbalance_cut"]

    trades, free_at, day, day_net = [], 0, None, 0.0
    for i in range(3000, len(ids)):
        armed = (int(ids[i]) + 1) * 60000
        if armed < free_at or armed < first_ms or armed >= end_ms:
            continue
        if ids[i] - ids[i - 9] != 9:
            continue
        pos = np.searchsorted(hours_sorted, ids[i] // 60 + (1 if (ids[i] + 1) % 60 == 0 else 0)) - 1
        # the last hour that had finished when this minute opened
        pos = np.searchsorted(hours_sorted, (ids[i]) // 60) - 1
        if pos < 0:
            continue
        top, bottom = hi[i - 9:i + 1].max(), lo[i - 9:i + 1].min()
        if (top - bottom) / atr_after[int(hours_sorted[pos])] > TH["box_ratio_cut_atr_h1"]:
            continue
        if not in_session(armed):
            continue
        top2, bottom2 = int(round(top * 200)), int(round(bottom * 200))
        a, z = np.searchsorted(ms, armed), np.searchsorted(ms, armed + 300000)
        i0 = None
        for j in range(a, z):
            if mid2[j] > top2 or mid2[j] < bottom2:
                i0 = j
                break
        if i0 is None:
            free_at = armed + 300000
            continue
        side = 1 if mid2[i0] > top2 else -1
        free_at = int(ms[i0]) + 10000
        signal = None
        j = i0
        while j < len(ms) and ms[j] - ms[i0] <= 10000:
            outside = mid2[j] > top2 if side > 0 else mid2[j] < bottom2
            if not tick_filter or (outside and filters_pass(j, side)):
                signal = j
                break
            j += 1
        if signal is None:
            continue
        k = signal
        while k < len(ms) and ms[k] < ms[signal] + 250:
            k += 1
        if k >= len(ms) or ms[k] - ms[signal] > 5000:
            continue
        t = int(ms[k])
        if not in_session(t) or in_news(t):
            continue
        bid, ask = quote(k)
        spread = ask - bid
        if cap and spread > 0.35 + 1e-9:
            continue
        if t // 86400000 != day:
            day, day_net = t // 86400000, 0.0
        if day_net <= -7.50 + 1e-9:
            continue
        fill = ask + slip if side > 0 else bid - slip
        stop = bottom - spread / 2 - 0.01 if side > 0 else top + spread / 2 + 0.01
        if side * ((bid if side > 0 else ask) - stop) <= 1e-9:
            continue
        risk = abs(fill - stop) + slip
        if risk > 4.0 + 1e-9 or day_net - risk < -10.0 - 1e-9:
            continue
        floor_level = fill + side * (-10.0 - day_net + slip)
        level = max(stop, floor_level) if side > 0 else min(stop, floor_level)
        reason_if_hit, armed_be, half = "stop", False, False
        target = fill + side * 3 * risk
        current_minute = t // 60000
        q = k
        result = None
        while q + 1 < len(ms):
            q += 1
            now = int(ms[q])
            b, s_ = quote(q)
            price = b if side > 0 else s_
            if now // 60000 != current_minute:
                current_minute = now // 60000
                if armed_be:
                    pos_m = int(np.searchsorted(ids, current_minute))
                    start_tick = int(first_tick[pos_m - 2])
                    end_tick = int(np.searchsorted(minute, current_minute))
                    rows = [quote(x) for x in range(start_tick, end_tick)]
                    candidate = min(r[0] for r in rows) - 0.01 if side > 0 else max(r[1] for r in rows) + 0.01
                    if (candidate > level + 1e-9) if side > 0 else (candidate < level - 1e-9):
                        level, reason_if_hit = candidate, "trail stop"
            crossed = price <= level + 1e-9 if side > 0 else price >= level - 1e-9
            late = now >= t + 900000
            stale = (not half) and now >= t + 300000
            if crossed:
                result = (reason_if_hit, now, price, slip)
                break
            if not late and not stale and (price >= target - 1e-9 if side > 0 else price <= target + 1e-9):
                result = ("target", now, target, 0.0)
                break
            if late or stale:
                result = ("time limit" if late else "stall", now, price, slip)
                break
            gain = side * (price - fill) - slip
            if gain >= 0.5 * risk - 1e-9:
                half = True
            if not armed_be and gain >= risk - 1e-9:
                armed_be = True
                even = fill + side * slip
                if (even > level + 1e-9) if side > 0 else (even < level - 1e-9):
                    level, reason_if_hit = even, "breakeven stop"
        if result is None:
            continue
        reason, exit_ms, price, out_slip = result
        net = side * (price - side * out_slip - fill)
        day_net += net
        trades.append(dict(entry_ms=t, exit_ms=exit_ms, side=side, stop=stop, r=risk, reason=reason, net=net))
        free_at = exit_ms + 900000
    return pd.DataFrame(trades)


def compare(name, mine, saved):
    key = ["entry_ms", "exit_ms", "side", "reason"]
    both = mine.merge(saved, on=key, how="outer", suffixes=("_rebuild", "_saved"), indicator=True)
    only_mine, only_saved = int((both._merge == "left_only").sum()), int((both._merge == "right_only").sum())
    m = both[both._merge == "both"]
    values = int(((abs(m.net_rebuild - m.net_saved) > 1e-6) | (abs(m.stop_rebuild - m.stop_saved) > 1e-6) | (abs(m.r_rebuild - m.r_saved) > 1e-6)).sum())
    line = f"{name}: saved {len(saved)}, rebuilt {len(mine)}, only in rebuild {only_mine}, only in saved {only_saved}, matched with different values {values}"
    print(line, flush=True)
    if only_mine or only_saved:
        print(both[both._merge != "both"].head(10).to_string())
    return line, only_mine + only_saved + values


def main():
    ms_of = lambda s: int(datetime.fromisoformat(s).replace(tzinfo=timezone.utc).timestamp() * 1000)
    std, ultra = ROOT / "work" / "vwap_mr_ticks", ROOT / "work" / "m15m5m1_ticks"
    val_months = sorted(f.stem for f in ultra.glob("*.npz") if f.stem >= "2025-08")
    dev_months = sorted(f.stem for f in std.glob("*.npz") if f.stem < "2025-08")
    jobs = [("validation main, filtered", ultra, val_months, ms_of("2025-08-18"), ms_of("2026-11-28"), None, True, True, "trades_validation_ultra_filtered.csv"),
            ("validation main, baseline", ultra, val_months, ms_of("2025-08-18"), ms_of("2026-11-28"), None, True, False, "trades_validation_ultra_baseline.csv"),
            ("development main, filtered", std, dev_months, 0, ms_of("2025-08-01"), 0.26, True, True, "trades_dev_main_filtered.csv"),
            ("development main, baseline", std, dev_months, 0, ms_of("2025-08-01"), 0.26, True, False, "trades_dev_main_baseline.csv")]
    lines, bad = [], 0
    for name, folder, months, first, end, model, cap, flt, saved_file in jobs:
        saved = pd.read_csv(OUT / saved_file)
        start = first or int(np.load(folder / f"{months[0]}.npz")["ms"][0])
        mine = rebuild(folder, months, start, end, model, cap, flt)
        line, n = compare(name, mine, saved)
        lines.append(line)
        bad += n
    (OUT / "REBUILD_CHECK.md").write_text("# Independent rebuild (rebuild_check.py, no engine code)\n\n" + "\n".join(f"- {x}" for x in lines) + f"\n\n**Total discrepancies: {bad}**\n", encoding="utf-8")
    print("TOTAL DISCREPANCIES:", bad)


if __name__ == "__main__":
    main()
