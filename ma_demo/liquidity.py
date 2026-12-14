"""LIQ_M5, "Liquidity break 5m" (owner, 11 Dec 2026). A SEPARATE demo bot built from research/liquidity_breaks (the owner's liquidity research).

IDEA (a hypothesis, never observed: MT5 gold has no order book): stop-loss and breakout orders wait just beyond yesterday's high and low.
When price closes beyond that level, those orders fire and can push price further the same way.

RULE (research/liquidity_breaks/PLAN.md Part 2; entry changed 14 Dec 2026, owner):
- Yesterday = the previous broker (server) day with at least 120 five-minute candles. PDH / PDL = its high / low.
- BUY: the FIRST 15-minute candle of today that closes ABOVE PDH (its last 5-minute candle opening 01:00-21:55 server), only if today
  opened below PDH. Then the NEXT TWO 5-minute candles must each close green AND above PDH. If either does not, no BUY that day.
  SELL: mirror with PDL (red, below). At most one BUY and one SELL signal a day; one trade at a time.
- Entry right after the second of those candles closes. Stop = PDH - STOP_ATR x daily ATR (inside the old range, not at the obvious level).
  SELL: PDL + STOP_ATR x daily ATR. No trade when the stop is more than MAX_RISK_ATR x daily ATR away (the break already ran too far).
- Target = TARGET_R x the stop distance. No trailing. Anything still open is closed at DAY_END (server time).
- Daily ATR = 14-day Wilder ATR of the broker's daily candles up to yesterday.

RESULT OF THE TEST (reports/liquidity_breaks/REPORT.md): 2015-22: 1738 trades, 39% won, -1053 at 0.01 lot, lost in all 8 years; 16 Jul-11 Dec 2026: 88 trades, -144.
Independent check (reports/break_filter_validation): the continuation after a confirmed break was 61% in 2015-19 but only 51% in 2020-22.
ENTRY CHANGE 14 Dec 2026 (research/liquidity_entry_check): $ per trade, old -> new: 2015-19 -0.48 -> -0.33, 2020-22 -0.80 -> +0.08,
Jul-Dec 2026 -1.64 -> -1.06 (18 trades). Fewer trades, smaller losses; NOT shown profitable.
DEMO ONLY, on the owner's request, to watch the idea live."""
from __future__ import annotations

import pandas as pd

NAME = "LIQ_M5"
STOP_ATR = 0.25          # stop this many daily ATR back inside yesterday's range
MAX_RISK_ATR = 0.75      # skip when entry-to-stop is more than this many daily ATR
TARGET_R = 1.5           # target = 1.5 x the stop distance
MIN_DAY_CANDLES = 120    # a "full" broker day of 5-minute candles
WINDOW = (pd.Timedelta(hours=1), pd.Timedelta(hours=21, minutes=55))     # candle OPEN times that count (server)
DAY_END = pd.Timedelta(hours=23, minutes=50)                             # close anything still open (server)
FOLLOW = 2                                                               # 5-minute candles that must agree after the 15-minute close


def daily_atr(d1: pd.DataFrame, today: pd.Timestamp) -> float | None:
    """14-day Wilder ATR of the daily candles BEFORE today (server dates)."""
    if d1 is None or not len(d1):
        return None
    d = d1[pd.to_datetime(d1.time).dt.normalize() < today].sort_values("time")
    if len(d) < 15:
        return None
    pc = d.close.shift(1)
    tr = pd.concat([d.high - d.low, (d.high - pc).abs(), (d.low - pc).abs()], axis=1).max(axis=1)
    return float(tr.ewm(alpha=1 / 14, adjust=False).mean().iat[-1])


def day_state(m5: pd.DataFrame, as_of) -> dict | None:
    """Yesterday's high / low, today's first price and, for each side, today's first 15-minute close beyond them with the FOLLOW 5-minute candles
    after it, from CLOSED candles up to as_of (server time). state: none / waiting / failed / confirmed."""
    as_of = pd.Timestamp(as_of)
    x = m5[m5.time + pd.Timedelta(minutes=5) <= as_of]
    if not len(x):
        return None
    day = x.time.dt.normalize()
    today = as_of.normalize()
    t = x[day == today]
    n = day[day < today].value_counts()
    full = sorted(n[n >= MIN_DAY_CANDLES].index)
    if not len(t) or not full:
        return None
    y = x[day == full[-1]]
    pdh, pdl, first = float(y.high.max()), float(y.low.min()), float(t.open.iat[0])
    sod = t.time - today
    closes15 = t.time.dt.minute % 15 == 10                                  # this 5-minute candle's close is a 15-minute candle's close
    w = t[(sod >= WINDOW[0]) & (sod <= WINDOW[1]) & closes15]
    breaks = {}
    for side, level in ((1, pdh), (-1, pdl)):
        if side * (first - level) >= 0:
            breaks[side] = dict(counts=False)                              # today opened beyond it: no break on this side today
            continue
        hit = w[side * (w.close - level) > 0]
        b = breaks[side] = dict(counts=True, state="none", bar=None, close=None, signal_bar=None, signal_close=None)
        if not len(hit):
            continue
        b.update(bar=hit.time.iat[0], close=float(hit.close.iat[0]), state="waiting")
        nxt = t[t.time > b["bar"]].iloc[:FOLLOW]
        if ((side * (nxt.close - nxt.open) <= 0) | (side * (nxt.close - level) <= 0)).any():
            b["state"] = "failed"
        elif len(nxt) == FOLLOW:
            b.update(state="confirmed", signal_bar=nxt.time.iat[-1], signal_close=float(nxt.close.iat[-1]))
    return dict(today=today, yesterday=full[-1], pdh=pdh, pdl=pdl, first=first, last_bar=x.time.iat[-1], last_close=float(x.close.iat[-1]), breaks=breaks)


def setup(m5: pd.DataFrame, d1: pd.DataFrame, as_of, spread: float) -> dict:
    """The decision on the newest CLOSED 5-minute candle: dict(signal, side, entry, sl, tp, level, atr, why)."""
    no = lambda why, **kw: dict(signal=False, side=0, why=why, **kw)
    s = day_state(m5, as_of)
    if s is None:
        return no("not enough 5-minute candles for yesterday and today")
    atr = daily_atr(d1, s["today"])
    if atr is None or atr <= 0:
        return no("no daily ATR (fewer than 15 daily candles)")
    for side, level, word in ((1, s["pdh"], "above yesterday's high"), (-1, s["pdl"], "below yesterday's low")):
        b = s["breaks"][side]
        if not b["counts"] or b["state"] != "confirmed" or b["signal_bar"] != s["last_bar"]:
            continue
        entry = b["signal_close"] + (spread if side > 0 else 0.0)
        sl = level - side * STOP_ATR * atr
        risk = side * (entry - sl)
        if risk > MAX_RISK_ATR * atr:
            return no(f"15m close {word} {level:.2f} confirmed by two 5m candles at {b['signal_close']:.2f}, but the stop would be {risk:.2f} away (over {MAX_RISK_ATR} x daily ATR {atr:.2f}): no trade",
                      level=level, atr=atr)
        tp = entry + side * TARGET_R * risk
        return dict(signal=True, side=side, entry=entry, sl=round(sl, 2), tp=round(tp, 2), level=level, atr=atr,
                    why=f"liquidity break: first 15m close {word} {level:.2f} (close {b['close']:.2f}), next two 5m candles agree (last close {b['signal_close']:.2f}); stop {sl:.2f} ({STOP_ATR} x daily ATR {atr:.2f} inside), target {TARGET_R}R {tp:.2f}")
    return no(f"no new break: yesterday's high {s['pdh']:.2f}, low {s['pdl']:.2f}, last close {s['last_close']:.2f}", atr=atr)


def day_end_due(server_now, opened_server) -> bool:
    """True once the broker day of the entry has reached DAY_END (or is over)."""
    now, opened = pd.Timestamp(server_now), pd.Timestamp(opened_server)
    return now.normalize() > opened.normalize() or now - now.normalize() >= DAY_END
