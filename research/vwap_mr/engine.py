"""VWAP mean reversion with M1 reversal (PLAN.md). Research only: reads data, sends nothing.
M1 frames: time (candle OPEN, broker server time), open, high, low, close = BID, volume (tick volume), spread (dollars). 0.01 lot = 1 ounce: dollars of price are dollars of profit."""
import numpy as np
import pandas as pd

SLIP, BUFFER, COMMISSION = 0.10, 0.01, 0.0
DAY_LIMIT, MAX_TRADES = 10.0, 5
HOLD = np.timedelta64(60, "m")
ENTRY_WAIT, BREAK_GAP = np.timedelta64(120, "s"), np.timedelta64(55, "m")
LAST_ENTRY_MINUTE, FLAT_MINUTE = 23 * 60 + 30, 23 * 60 + 55
WINDOW = np.timedelta64(15, "m")
MIN_CANDLE = 13
EPS = 1e-9
M1, M5 = np.timedelta64(1, "m"), np.timedelta64(5, "m")


def five(m1):
    """M5 candles with session VWAP, ATR and the filter measurements. Every value uses that candle and earlier ones only."""
    g = m1.set_index("time").resample("5min", label="left", closed="left")
    d = g.agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna().reset_index()
    day = d.time.dt.normalize()
    typical = (d.high + d.low + d.close) / 3
    vol = d.volume.astype(float)
    d["day"] = day
    d["vwap"] = (typical * vol).groupby(day).cumsum() / vol.groupby(day).cumsum().clip(lower=1e-9)
    pc = d.close.shift(1)
    tr = pd.concat([d.high - d.low, (d.high - pc).abs(), (d.low - pc).abs()], axis=1).max(axis=1)
    d["atr"] = tr.ewm(alpha=1 / 14, adjust=False).mean()
    d["z"] = (d.close - d.vwap) / d.atr
    step = d.close.diff().abs()
    d["move12"] = d.close - d.close.shift(12)
    d["er"] = d.move12.abs() / step.rolling(12).sum().clip(lower=1e-9)
    d["range_atr"] = (d.high - d.low) / d.atr.shift(1)
    d["number"] = d.groupby(day).cumcount() + 1
    closes = d.time + pd.Timedelta(minutes=5)
    minute = (closes - day).dt.total_seconds() / 60
    d["eligible"] = (d.number >= MIN_CANDLE) & (minute <= LAST_ENTRY_MINUTE)
    d.loc[d.index < 300, "eligible"] = False                                           # warm-up
    return d


def calibrate(m5_dev):
    """K, E, R and the ATR thirds from development candles only. No trade result is used."""
    x = m5_dev[m5_dev.eligible]
    return dict(K=float(x.z.abs().quantile(0.95)), E=float(x.er.quantile(0.80)), R=float(x.range_atr.quantile(0.95)),
                atr_low=float(x.atr.quantile(1 / 3)), atr_high=float(x.atr.quantile(2 / 3)), candles=int(len(x)))


def expansion(m5, p):
    """(blocks BUY, blocks SELL): the market is expanding AWAY from VWAP (downward blocks a BUY)."""
    body = m5.close - m5.open
    big = m5.range_atr >= p["R"]
    recent = lambda flag: flag.rolling(3, min_periods=1).max().astype(bool)
    down = ((m5.er >= p["E"]) & (m5.move12 < 0)) | recent((big & (body < 0)).astype(float))
    up = ((m5.er >= p["E"]) & (m5.move12 > 0)) | recent((big & (body > 0)).astype(float))
    return down.to_numpy(bool), up.to_numpy(bool)


def triggers(m1, m5, p):
    """Every first M1 reversal of an excursion. Returns (list of dicts in time order, funnel)."""
    t = m1.time.to_numpy()
    o, h, l, c = (m1[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    t5 = m5.time.to_numpy()
    z, vwap, atr, eligible, day = m5.z.to_numpy(), m5.vwap.to_numpy(), m5.atr.to_numpy(), m5.eligible.to_numpy(bool), m5.day.to_numpy()
    block_buy, block_sell = expansion(m5, p)
    blocked = {1: block_buy, -1: block_sell}
    K = p["K"]
    funnel = {"excursions (|z| reached K)": 0, "stretched M5 candles blocked by the expansion filter": 0, "excursions that never got an open entry window": 0,
              "excursions with a window but no M1 reversal": 0, "M1 reversals (triggers)": 0}
    state = {d: None for d in (1, -1)}                                                 # {start, until, used, had_window}
    out = []

    def finish(s):
        if s is not None and not s["used"]:
            funnel["excursions with a window but no M1 reversal" if s["had_window"] else "excursions that never got an open entry window"] += 1

    last_day = None
    lo = np.searchsorted(t, t5 + M5 - M1)                                              # the M1 candle that closes together with each M5 candle
    for k in range(len(t5)):
        if day[k] != last_day:
            for d in (1, -1):
                finish(state[d])
                state[d] = None
            last_day = day[k]
        known = t5[k] + M5
        for d in (1, -1):
            stretch = -d * z[k]                                                        # positive when price is on the side this direction buys back from
            s = state[d]
            if s is not None and stretch < K / 2:
                finish(s)
                s = state[d] = None
            if eligible[k] and stretch >= K:
                if s is None:
                    s = state[d] = dict(start=t5[k], until=None, used=False, had_window=False)
                    funnel["excursions (|z| reached K)"] += 1
                if blocked[d][k]:
                    funnel["stretched M5 candles blocked by the expansion filter"] += 1
                elif not s["used"]:
                    s["until"], s["had_window"] = known + WINDOW, True
            if s is not None and blocked[d][k]:
                s["until"] = None
        j = int(lo[k])
        while j < len(t) and t[j] + M1 < known + M5:                                   # M1 candles closing from this M5 close up to just before the next
            close_time = t[j] + M1
            if close_time >= known and j > 0 and t[j] - t[j - 1] == M1 and close_time.astype("datetime64[D]") == day[k].astype("datetime64[D]"):
                for d in (1, -1):
                    s = state[d]
                    if s is None or s["used"] or s["until"] is None or close_time > s["until"]:
                        continue
                    reversal = (c[j] > o[j] and c[j] > h[j - 1]) if d > 0 else (c[j] < o[j] and c[j] < l[j - 1])
                    if reversal and d * (vwap[k] - c[j]) >= K / 2 * atr[k] - EPS:
                        a = int(np.searchsorted(t, s["start"].astype(t.dtype)))
                        extreme = float(l[a:j + 1].min()) if d > 0 else float(h[a:j + 1].max())
                        out.append(dict(time=close_time, side=d, extreme=extreme, vwap=float(vwap[k]), atr=float(atr[k]), z=float(z[k])))
                        s["used"] = True
                        funnel["M1 reversals (triggers)"] += 1
            j += 1
    for d in (1, -1):
        finish(state[d])
    out.sort(key=lambda x: (x["time"], x["side"]))
    return out, funnel


def deadline(entry_time):
    day = entry_time.astype("datetime64[D]")
    return min(entry_time + HOLD, (day.astype("datetime64[m]") + np.timedelta64(FLAT_MINUTE, "m")).astype(entry_time.dtype))


class Candles:
    """Execution on M1 Bid candles with the recorded spread of each candle."""

    def __init__(self, m1):
        self.t = m1.time.to_numpy()
        self.o, self.h, self.l, self.c, self.sp = (m1[k].to_numpy(float) for k in ("open", "high", "low", "close", "spread"))

    def quote(self, when):
        i = int(np.searchsorted(self.t, when.astype(self.t.dtype)))
        if i >= len(self.t) or self.t[i] - when > ENTRY_WAIT:
            return None
        return i, self.t[i], self.o[i], self.o[i] + self.sp[i]

    def exit(self, i, side, stop, target):
        """(rule, exit time, executed price before slippage, bid at exit, spread at exit)."""
        limit = deadline(self.t[i])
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
                return "time", self.t[j] + M1, self.c[j] + add, self.c[j], sp
            if self.t[j + 1] >= limit or self.t[j + 1] - (self.t[j] + M1) >= BREAK_GAP:
                return "time", self.t[j] + M1, self.c[j] + add, self.c[j], sp
            j += 1


class Ticks:
    """Execution on real Bid/Ask ticks. load(month 'YYYY-MM') -> (time datetime64[ms], bid, ask) or None. One month is held at a time."""

    def __init__(self, load):
        self.load, self.month, self.data = load, None, None

    def _month(self, when):
        key = str(when.astype("datetime64[M]"))
        if key != self.month:
            self.month, self.data = key, self.load(key)
        return self.data

    def quote(self, when):
        data = self._month(when)
        if data is None:
            return None
        t, bid, ask = data
        i = int(np.searchsorted(t, when.astype(t.dtype)))
        if i >= len(t) or t[i] - when > ENTRY_WAIT:
            return None
        return (i, t[i]), t[i], float(bid[i]), float(ask[i])

    def exit(self, where, side, stop, target):
        i, start = where
        t, bid, ask = self.data
        limit = deadline(start)
        z = int(np.searchsorted(t, limit.astype(t.dtype)))                              # first tick at or after the limit (same month: flat by 23:55)
        end = min(z, len(t) - 1)
        px = (bid if side > 0 else ask)[i + 1:end + 1]
        if not len(px):
            return "time", t[i], float((bid if side > 0 else ask)[i]), float(bid[i]), float(ask[i] - bid[i])
        late = t[i + 1:end + 1] >= limit
        far = np.r_[False, np.diff(t[i + 1:end + 1]) >= BREAK_GAP] if len(px) > 1 else np.zeros(len(px), bool)
        if far.any():                                                                   # a market break: leave at the last price before it
            cut = int(far.argmax())
            px, late = px[:cut], late[:cut]
        stopped = (px <= stop + EPS) if side > 0 else (px >= stop - EPS)
        reached = ((px >= target - EPS) if side > 0 else (px <= target + EPS)) & ~late
        hit = stopped | reached | late
        k = int(hit.argmax()) if hit.any() else len(px) - 1
        j = i + 1 + k
        sp = float(ask[j] - bid[j])
        if stopped[k]:
            return "stop", t[j], float(px[k]), float(bid[j]), sp
        if reached[k]:
            return "target", t[j], target, target - (0.0 if side > 0 else sp), sp
        return "time", t[j], float(px[k]), float(bid[j]), sp


def simulate(found, market, funnel):
    """Applies the risk rules in time order. Returns the trades."""
    names = ("rejected: entry at or after 23:30 server time", "rejected: 5 trades already today", "rejected: daily risk budget already used up", "rejected: a position was already open",
             "rejected: no executable price within 2 minutes", "rejected: stop already reached at entry", "rejected: no net profit left to VWAP", "rejected: structural stop does not fit the daily risk budget",
             "completed trades")
    for n in names:
        funnel.setdefault(n, 0)
    rows, free, day, day_net, count = [], None, None, 0.0, 0
    for x in found:
        side, when = x["side"], x["time"]
        today = when.astype("datetime64[D]")
        if today != day:
            day, day_net, count = today, 0.0, 0
        if (when - today.astype(when.dtype)) / np.timedelta64(1, "m") >= LAST_ENTRY_MINUTE:
            funnel[names[0]] += 1
            continue
        if count >= MAX_TRADES:
            funnel[names[1]] += 1
            continue
        budget = DAY_LIMIT + day_net
        if budget <= SLIP + EPS:
            funnel[names[2]] += 1
            continue
        if free is not None and when.astype("datetime64[ms]") < free.astype("datetime64[ms]"):
            funnel[names[3]] += 1
            continue
        q = market.quote(when)
        if q is None:
            funnel[names[4]] += 1
            continue
        where, entry_time, bid, ask = q
        spread = ask - bid
        fill = ask + SLIP if side > 0 else bid - SLIP
        stop = x["extreme"] - BUFFER if side > 0 else x["extreme"] + spread + BUFFER
        target = x["vwap"]
        if (side > 0 and bid <= stop + EPS) or (side < 0 and ask >= stop - EPS):
            funnel[names[5]] += 1
            continue
        if side * (target - fill) - COMMISSION <= EPS:
            funnel[names[6]] += 1
            continue
        planned = side * (fill - stop) + SLIP + COMMISSION
        if planned > budget + EPS:
            funnel[names[7]] += 1
            continue
        limit_stop = fill - side * (budget - SLIP - COMMISSION)                          # realised + open would reach -$10 here
        effective = max(stop, limit_stop) if side > 0 else min(stop, limit_stop)
        rule, exit_time, price, exit_bid, exit_spread = market.exit(where, side, effective, target)
        slip_out = 0.0 if rule == "target" else SLIP
        exit_fill = price - side * slip_out
        net = side * (exit_fill - fill) - COMMISSION
        gross = side * (exit_bid - bid)
        paid = spread if side > 0 else exit_spread
        slippage = SLIP + slip_out
        assert abs(net - (gross - paid - slippage - COMMISSION)) < 1e-6, (rule, side, net, gross, paid, slippage)
        day_net += net
        count += 1
        free = exit_time
        funnel[names[8]] += 1
        rows.append(dict(day=str(today), entry_time=entry_time, exit_time=exit_time, side="BUY" if side > 0 else "SELL", rule=rule, entry=fill, stop=stop, target=target, exit=exit_fill,
                         planned_loss=planned, reward_planned=side * (target - fill), atr=x["atr"], z=x["z"], entry_spread=spread, gross=gross, spread_cost=paid, commission=COMMISSION,
                         slippage=slippage, net=net, day_net_after=day_net, trigger_time=when,
                         hold_seconds=float((exit_time.astype("datetime64[ms]") - entry_time.astype("datetime64[ms]")) / np.timedelta64(1, "s"))))
    cols = ["day", "entry_time", "exit_time", "side", "rule", "entry", "stop", "target", "exit", "planned_loss", "reward_planned", "atr", "z", "entry_spread", "gross", "spread_cost", "commission",
            "slippage", "net", "day_net_after", "trigger_time", "hold_seconds"]
    return pd.DataFrame(rows, columns=cols)
