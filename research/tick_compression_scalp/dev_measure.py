"""Step 2: freeze thresholds from DEVELOPMENT feature distributions and count how often the proposed setup would signal.
Loads only Standard tick months before 2025-08. NO PRICE AFTER A SIGNAL IS EVER READ: the only values taken at or after a signal are the entry quote's time and spread.
Definitions are those proposed in PLAN.md. Writes reports/tick_compression_scalp/DEV_MEASURE.md and research/tick_compression_scalp/dev_thresholds.json."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
STD = ROOT / "work" / "vwap_mr_ticks"
OUT = ROOT / "reports" / "tick_compression_scalp"
DEV_END = "2025-08"
N_BOX, ARM_MIN, WINDOW_MS, BASE_BUCKETS, CONFIRM_MS, COOLDOWN_MIN = 10, 5, 10_000, 180, 10_000, 15
Q_BOX, Q_SPEED, Q_IMB, MIN_QUOTES = 0.10, 0.90, 0.90, 10
STOP_CAP, SLIP, MODEL_SPREAD = 4.00, 0.10, 0.26


def server_to(ms, zone):
    t = pd.DatetimeIndex(ms.astype("datetime64[ms]")).tz_localize("Europe/Athens", ambiguous="NaT", nonexistent="NaT")
    return t.tz_convert(zone)


def in_session(times_ms):
    """London 08:00-11:00 London time, or New York 08:00-12:00 New York time."""
    lo, ny = server_to(times_ms, "Europe/London"), server_to(times_ms, "America/New_York")
    a = lo.hour * 60 + lo.minute
    b = ny.hour * 60 + ny.minute
    return np.asarray(((a >= 480) & (a < 660)) | ((b >= 480) & (b < 720)))


def news_events():
    cal = ROOT / "data" / "calendar"
    d = pd.concat([pd.read_csv(cal / f) for f in ("us_news_calendar_base.csv", "us_news_calendar_extension.csv")])
    d = d[d.datetime_utc.notna() & ~d.verification_status.astype(str).str.startswith("UNVERIFIED_INFERRED")]
    d["utc"] = pd.to_datetime(d.datetime_utc, utc=True)
    return d.drop_duplicates(["utc", "event_type"])


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    months = [f.stem for f in sorted(STD.glob("*.npz")) if f.stem < DEV_END]
    parts_m1, parts_b = [], []
    for month in months:
        p = np.load(STD / f"{month}.npz")
        ms, mid = p["ms"], (p["bid"].astype(np.int64) + p["ask"]) / 200.0
        minute = ms // 60000
        st = np.flatnonzero(np.r_[True, np.diff(minute) != 0])
        end = np.r_[st[1:], len(ms)] - 1
        parts_m1.append(pd.DataFrame(dict(minute=minute[st], high=np.maximum.reduceat(mid, st), low=np.minimum.reduceat(mid, st), close=mid[end], quotes=end - st + 1)))
        step = np.sign(np.diff(mid, prepend=mid[0]))
        bucket = ms // WINDOW_MS
        s = np.flatnonzero(np.r_[True, np.diff(bucket) != 0])
        parts_b.append(pd.DataFrame(dict(bucket=bucket[s], quotes=np.diff(np.r_[s, len(ms)]), net=np.add.reduceat(step, s))))
    m1 = pd.concat(parts_m1, ignore_index=True)
    m1["ms"] = m1.minute * 60000
    hourly = m1.set_index(pd.to_datetime(m1.ms, unit="ms")).resample("60min").agg({"high": "max", "low": "min", "close": "last"}).dropna()
    pc = hourly.close.shift(1)
    atr = pd.concat([hourly.high - hourly.low, (hourly.high - pc).abs(), (hourly.low - pc).abs()], axis=1).max(axis=1).ewm(alpha=1 / 14, adjust=False).mean()
    atr_known = pd.Series(atr.to_numpy(), index=atr.index + pd.Timedelta(hours=1))
    m1["atr_h1"] = atr_known.reindex(pd.to_datetime(m1.ms, unit="ms"), method="ffill").to_numpy()
    m1["height"] = m1.high.rolling(N_BOX).max() - m1.low.rolling(N_BOX).min()
    contiguous = (m1.minute - m1.minute.shift(N_BOX - 1)) == N_BOX - 1
    m1["session"] = in_session(m1.ms.to_numpy() + 60000)                                  # judged at the minute's close
    usable = contiguous & m1.session & m1.atr_h1.notna() & (m1.index >= 3000)
    ratio = m1.height / m1.atr_h1
    box_cut = float(ratio[usable].quantile(Q_BOX))

    b = pd.concat(parts_b, ignore_index=True).set_index("bucket")
    full = b.reindex(np.arange(b.index.min(), b.index.max() + 1))
    base = full.quotes.rolling(BASE_BUCKETS, min_periods=BASE_BUCKETS // 2).median().shift(1)
    rel = full.quotes / base
    imb = (full.net / full.quotes).abs()
    k = pd.Series(in_session(full.index.to_numpy() * WINDOW_MS), index=full.index) & rel.notna()
    speed_cut = float(rel[k].quantile(Q_SPEED))
    imb_cut = float(imb[k & (full.quotes >= MIN_QUOTES)].quantile(Q_IMB))

    # ------------------------------------------------------------ news: how long is volatility raised after an event (development events only)
    events = news_events()
    first, last = m1.ms.iloc[0], m1.ms.iloc[-1]
    rng = pd.Series((m1.high - m1.low).to_numpy(), index=pd.to_datetime(m1.ms, unit="ms"))
    utc = server_to(m1.ms.to_numpy(), "UTC")
    by_utc = pd.Series((m1.high - m1.low).to_numpy(), index=utc)
    by_utc = by_utc[by_utc.index.notna()]
    event_days = {t.date() for t in events.utc}
    buffers, news_rows = {}, []
    et = by_utc.index.tz_convert("America/New_York")
    clock = pd.DataFrame(dict(v=by_utc.to_numpy(), day=by_utc.index.date, minute=et.hour * 60 + et.minute))
    quiet = clock[~clock.day.isin(event_days)].groupby("minute").v.median()                  # same New York clock minute, days without a listed event
    for name, types in (("NFP, CPI, FOMC", ("NFP", "CPI", "FOMC_STATEMENT", "FOMC_PRESS_CONFERENCE")), ("ISM", ("ISM_MANUFACTURING", "ISM_SERVICES"))):
        use = events[events.event_type.isin(types)]
        table = []
        for t in use.utc:
            if not (first + 4 * 3600000 < t.tz_convert("Europe/Athens").tz_localize(None).value // 10**6 < last - 4 * 3600000):
                continue
            row = {}
            for off in range(-60, 121):
                when = t + pd.Timedelta(minutes=off)
                if when in by_utc.index:
                    e = when.tz_convert("America/New_York")
                    base_v = quiet.get(e.hour * 60 + e.minute, np.nan)
                    row[off] = by_utc.loc[when] / base_v if base_v > 0 else np.nan
            table.append(row)
        profile = pd.DataFrame(table).median()
        smooth = profile.rolling(5, center=True, min_periods=1).median()
        after = 0
        while after < 120 and smooth.get(after, 0) >= 1.5:
            after += 1
        buffers[name] = dict(events=len(table), before_min=30, after_min=max(after, 30), measured_after_min=after)
        for off in (-30, -15, -5, 0, 5, 15, 30, 45, 60, 90, 120):
            news_rows.append(dict(group=name, minutes_from_event=off, range_vs_quiet_days=round(float(smooth.get(off, np.nan)), 2)))

    # ------------------------------------------------------------ count signals (no price after the signal is used)
    blocks = []
    for name, types in (("NFP, CPI, FOMC", ("NFP", "CPI", "FOMC_STATEMENT", "FOMC_PRESS_CONFERENCE")), ("ISM", ("ISM_MANUFACTURING", "ISM_SERVICES"))):
        for t in events[events.event_type.isin(types)].utc:
            s = t.tz_convert("Europe/Athens").tz_localize(None).value // 10**6
            blocks.append((s - buffers[name]["before_min"] * 60000, s + buffers[name]["after_min"] * 60000))
    m1["compressed"] = usable.to_numpy() & (ratio <= box_cut).to_numpy()
    base_at = base                                                                          # base_at[bucket] uses buckets before it
    signals, boxes, breaks, seen = [], 0, 0, set()
    cand = m1[m1.compressed]
    loaded, ticks, free_at = None, None, 0
    for r in cand.itertuples():
        armed_from = r.ms + 60000
        if armed_from < free_at:
            continue
        month = str(np.datetime64(int(armed_from), "ms").astype("datetime64[M]"))
        if month >= DEV_END:
            break
        if month != loaded:
            p = np.load(STD / f"{month}.npz")
            ms, bid, ask = p["ms"], p["bid"] / 100.0, p["ask"] / 100.0
            mid = (bid + ask) / 2
            step = np.sign(np.diff(mid, prepend=mid[0]))
            loaded, ticks = month, (ms, bid, ask, mid, np.r_[0.0, step.cumsum()])
        ms, bid, ask, mid, cum = ticks
        boxes += 1
        hi, lo = float(m1.high.iloc[r.Index - N_BOX + 1:r.Index + 1].max()), float(m1.low.iloc[r.Index - N_BOX + 1:r.Index + 1].min())
        a = int(np.searchsorted(ms, armed_from))
        z = int(np.searchsorted(ms, armed_from + ARM_MIN * 60000))
        outside = np.flatnonzero((mid[a:z] > hi + 1e-9) | (mid[a:z] < lo - 1e-9))
        if not len(outside):
            free_at = armed_from + ARM_MIN * 60000
            continue
        breaks += 1
        i0 = a + int(outside[0])
        side = 1 if mid[i0] > hi else -1
        free_at = int(ms[i0]) + CONFIRM_MS
        j = i0
        while j < len(ms) and ms[j] <= ms[i0] + CONFIRM_MS:
            if (mid[j] > hi + 1e-9) if side > 0 else (mid[j] < lo - 1e-9):
                w = int(np.searchsorted(ms, ms[j] - WINDOW_MS, side="right"))
                n = j - w + 1
                reference = base_at.get((ms[j] - WINDOW_MS) // WINDOW_MS, np.nan)
                if n >= MIN_QUOTES and reference > 0 and n / reference >= speed_cut and side * (cum[j + 1] - cum[w]) / n >= imb_cut:
                    e = int(np.searchsorted(ms, ms[j] + 250))                                  # the entry quote: only its time and spread are read
                    if e < len(ms) and ms[e] - ms[j] <= 5000 and in_session(np.array([ms[e]]))[0] and not any(x <= ms[e] < y for x, y in blocks):
                        half = MODEL_SPREAD / 2
                        fill_vs_mid = half + SLIP
                        distance = (mid[j] - lo) if side > 0 else (hi - mid[j])                 # signal-time mid to the far side of the box
                        planned = distance + fill_vs_mid + half + 0.01 + SLIP
                        signals.append(dict(ms=int(ms[e]), side=side, box_height=hi - lo, planned_loss_model=planned, fits=planned <= STOP_CAP, raw_std_spread=float(ask[e] - bid[e])))
                        if planned <= STOP_CAP:
                            free_at = int(ms[e]) + COOLDOWN_MIN * 60000
                    break
            j += 1
    s = pd.DataFrame(signals)
    kept = s[s.fits] if len(s) else s
    days = int((m1[m1.session].ms // 86400000).nunique())
    per_day = len(kept) / days
    frozen = dict(measured_on=f"Standard ticks {months[0]} to {months[-1]}", box_minutes=N_BOX, box_ratio_cut_atr_h1=round(box_cut, 4), speed_ratio_cut=round(speed_cut, 3),
                  imbalance_cut=round(imb_cut, 3), min_quotes_10s=MIN_QUOTES, news_buffers=buffers)
    (Path(__file__).parent / "dev_thresholds.json").write_text(json.dumps(frozen, indent=1), encoding="utf-8")
    L = ["# Development measurements (no price after any signal was read)", "", "```json", json.dumps(frozen, indent=1), "```", "", "## News: 1-minute range against quiet days (5-minute smoothed median)", "",
         pd.DataFrame(news_rows).to_markdown(index=False), "", "## How often the proposed setup would signal in development", "",
         f"- Session days: {days}. Compression boxes armed: {boxes:,}; boxes broken within {ARM_MIN} minutes: {breaks:,}.",
         f"- Breaks that also passed speed, direction, session and news: {len(s):,}.",
         f"- Of those, planned loss at or below ${STOP_CAP:.2f} (model spread ${MODEL_SPREAD}): {len(kept):,} (BUY {int((kept.side > 0).sum()) if len(kept) else 0}, SELL {int((kept.side < 0).sum()) if len(kept) else 0}) = {per_day:.2f} per session day.",
         f"- Planned loss of those, dollars: median {kept.planned_loss_model.median():.2f}, 10th percentile {kept.planned_loss_model.quantile(0.1):.2f}, 90th {kept.planned_loss_model.quantile(0.9):.2f}." if len(kept) else "- none",
         f"- Round-trip friction (spread {MODEL_SPREAD} + two slippages of {SLIP}) as a share of the median planned loss: {100 * (MODEL_SPREAD + 2 * SLIP) / kept.planned_loss_model.median():.0f}%." if len(kept) else "",
         f"- Share of these entry quotes where the raw Standard spread was $0.35 or less: {100 * (kept.raw_std_spread <= 0.35).mean():.1f}%." if len(kept) else "",
         f"- A simple scale-up to about 330 validation session days gives about {per_day * 330:,.0f} signals. Validation may differ: gold's larger moves there can make more boxes too wide for the $4 cap (not measured, on purpose).", ""]
    (OUT / "DEV_MEASURE.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))
    if len(kept):
        print(kept.assign(month=pd.to_datetime(kept.ms, unit="ms").dt.strftime("%Y-%m")).groupby("month").size().to_string())


if __name__ == "__main__":
    main()
