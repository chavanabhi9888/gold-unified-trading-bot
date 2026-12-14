"""M15 trend + M5 breakout-retest + M1 momentum (PLAN.md). Research only: reads data, sends nothing.
All M1 frames: columns time (candle OPEN), open, high, low, close = BID. Prices in dollars; 0.01 lot = 1 ounce, so dollars of price are dollars of profit."""
import numpy as np
import pandas as pd

TARGET, MAX_LOSS, MAX_SPREAD, SLIP, BUFFER = 2.50, 3.00, 0.40, 0.10, 0.01
HOLD_SECONDS, ENTRY_WAIT = 300, np.timedelta64(120, "s")
BREAK_GAP = np.timedelta64(55, "m")
COMMISSION = 0.0
EPS = 1e-9
M1, M5, M15 = np.timedelta64(1, "m"), np.timedelta64(5, "m"), np.timedelta64(15, "m")


def bars(m1, minutes):
    g = m1.set_index("time").resample(f"{minutes}min", label="left", closed="left")
    return g.agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna().reset_index()


def trend(m15):
    """+1 / -1 / 0 for every M15 candle, from that candle and earlier ones."""
    e20, e50 = m15.close.ewm(span=20, adjust=False).mean(), m15.close.ewm(span=50, adjust=False).mean()
    slope = e50.diff()
    up = (m15.close > e50) & (e20 > e50) & (slope > 0)
    down = (m15.close < e50) & (e20 < e50) & (slope < 0)
    out = np.where(up, 1, np.where(down, -1, 0))
    out[:200] = 0                                                                      # warm-up
    return out


def pivots(h, l):
    """Boolean arrays: candle i is a 2-left / 2-right swing high or low. It may only be USED from the close of candle i+2."""
    n = len(h)
    hi, lo = np.zeros(n, bool), np.zeros(n, bool)
    c = slice(2, n - 2)
    hi[c] = (h[2:-2] > h[:-4]) & (h[2:-2] > h[1:-3]) & (h[2:-2] > h[3:-1]) & (h[2:-2] > h[4:])
    lo[c] = (l[2:-2] < l[:-4]) & (l[2:-2] < l[1:-3]) & (l[2:-2] < l[3:-1]) & (l[2:-2] < l[4:])
    return hi, lo


def setups(m5):
    """Every breakout of the most recent confirmed swing, with its retest and the moment it ended. One dict per breakout."""
    t = m5.time.to_numpy()
    h, l, c = m5.high.to_numpy(float), m5.low.to_numpy(float), m5.close.to_numpy(float)
    piv_hi, piv_lo = pivots(h, l)
    out = []
    pending = {1: None, -1: None}
    swing = {1: None, -1: None}                                                        # [price, used]
    for k in range(len(t)):
        close_time = t[k] + M5
        gap = k > 0 and t[k] - (t[k - 1] + M5) >= BREAK_GAP
        for d in (1, -1):
            s = pending[d]
            if s is not None and gap:
                s["end"], s["end_reason"] = t[k], "market break"
                s = pending[d] = None
            if s is not None:
                if d * (c[k] - s["level"]) < 0:
                    s["end"], s["end_reason"] = close_time, "M5 closed back through the level"
                    s = pending[d] = None
                elif s["retest"] is None and ((l[k] <= s["level"]) if d > 0 else (h[k] >= s["level"])):
                    s["retest"], s["retest_open"], s["retest_close"] = k, t[k], close_time
            sw = swing[d]                                                              # confirmed by the close of candle k-1 or earlier
            if sw is not None and not sw[1] and k > 0 and not gap and d * (c[k] - sw[0]) > 0 and d * (c[k - 1] - sw[0]) <= 0:
                sw[1] = True
                if pending[d] is not None:
                    pending[d]["end"], pending[d]["end_reason"] = close_time, "replaced by a newer breakout"
                pending[d] = dict(side=d, level=sw[0], breakout=k, breakout_close=close_time, retest=None, retest_open=None, retest_close=None, end=None, end_reason="open at end of data")
                out.append(pending[d])
        i = k - 2                                                                      # candle i is confirmed by the close of candle k
        if i >= 2:
            if (h[i] > max(h[i - 2], h[i - 1], h[i + 1], h[i + 2])):
                swing[1] = [h[i], False]
            if (l[i] < min(l[i - 2], l[i - 1], l[i + 1], l[i + 2])):
                swing[-1] = [l[i], False]
    return out


def triggers(sets, m1):
    """Adds the first M1 momentum candle after each retest (or why there is none). Returns the funnel counts."""
    t = m1.time.to_numpy()
    o, h, l, c = (m1[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    bull = np.zeros(len(t), bool)
    bear = np.zeros(len(t), bool)
    bull[1:] = (c[1:] > o[1:]) & (c[1:] > h[:-1])
    bear[1:] = (c[1:] < o[1:]) & (c[1:] < l[:-1])
    funnel = {"M5 breakouts": len(sets)}
    found = []
    for s in sets:
        if s["retest"] is None:
            key = "no retest: " + s["end_reason"]
            funnel[key] = funnel.get(key, 0) + 1
            continue
        funnel["valid M5 retests"] = funnel.get("valid M5 retests", 0) + 1
        a = int(np.searchsorted(t, s["retest_close"].astype(t.dtype)))
        end = s["end"].astype(t.dtype) if s["end"] is not None else None
        flags = bull if s["side"] > 0 else bear
        j, why = a, "open at end of data"
        while j < len(t):
            if end is not None and t[j] + M1 >= end:
                why = s["end_reason"]
                break
            if j > 0 and t[j] - (t[j - 1] + M1) >= BREAK_GAP:
                why = "market break"
                break
            if flags[j]:
                why = None
                break
            j += 1
        if why is not None:
            key = "retest but no M1 trigger: " + why
            funnel[key] = funnel.get(key, 0) + 1
            continue
        b = int(np.searchsorted(t, s["retest_open"].astype(t.dtype)))
        extreme = float(l[b:j + 1].min()) if s["side"] > 0 else float(h[b:j + 1].max())
        found.append(dict(side=s["side"], level=s["level"], time=t[j] + M1, stop=extreme - s["side"] * BUFFER, setup=s))
    funnel["M1 triggers"] = len(found)
    found.sort(key=lambda x: (x["time"], x["side"]))
    return found, funnel


class Candles:
    """Execution on M1 bid candles with a recorded spread per candle."""

    def __init__(self, m1):
        self.t = m1.time.to_numpy()
        self.o, self.h, self.l, self.c, self.sp = (m1[k].to_numpy(float) for k in ("open", "high", "low", "close", "spread"))

    def quote(self, when):
        """(position, time, bid, ask) of the first executable price at or after `when`, or None."""
        i = int(np.searchsorted(self.t, when.astype(self.t.dtype)))
        if i >= len(self.t) or self.t[i] - when > ENTRY_WAIT:
            return None
        return i, self.t[i], self.o[i], self.o[i] + self.sp[i]

    def exit(self, i, side, stop, target):
        """(rule, exit time, executed price before slippage, bid at exit, spread at exit). BUY exits on the Bid, SELL on the Ask."""
        limit = self.t[i] + np.timedelta64(HOLD_SECONDS, "s")
        j = i
        while True:
            sp = self.sp[j]
            add = 0.0 if side > 0 else sp
            op, hi, lo = self.o[j] + add, self.h[j] + add, self.l[j] + add
            if (lo <= stop + EPS) if side > 0 else (hi >= stop - EPS):
                price = op if j > i and side * (op - stop) < 0 else stop
                return "stop", self.t[j] + M1, price, price - add, sp
            if (hi >= target - EPS) if side > 0 else (lo <= target + EPS):
                return "target", self.t[j] + M1, target, target - add, sp
            if j + 1 >= len(self.t):
                return None
            if self.t[j + 1] >= limit:
                return "time", self.t[j] + M1, self.c[j] + add, self.c[j], sp
            j += 1


class Ticks:
    """Execution on actual Bid/Ask ticks: t (datetime64[ms]), bid and ask in dollars."""

    def __init__(self, t, bid, ask):
        self.t, self.bid, self.ask = t, bid, ask

    def quote(self, when):
        w = when.astype(self.t.dtype)
        i = int(np.searchsorted(self.t, w))
        if i >= len(self.t) or self.t[i] - w > ENTRY_WAIT:
            return None
        return i, self.t[i], self.bid[i], self.ask[i]

    def exit(self, i, side, stop, target):
        z = int(np.searchsorted(self.t, self.t[i] + np.timedelta64(HOLD_SECONDS, "s")))     # first tick at or after the time limit
        if z >= len(self.t):
            return None
        px = (self.bid if side > 0 else self.ask)[i + 1:z + 1]
        stopped = (px <= stop + EPS) if side > 0 else (px >= stop - EPS)
        reached = (px >= target - EPS) if side > 0 else (px <= target + EPS)
        early = np.flatnonzero((stopped | reached)[:-1])                                 # the last element is the time-limit tick
        if len(early):
            k = int(early[0])
            j = i + 1 + k
            if stopped[k]:
                return "stop", self.t[j], px[k], self.bid[j], self.ask[j] - self.bid[j]
            sp = self.ask[j] - self.bid[j]
            return "target", self.t[j], target, target - (0.0 if side > 0 else sp), sp
        sp = self.ask[z] - self.bid[z]
        if len(px) and stopped[-1]:                                                       # the first price after the limit is already past the stop (a gap)
            return "stop", self.t[z], px[-1], self.bid[z], sp
        return "time", self.t[z], px[-1] if len(px) else (self.bid if side > 0 else self.ask)[i], self.bid[z], sp


def simulate(found, market, m15, funnel):
    """Takes the triggers in time order, one position at a time. Returns the trades frame and completes the funnel."""
    direction = trend(m15)
    closes15 = m15.time.to_numpy() + M15
    rows, free = [], None
    names = ("rejected: a position was already open", "rejected: M15 filter mixed", "rejected: M15 filter points the other way", "rejected: no executable price within 2 minutes",
             "rejected: spread above $0.40", "rejected: stop already reached at entry", "rejected: structural stop would lose more than $3", "trade not finished at end of data", "completed trades")
    for n in names:
        funnel.setdefault(n, 0)
    for x in found:
        side, when = x["side"], x["time"]
        if free is not None and when.astype("datetime64[ms]") < free.astype("datetime64[ms]"):
            funnel[names[0]] += 1
            continue
        i15 = int(np.searchsorted(closes15, when.astype(closes15.dtype), side="right")) - 1
        way = direction[i15] if i15 >= 0 else 0
        if way != side:
            funnel[names[1] if way == 0 else names[2]] += 1
            continue
        q = market.quote(when)
        if q is None:
            funnel[names[3]] += 1
            continue
        i, entry_time, bid, ask = q
        spread = ask - bid
        if spread > MAX_SPREAD + EPS:
            funnel[names[4]] += 1
            continue
        fill = (ask + SLIP) if side > 0 else (bid - SLIP)
        stop = x["stop"]
        if (side > 0 and bid <= stop + EPS) or (side < 0 and ask >= stop - EPS):
            funnel[names[5]] += 1
            continue
        planned = side * (fill - stop) + SLIP + COMMISSION
        if planned > MAX_LOSS + EPS:
            funnel[names[6]] += 1
            continue
        target = fill + side * (TARGET + COMMISSION)
        out = market.exit(i, side, stop, target)
        if out is None:
            funnel[names[7]] += 1
            continue
        rule, exit_time, price, exit_bid, exit_spread = out
        slip_out = 0.0 if rule == "target" else SLIP
        exit_fill = price - side * slip_out
        net = side * (exit_fill - fill) - COMMISSION
        gross = side * (exit_bid - bid)                                                   # bid-to-bid price movement
        paid = spread if side > 0 else exit_spread                                        # a BUY pays the spread at entry, a SELL at exit: charged once
        slippage = SLIP + slip_out
        assert abs(net - (gross - paid - slippage - COMMISSION)) < 1e-6, (rule, side, net, gross, paid, slippage)
        free = exit_time
        funnel[names[8]] += 1
        rows.append(dict(entry_time=entry_time, exit_time=exit_time, side="BUY" if side > 0 else "SELL", rule=rule, entry=fill, stop=stop, target=target, exit=exit_fill, planned_loss=planned,
                         entry_spread=spread, gross=gross, spread_cost=paid, commission=COMMISSION, slippage=slippage, net=net,
                         hold_seconds=float((exit_time.astype("datetime64[ms]") - entry_time.astype("datetime64[ms]")) / np.timedelta64(1, "s"))))
    cols = ["entry_time", "exit_time", "side", "rule", "entry", "stop", "target", "exit", "planned_loss", "entry_spread", "gross", "spread_cost", "commission", "slippage", "net", "hold_seconds"]
    return pd.DataFrame(rows, columns=cols)


def run(m1, market, first=None):
    """first: only setups whose M1 trigger is at or after this time are traded (earlier data warms up the averages)."""
    m5, m15 = bars(m1, 5), bars(m1, 15)
    found, funnel = triggers(setups(m5), m1)
    if first is not None:
        found = [x for x in found if x["time"] >= np.datetime64(first)]
        funnel["M1 triggers inside the test dates"] = len(found)
    return simulate(found, market, m15, funnel), funnel
