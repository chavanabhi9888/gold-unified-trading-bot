"""SR_M15, "Level bounce 15m" (owner, 8 Dec 2026). Trades ONLY the owner's own support / resistance levels (dashboard, My levels; used until the owner changes them). Closed 15-minute candles only.
NOT BACKTESTED: the levels have no history.

BOUNCE  : BUY when the last closed candle is green, its low came within TOUCH of a support (or went through it) and it closed above it. SELL mirrored.
          Two levels ahead: the target is the SECOND one, and when the first is reached the stop goes to the entry. One level ahead: target there, trailed 50% / 70% / 90%.
FAILED  : a candle broke a level in the last RECENT candles and now one closes BACK or more on the old side: trade back to the next level.
BREAKOUT: BUY when one candle closed above a resistance (the one before it had closed under it) and the NEXT candle is green, closes higher still and STRONG or more above the level. SELL mirrored.
          No fixed target (a far safety target), the stop trails.
SIDEWAYS: no trade at a level that SIDEWAYS_TOUCHES or more of the previous SIDEWAYS_BARS candles already touched (owner: price is going sideways there).
STOP    : past the level by the deepest recent false break of that level + SL_ATR x ATR, at least MIN_BEYOND, but never more than MAX_STOP from the entry.
LOST MOMENTUM (owner, 9 Dec 2026): a level beyond the entry has been passed and a closed candle just beyond it has a small body: the stop goes WEAK_BUFFER behind that level.
Breakout trail: after a candle closes 1R in profit, the stop is the farthest wick of the last TRAIL_BARS candles - TRAIL_BUFFER, never worse than the entry. Stops never move back.
The MAX_STOP, STRONG, BACK and two-target rules are the owner's corrections on the 7-8 Dec 2026 candles: fitted to those two days."""
from __future__ import annotations

import pandas as pd

from . import rules, sr

NAME = "SR_M15"
TOUCH = 2.0                                       # a bounce candle must come this close to the level (or go through it)
LOOKBACK, FALSE_BARS, SWEEP_CAP = 96, 4, 15.0     # false breaks of the last 24 hours: back inside within 4 candles, at most 15.00 deep (deeper = a real break)
SL_ATR, MIN_BEYOND = 0.5, 5.0
MIN_RR = 1.0                                      # bounce: no trade when the target is nearer than the stop
MAX_RISK = 20.0                                   # no trade when the level's stop would be farther than this from the entry
MAX_STOP = 10.0                                   # ...and a nearer one is never wider than this (owner: "SL too big")
STRONG = 3.0                                      # breakout: the confirming candle closes at least this far beyond the level
SIDEWAYS_BARS, SIDEWAYS_TOUCHES = 16, 5           # 4 hours
BACK, RECENT, MIN_REWARD = 5.0, 12, 5.0           # failed breakout: closes this far back, within this many candles; the next level at least this far
# failed breakout distance limit (FAILED_MAX 10.00, 10 Dec 2026) removed by the owner on 11 Dec 2026: a failed breakout is traded however far its close is from the level
HALF_FROM, HALF_SHARE = 10.0, 0.5                 # every kind (owner, 10 Dec 2026): once the best price is +10.00, the stop is at least entry + half of the best gain; fitted on 7 demo trades only
OPEN_TP_R = 10.0                                  # breakout: "open" target = a far safety target of 10 x the stop (the broker needs one)
BREAKEVEN_AT, TRAIL_FROM, TRAIL_TO, TRAIL_GAP = 0.5, 0.7, 0.9, 0.2
TRAIL_BARS, TRAIL_BUFFER = 3, 1.0
WEAK_BODY_ATR, WEAK_NEAR, WEAK_BUFFER = 0.25, 5.0, 2.0      # weak = body at most 0.25 x ATR; "at the level" = within 5.00 beyond it


def m15_of(m5: pd.DataFrame, as_of) -> pd.DataFrame:
    """Closed 15-minute candles (server time) built from closed 5-minute candles."""
    x = m5[m5.time + pd.Timedelta(minutes=5) <= pd.Timestamp(as_of)]
    d = x.set_index("time").resample("15min", label="left", closed="left").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna().reset_index()
    return d[d.time + pd.Timedelta(minutes=15) <= pd.Timestamp(as_of)].reset_index(drop=True)


def sweep_depth(m15: pd.DataFrame, level: float, side: int) -> float:
    """How far price went THROUGH the level and came back, at worst, in the last LOOKBACK candles (side +1: level as support, looked below it; -1: as resistance, above it)."""
    d = m15.iloc[-LOOKBACK:]
    wick = (d.low if side > 0 else d.high).to_numpy(float)
    close = d.close.to_numpy(float)
    deepest, i = 0.0, 1
    while i < len(d):
        if side * (close[i - 1] - level) <= 0 or side * (level - wick[i]) <= 0:      # it must start from the right side of the level
            i += 1
            continue
        for j in range(i, min(i + FALSE_BARS, len(d))):
            if side * (close[j] - level) > 0:                                        # came back
                depth = float(side * (level - (wick[i:j + 1].min() if side > 0 else wick[i:j + 1].max())))
                if depth <= SWEEP_CAP:
                    deepest = max(deepest, depth)
                i = j + 1
                break
        else:
            i += FALSE_BARS
    return deepest


def _stop(m15: pd.DataFrame, level: float, side: int, atr: float, spread: float, wick: float) -> float:
    beyond = max(MIN_BEYOND, sweep_depth(m15, level, side) + SL_ATR * atr, min(side * (level - wick), SWEEP_CAP) + SL_ATR * atr)
    return level - side * beyond + (spread if side < 0 else 0.0)                    # a SELL closes at the Ask


def breakout(m15: pd.DataFrame, levels: list[float], spread: float, atr: float) -> dict | None:
    """The breakout entry on the last closed candle, or None."""
    before, brk, conf = m15.iloc[-3], m15.iloc[-2], m15.iloc[-1]
    side = 1 if conf.close > conf.open else -1 if conf.close < conf.open else 0
    if not side or side * (conf.close - brk.close) <= 0:
        return None
    crossed = [v for v in levels if side * (before.close - v) <= 0 and side * (brk.close - v) > 0 and side * (conf.close - v) >= STRONG]
    if not crossed:
        return None
    level = max(crossed) if side > 0 else min(crossed)
    entry = float(conf.close) + (spread if side > 0 else 0.0)
    sl = _stop(m15, level, side, atr, spread, float(conf.low if side > 0 else conf.high))
    risk = side * (entry - sl)
    word = "resistance" if side > 0 else "support"
    support, resistance = sr.nearest(levels, levels, float(conf.close))
    if risk > MAX_RISK:
        return dict(signal=False, side=0, support=support, resistance=resistance, why=f"breakout of the {word} {level:.2f}, but the entry is too far from it: stop {risk:.2f} over {MAX_RISK:.0f}")
    sl = entry - side * min(risk, MAX_STOP)
    risk = side * (entry - sl)
    return dict(signal=True, kind="breakout", side=side, entry=entry, sl=round(sl, 2), tp=round(entry + side * OPEN_TP_R * risk, 2), atr=atr, level=level, support=support, resistance=resistance,
                why=f"breakout: 15m closed {'above' if side > 0 else 'below'} the {word} {level:.2f} and the next candle confirmed; stop {risk:.2f}, open target with a trailing stop")


def failed(m15: pd.DataFrame, levels: list[float], spread: float, atr: float) -> dict | None:
    """A broken level taken back on the last closed candle: trade toward the next level, or None."""
    close = m15.close.to_numpy(float)
    c = m15.iloc[-1]
    side = 1 if c.close > c.open else -1 if c.close < c.open else 0                    # the direction of the NEW trade
    if not side:
        return None
    first = max(1, len(close) - 1 - RECENT)
    for level in sorted(levels, reverse=side < 0):
        if side * (close[-1] - level) < BACK or side * (close[-2] - level) >= BACK:   # this candle must be the first to get BACK
            continue
        broke = next((i for i in range(len(close) - 2, first - 1, -1) if side * (close[i] - level) < 0 <= side * (close[i - 1] - level)), None)
        if broke is None or (side * (close[broke:-1] - level) >= BACK).any():
            continue
        ahead = [v for v in levels if side * (v - c.close) > 0]
        if not ahead:
            return None
        target = min(ahead) if side > 0 else max(ahead)
        entry = float(c.close) + (spread if side > 0 else 0.0)
        tp = target - side * sr.BUFFER + (spread if side < 0 else 0.0)
        if side * (tp - entry) < MIN_REWARD:
            return None
        sl = _stop(m15, level, side, atr, spread, float(c.low if side > 0 else c.high))
        risk = min(side * (entry - sl), MAX_STOP)
        support, resistance = sr.nearest(levels, levels, float(c.close))
        return dict(signal=True, kind="failed", side=side, entry=entry, sl=round(entry - side * risk, 2), tp=round(tp, 2), atr=atr, level=level, support=support, resistance=resistance,
                    why=f"failed breakout: 15m closed back {'above' if side > 0 else 'below'} {level:.2f}; stop {risk:.2f}, target before {target:.2f}")
    return None


def sideways(m15: pd.DataFrame, level: float) -> int:
    """How many of the previous SIDEWAYS_BARS candles (before the last one) touched the level, if that makes it sideways, else 0."""
    d = m15.iloc[-SIDEWAYS_BARS - 1:-1]
    n = int(((d.high >= level) & (d.low <= level)).sum())
    return n if n >= SIDEWAYS_TOUCHES else 0


def setup(m15: pd.DataFrame, levels: list[float], spread: float) -> dict:
    """_decide, then the sideways rule."""
    x = _decide(m15, levels, spread)
    n = sideways(m15, x["level"]) if x["signal"] else 0
    if not n:
        return x
    return dict(signal=False, side=0, support=x["support"], resistance=x["resistance"],
                why=f"sideways at {x['level']:.2f}: {n} of the last {SIDEWAYS_BARS} candles touched it, so no trade")


def _decide(m15: pd.DataFrame, levels: list[float], spread: float) -> dict:
    """The decision on the last closed 15-minute candle: dict(signal, kind, side, entry, sl, tp, support, resistance, why). A failed breakout is looked at first, then a breakout, then a bounce."""
    no = lambda why, **kw: dict(signal=False, side=0, why=why, **kw)
    if len(m15) < 30:
        return no("not enough 15-minute candles yet")
    if not levels:
        return no("no levels typed (My levels): this bot waits")
    atr = float(rules.atr14(m15).iat[-1])
    got = failed(m15, levels, spread, atr) or breakout(m15, levels, spread, atr)
    if got:
        return got
    c = m15.iloc[-1]
    side = 1 if c.close > c.open else -1 if c.close < c.open else 0
    if not side:
        return no("the last 15-minute candle is neither green nor red")
    support, resistance = sr.nearest(levels, levels, float(c.close))
    level, target = (support, resistance) if side > 0 else (resistance, support)
    word, other, colour = ("support", "resistance", "green") if side > 0 else ("resistance", "support", "red")
    kw = dict(support=support, resistance=resistance)
    if level is None:
        return no(f"{colour} candle, but no {word} on that side", **kw)
    wick = float(c.low if side > 0 else c.high)
    if side * (wick - level) > TOUCH:
        return no(f"{colour} candle did not reach the {word} {level:.2f} (nearest it got: {wick:.2f})", **kw)
    if target is None:
        return no(f"{colour} candle at the {word} {level:.2f}, but no {other} to aim at", **kw)
    sl = _stop(m15, level, side, atr, spread, wick)
    entry = float(c.close) + (spread if side > 0 else 0.0)
    before = lambda v: v - side * sr.BUFFER + (spread if side < 0 else 0.0)
    first = before(target)
    risk, reward = side * (entry - sl), side * (first - entry)
    if risk > MAX_RISK:
        return no(f"{colour} candle at the {word} {level:.2f}, but the stop {risk:.2f} is over {MAX_RISK:.0f}", **kw)
    risk = min(risk, MAX_STOP)
    sl = entry - side * risk
    if reward < MIN_RR * risk:
        return no(f"{colour} candle at the {word} {level:.2f}, but the {other} {target:.2f} is too near: reward {reward:.2f} under the risk {risk:.2f}", **kw)
    beyond = [v for v in levels if side * (v - target) > 0]
    second = (min(beyond) if side > 0 else max(beyond)) if beyond else None
    tp = before(second) if second is not None else first
    trail = f"bounce2:{round(first, 2)}" if second is not None else "bounce"
    return dict(signal=True, kind="bounce", trail=trail, side=side, entry=entry, sl=round(sl, 2), tp=round(tp, 2), atr=atr, level=level, **kw,
                why=f"bounce: {colour} 15m candle at the {word} {level:.2f}; stop {risk:.2f}, "
                    + (f"first target {target:.2f} (stop to entry), second {second:.2f}" if second is not None else f"target before the {other} {target:.2f}"))


def new_stop(kind: str, side: int, entry: float, first_sl: float, tp: float, candles: pd.DataFrame) -> float | None:
    """Where the stop belongs after the CLOSED 15-minute candles since the entry (oldest first), or None."""
    if not len(candles):
        return None
    if kind == "breakout":
        risk = side * (entry - first_sl)
        if risk <= 0 or not (side * (candles.close - entry) >= risk).any():
            return None
        last = candles.iloc[-TRAIL_BARS:]
        wick = float(last.low.min() if side > 0 else last.high.max())
        return (max if side > 0 else min)(entry, wick - side * TRAIL_BUFFER)
    if kind.startswith("bounce2:"):
        first = float(kind.split(":", 1)[1])
        reached = side * (float(candles.high.max() if side > 0 else candles.low.min()) - first) >= 0
        return entry if reached else None
    way = side * (tp - entry)
    if way <= 0:
        return None
    best = float(candles.high.max() if side > 0 else candles.low.min())
    part = lock_part(side * (best - entry) / way)
    return None if part is None else entry + side * part * way


def half_lock(side: int, entry: float, best: float | None, current_sl: float) -> float | None:
    """Half-profit lock: from a best price of +HALF_FROM, the stop is at least entry + HALF_SHARE x the best gain. Only tightens; None = no change."""
    if side not in (-1, 1) or best is None:
        return None
    gain = side * (best - entry)
    if gain < HALF_FROM - 1e-9:
        return None
    new = entry + side * HALF_SHARE * gain
    return new if side * (new - current_sl) > 0.005 else None


def weak_stop(side: int, entry: float, levels: list[float], m15: pd.DataFrame, opened: int) -> float | None:
    """The stop behind a passed level where a closed candle since the entry lost momentum, or None. m15: closed candles (time in seconds), oldest first; opened: fill time in the same clock."""
    if not levels or not len(m15):
        return None
    atr = rules.atr14(m15)
    stops = []
    for i, c in m15[m15.time >= opened // 900 * 900].iterrows():
        if abs(c.close - c.open) > WEAK_BODY_ATR * atr[i]:
            continue
        wick = c.low if side > 0 else c.high
        stops += [v - side * WEAK_BUFFER for v in levels if side * (v - entry) > 0 and side * (c.close - v) > 0 and side * (wick - v) <= WEAK_NEAR]
    return (max if side > 0 else min)(stops) if stops else None


def lock_part(progress: float) -> float | None:
    """Where the stop goes, as a part of the way entry -> target, for the best part reached. None = not yet."""
    if progress >= TRAIL_FROM - 1e-9:
        return min(progress, TRAIL_TO) - TRAIL_GAP
    return 0.0 if progress >= BREAKEVEN_AT - 1e-9 else None
