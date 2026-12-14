"""TCS engine (PLAN.md, approved version). Research only: reads saved ticks, sends nothing.
Times: milliseconds, broker server time (Europe/Athens). Quotes are held as integer cents and converted where used."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

ARM_MS, WINDOW_MS, CONFIRM_MS = 5 * 60000, 10_000, 10_000
N_BOX, BASE_BUCKETS, WARMUP_MINUTES = 10, 180, 3000
LATENCY_MS, MAX_ENTRY_DELAY_MS = 250, 5000
COOLDOWN_MS = 15 * 60000
STALL_MS, HOLD_MS = 5 * 60000, 15 * 60000
SPREAD_CAP, R_CAP, TARGET_R, BE_R, STALL_R = 0.35, 4.00, 3.0, 1.0, 0.5
DAY_STOP_NEW, DAY_LIMIT = 7.50, 10.00
BUFFER, EPS = 0.01, 1e-9
SERVER, LONDON, NEWYORK = ZoneInfo("Europe/Athens"), ZoneInfo("Europe/London"), ZoneInfo("America/New_York")


def to_server_ms(when_utc: datetime) -> int:
    wall = when_utc.astimezone(SERVER).replace(tzinfo=timezone.utc)                    # the server wall clock written as if it were UTC (how MT5 stamps ticks)
    return int(wall.timestamp() * 1000)


def session_intervals(first: date, last: date) -> np.ndarray:
    """[start, end) pairs in server ms: London 08:00-11:00 London time and 08:00-12:00 New York time, merged and sorted."""
    out = []
    day = first
    while day <= last:
        for zone, a, b in ((LONDON, 8, 11), (NEWYORK, 8, 12)):
            out.append((to_server_ms(datetime(day.year, day.month, day.day, a, tzinfo=zone)), to_server_ms(datetime(day.year, day.month, day.day, b, tzinfo=zone))))
        day += timedelta(days=1)
    return merge(out)


def merge(pairs) -> np.ndarray:
    out = []
    for a, b in sorted(pairs):
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return np.array(out, np.int64).reshape(-1, 2)


def news_intervals(events: pd.DataFrame, buffers: dict) -> np.ndarray:
    """events: columns utc (aware), event_type."""
    out = []
    for name, types in (("NFP, CPI, FOMC", ("NFP", "CPI", "FOMC_STATEMENT", "FOMC_PRESS_CONFERENCE")), ("ISM", ("ISM_MANUFACTURING", "ISM_SERVICES"))):
        for t in events[events.event_type.isin(types)].utc:
            s = to_server_ms(t.to_pydatetime())
            out.append((s - buffers[name]["before_min"] * 60000, s + buffers[name]["after_min"] * 60000))
    return merge(out)


def inside(intervals: np.ndarray, t) -> np.ndarray:
    """True where t falls in one of the sorted, merged [start, end) intervals."""
    t = np.asarray(t)
    if not len(intervals):
        return np.zeros(t.shape, bool)
    i = np.searchsorted(intervals[:, 0], t, side="right") - 1
    return (i >= 0) & (t < intervals[np.maximum(i, 0), 1])


class Market:
    """One data run: quotes plus everything the setup needs, each value using only earlier data. model_spread: replace the quotes by mid -/+ half of it."""

    def __init__(self, ms, bid_c, ask_c, thresholds, sessions, news, model_spread=None):
        self.ms, self.bid_c, self.ask_c, self.model = ms, bid_c, ask_c, model_spread
        self.sessions, self.news = sessions, news
        self.th = thresholds
        mid = (bid_c.astype(np.int64) + ask_c) / 200.0
        step = np.sign(np.diff(mid, prepend=mid[0])).astype(np.int8)
        self.cum = np.cumsum(step, dtype=np.int64)
        minute = ms // 60000
        st = np.flatnonzero(np.r_[True, np.diff(minute) != 0])
        end = np.r_[st[1:], len(ms)] - 1
        self.m_id = minute[st]
        self.m_start = st
        m_high, m_low, m_close = np.maximum.reduceat(mid, st), np.minimum.reduceat(mid, st), mid[end]
        del mid
        bid, ask = self.quotes(slice(None))
        self.m_bid_low = np.minimum.reduceat(bid, st)
        self.m_ask_high = np.maximum.reduceat(ask, st)
        del bid, ask
        frame = pd.DataFrame(dict(high=m_high, low=m_low, close=m_close), index=pd.to_datetime(self.m_id * 60000, unit="ms"))
        hourly = frame.resample("60min").agg({"high": "max", "low": "min", "close": "last"}).dropna()
        pc = hourly.close.shift(1)
        atr = pd.concat([hourly.high - hourly.low, (hourly.high - pc).abs(), (hourly.low - pc).abs()], axis=1).max(axis=1).ewm(alpha=1 / 14, adjust=False).mean()
        known = pd.Series(atr.to_numpy(), index=atr.index + pd.Timedelta(hours=1))                  # an hour's ATR is usable once the hour has finished
        atr_m1 = known.reindex(frame.index, method="ffill").to_numpy()
        self.box_high = frame.high.rolling(N_BOX).max().to_numpy()
        self.box_low = frame.low.rolling(N_BOX).min().to_numpy()
        ids = pd.Series(self.m_id)
        contiguous = ((ids - ids.shift(N_BOX - 1)) == N_BOX - 1).to_numpy()
        usable = contiguous & inside(sessions, (self.m_id + 1) * 60000) & ~np.isnan(atr_m1) & (np.arange(len(self.m_id)) >= WARMUP_MINUTES)
        with np.errstate(invalid="ignore"):
            self.compressed = usable & ((self.box_high - self.box_low) / atr_m1 <= thresholds["box_ratio_cut_atr_h1"])
        bucket = ms // WINDOW_MS
        s = np.flatnonzero(np.r_[True, np.diff(bucket) != 0])
        counts = pd.Series(np.diff(np.r_[s, len(ms)]).astype(float), index=bucket[s])
        self.bucket0 = int(bucket[0])
        full = counts.reindex(np.arange(self.bucket0, int(bucket[-1]) + 1))
        self.base = full.rolling(BASE_BUCKETS, min_periods=BASE_BUCKETS // 2).median().shift(1).to_numpy()

    def quotes(self, k):
        """(bid, ask) in dollars for an index or slice."""
        if self.model is None:
            return self.bid_c[k] / 100.0, self.ask_c[k] / 100.0
        mid = (self.bid_c[k].astype(np.int64) + self.ask_c[k]) / 200.0
        return mid - self.model / 2, mid + self.model / 2

    def mid(self, k):
        return (self.bid_c[k].astype(np.int64) + self.ask_c[k]) / 200.0

    def tick_signal(self, j: int, side: int) -> bool:
        """The speed and direction filters at quote j (uses quotes up to j only)."""
        w = int(np.searchsorted(self.ms, self.ms[j] - WINDOW_MS, side="right"))
        n = j - w + 1
        k = int((self.ms[j] - WINDOW_MS) // WINDOW_MS) - self.bucket0
        ref = self.base[k] if 0 <= k < len(self.base) else np.nan
        if n < self.th["min_quotes_10s"] or not ref > 0 or w < 1:
            return False
        pressure = side * (self.cum[j] - self.cum[w - 1]) / n
        return bool(n / ref >= self.th["speed_ratio_cut"] and pressure >= self.th["imbalance_cut"])


def manage(mk: Market, e: int, side: int, fill: float, stop: float, r: float, slip: float, day_floor: float):
    """Quote-by-quote exit from the quote after the entry quote e. day_floor: net result at which the daily limit closes the trade.
    Returns (reason, exit index, executed price before slippage, level reached flags) or None when the data end first."""
    ms = mk.ms
    start = ms[e]
    z = int(np.searchsorted(ms, start + HOLD_MS))                                        # first quote at or after the time limit
    if z >= len(ms):
        return None
    bid, ask = mk.quotes(slice(e, z + 1))
    px_all = bid if side > 0 else ask
    target = fill + side * TARGET_R * r
    limit_level = fill + side * (day_floor + slip)
    level = max(stop, limit_level) if side > 0 else min(stop, limit_level)
    kind = "stop"
    breakeven = reached_half = False
    minute = start // 60000
    for k in range(1, z - e + 1):
        j = e + k
        t = ms[j]
        px = px_all[k]
        if t // 60000 != minute:
            minute = t // 60000
            if breakeven:                                                                # trail on the last 2 completed one-minute candles
                i = int(np.searchsorted(mk.m_id, minute))                                  # candles before index i are complete
                if i >= 2:
                    new = float(mk.m_bid_low[i - 2:i].min()) - BUFFER if side > 0 else float(mk.m_ask_high[i - 2:i].max()) + BUFFER
                    if side * (new - level) > EPS:
                        level, kind = new, "trail stop"
        if side * (px - level) <= EPS:
            return kind, j, float(px), breakeven
        late = t >= start + HOLD_MS
        stalled = not reached_half and t >= start + STALL_MS
        if not late and not stalled and side * (px - target) >= -EPS:
            return "target", j, float(target), breakeven
        if late:
            return "time limit", j, float(px), breakeven
        if stalled:
            return "stall", j, float(px), breakeven
        net_now = side * (px - fill) - slip
        if net_now >= STALL_R * r - EPS:
            reached_half = True
        if not breakeven and net_now >= BE_R * r - EPS:
            breakeven = True
            new = fill + side * slip                                                     # nets $0.00 after the stop's slippage
            if side * (new - level) > EPS:
                level, kind = new, "breakeven stop"
    raise AssertionError("the quote at the time limit always exits")


def run(mk: Market, tick_filter: bool, slip: float, cap: bool, first_ms: int, last_ms: int):
    """All trades with entry in [first_ms, last_ms). Returns (trades frame, funnel)."""
    ms = mk.ms
    names = ("compression boxes armed", "no break within 5 minutes", "break without a tick-filter signal", "signal: no quote soon enough to enter", "signal: outside the session at entry", "signal: news block",
             "signal: spread above $0.35", "signal: daily stop (-$7.50) reached", "signal: stop already reached at entry", "signal: planned loss above $4.00", "signal: would not fit the -$10 day limit",
             "signal: data ended before the exit", "completed trades")
    funnel = dict.fromkeys(names, 0)
    rows, free_at, day, day_net = [], 0, None, 0.0
    for i in np.flatnonzero(mk.compressed):
        armed = (int(mk.m_id[i]) + 1) * 60000
        if armed < free_at or armed < first_ms or armed >= last_ms:
            continue
        funnel[names[0]] += 1
        hi, lo = float(mk.box_high[i]), float(mk.box_low[i])
        a, z = np.searchsorted(ms, (armed, armed + ARM_MS))
        m = mk.mid(slice(a, z))
        out = np.flatnonzero((m > hi + EPS) | (m < lo - EPS))
        if not len(out):
            funnel[names[1]] += 1
            free_at = armed + ARM_MS
            continue
        i0 = int(a) + int(out[0])
        side = 1 if m[out[0]] > hi else -1
        free_at = int(ms[i0]) + CONFIRM_MS
        signal = None
        if not tick_filter:
            signal = i0
        else:
            j = i0
            while j < len(ms) and ms[j] <= ms[i0] + CONFIRM_MS:
                value = mk.mid(j)
                if ((value > hi + EPS) if side > 0 else (value < lo - EPS)) and mk.tick_signal(j, side):
                    signal = j
                    break
                j += 1
        if signal is None:
            funnel[names[2]] += 1
            continue
        e = int(np.searchsorted(ms, ms[signal] + LATENCY_MS))
        if e >= len(ms) or ms[e] - ms[signal] > MAX_ENTRY_DELAY_MS:
            funnel[names[3]] += 1
            continue
        t = int(ms[e])
        if not inside(mk.sessions, t):
            funnel[names[4]] += 1
            continue
        if inside(mk.news, t):
            funnel[names[5]] += 1
            continue
        bid, ask = mk.quotes(e)
        spread = float(ask - bid)
        if cap and spread > SPREAD_CAP + EPS:
            funnel[names[6]] += 1
            continue
        today = t // 86400000
        if today != day:
            day, day_net = today, 0.0
        if day_net <= -DAY_STOP_NEW + EPS:
            funnel[names[7]] += 1
            continue
        fill = float(ask) + slip if side > 0 else float(bid) - slip
        stop = lo - spread / 2 - BUFFER if side > 0 else hi + spread / 2 + BUFFER
        if side * (float(bid if side > 0 else ask) - stop) <= EPS:
            funnel[names[8]] += 1
            continue
        r = side * (fill - stop) + slip
        if r > R_CAP + EPS:
            funnel[names[9]] += 1
            continue
        if day_net - r < -DAY_LIMIT - EPS:
            funnel[names[10]] += 1
            continue
        got = manage(mk, e, side, fill, stop, r, slip, -DAY_LIMIT - day_net)
        if got is None:
            funnel[names[11]] += 1
            continue
        reason, x, price, was_be = got
        slip_out = 0.0 if reason == "target" else slip
        exit_fill = price - side * slip_out
        net = side * (exit_fill - fill)
        xb, xa = mk.quotes(x)
        exit_spread = float(xa - xb)
        exit_mid = price - exit_spread / 2 if side < 0 else price + exit_spread / 2      # mid implied by the executed price: SELL leaves on the Ask, BUY on the Bid
        entry_mid = float(ask) - spread / 2
        gross = side * (exit_mid - entry_mid)
        spread_cost = spread / 2 + exit_spread / 2
        slippage = slip + slip_out
        assert abs(net - (gross - spread_cost - slippage)) < 1e-6, (reason, side, net, gross, spread_cost, slippage)
        day_net += net
        funnel[names[12]] += 1
        rows.append(dict(entry_ms=t, exit_ms=int(ms[x]), side=side, box_arm_ms=armed, box_high=hi, box_low=lo, signal_ms=int(ms[signal]), entry=fill, stop=stop, r=r, exit=exit_fill, reason=reason, breakeven=was_be,
                         spread_entry=spread, spread_exit=exit_spread, gross=gross, spread_cost=spread_cost, slippage=slippage, net=net, day_net_after=day_net))
        free_at = int(ms[x]) + COOLDOWN_MS
    cols = ["entry_ms", "exit_ms", "side", "box_arm_ms", "box_high", "box_low", "signal_ms", "entry", "stop", "r", "exit", "reason", "breakeven", "spread_entry", "spread_exit", "gross", "spread_cost", "slippage",
            "net", "day_net_after"]
    return pd.DataFrame(rows, columns=cols), funnel
