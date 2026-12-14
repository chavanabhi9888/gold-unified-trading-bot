"""Target, stop and profit lock of the MA demo bot, version 3 (owner, 30 Nov 2026). NOT TESTED ON HISTORY (the owner chose not to run a backtest).

Levels: turning points of closed M5 and M15 candles of today and the 2 previous trading days. A turning low (high) is not above (below) any of the 3 candles on each side, so it is known only
        when the 3 candles after it have closed. Prices are Standard-account chart (bid) prices.
Nearest support = highest turning low under the price. Nearest resistance = lowest turning high over the price.
BUY : target 1.00 under the resistance, stop 1.00 under the support.
SELL: target 1.00 over the support, stop 1.00 over the resistance. A SELL closes at the Ask, so the spread is added to both.
No trade when a level is missing, the target is worth less than 3.00 from the entry, or the stop is more than 3 x ATR(14) away.
Profit lock: once the trade has been 3.00 in profit, the stop follows 2.00 behind the best price, never less than 0.50 in profit, and never moves back. (At exactly +3.00 this puts it at +1.00.)
All amounts are gold price units: 1.00 = about 1 USD at 0.01 lot."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

RUNNER_TRIGGER_R = 2.0
RUNNER_TP_NEAR_ATR = 0.25
RUNNER_TP_EXTENSION_ATR = 1.0
RUNNER_MAX_EXTENSIONS = 5
RUNNER_SL_ATR_BUFFER = 0.25

DAYS_BACK, WING = 2, 3
BUFFER, MIN_TARGET, MAX_STOP_ATR = 1.0, 3.0, 3.0
FALLBACK_R = 1.5                           # MA_M5: target when no level gives at least MIN_TARGET
MIN_STOP = 5.0                             # MA_M5 (owner, 3 Dec 2026): the stop is never nearer than this, even when support / resistance is closer
LOCK_START, LOCK_MIN, TRAIL = 3.5, 1.0, 2.5  # MA_M1: price units; start lowered from 4.0 to 3.5 by the owner on 3 Dec 2026
M5_LOCK_START, M5_LOCK_MIN, M5_TRAIL = 4.0, 1.0, 4.0  # MA_M5 (owner, 3 Dec 2026), price units: start at +4.00; at least +1.00; follow 4.00 behind the best price
M5_CANDLE_START, M5_CANDLE_GAP = 10.0, 10.0  # MA_M5 (owner, 9 Dec 2026, was +4.00 / 6.00: too quick for long moves): NOT price by price; once per completed M5 candle, after +10.00, the stop goes to the best candle extreme since entry minus 10.00
M5_SR_BLOCK = 4.0  # MA_M5 (owner, 7 Dec 2026): no SELL when a support (no BUY when a resistance) from the M5 or M15 turning points is closer than this to the entry; NOT tested on history
M5_TP_NEAR_R, M5_TP_EXTENSION_R = 0.25, 1.0  # extend TP by 1R when price enters the final 0.25R zone
ASSUMED_SPREAD = 0.26                      # used before the live quote is known (planning, dashboard, missed list); the order step uses the live spread
TOL = 1e-9


def turning_points(d: pd.DataFrame, column: str) -> pd.Series:
    """True where the low (high) is the lowest (highest) of itself and the WING candles on each side. The first and last WING candles are never True: they are not confirmed."""
    roll = d[column].rolling(2 * WING + 1, center=True, min_periods=2 * WING + 1)
    return d[column] == (roll.min() if column == "low" else roll.max())


def levels(m5: pd.DataFrame, as_of) -> tuple[list, list]:
    """(turning lows, turning highs) known at `as_of` (server time), from M5 and M15 candles that had closed by then."""
    as_of = pd.Timestamp(as_of)
    x = m5[m5.time + pd.Timedelta(minutes=5) <= as_of]
    if not len(x):
        return [], []
    m15 = x.set_index("time").resample("15min", label="left", closed="left").agg({"high": "max", "low": "min"}).dropna().reset_index()
    m15 = m15[m15.time + pd.Timedelta(minutes=15) <= as_of].reset_index(drop=True)
    days = sorted(set(x.time.dt.date))[-(DAYS_BACK + 1):]
    lows, highs = [], []
    for d in (x.reset_index(drop=True), m15):
        recent = d.time.dt.date >= days[0]
        lows += [float(v) for v in d.low[turning_points(d, "low") & recent]]
        highs += [float(v) for v in d.high[turning_points(d, "high") & recent]]
    return lows, highs


def nearest(lows: list, highs: list, price: float) -> tuple[float | None, float | None]:
    support = max((v for v in lows if v < price), default=None)
    resistance = min((v for v in highs if v > price), default=None)
    return support, resistance


# OWNER'S OWN LEVELS (8 Dec 2026): the owner types 15-minute support / resistance prices on the dashboard (Levels tab). While they are fresh they REPLACE the bot's levels for the 4.00 entry block of
# MA_M1 and MA_M5 (nothing else: stops, targets and patterns keep the bot's levels). They are used until the owner changes or removes them. Missing, unreadable or far from the price: the bot's own levels.
MANUAL_LEVELS = Path(__file__).resolve().parents[1] / "data" / "manual_levels.json"
MANUAL_MAX_AWAY = 0.05                             # a price farther than 5% from the market is a typing mistake (or very old) and is ignored


def manual_levels(now_utc, price: float, path: Path | None = None) -> list[float]:
    """The owner's latest typed levels near the price (sorted), or []. No expiry (owner, 8 Dec 2026): used until the next update."""
    try:
        saved = json.loads(Path(path or MANUAL_LEVELS).read_text(encoding="utf-8"))
        return sorted(float(v) for v in saved["levels"] if abs(float(v) - price) <= MANUAL_MAX_AWAY * price)
    except (OSError, ValueError, KeyError, TypeError):
        return []


def block_levels(now_utc, price: float, support: float | None, resistance: float | None, path: Path | None = None) -> tuple[float | None, float | None, bool]:
    """(support, resistance, owner's?) to use for the entry block. With the owner's levels: the nearest one below the price is the support, the nearest above the resistance (None when there is none on a side)."""
    mine = manual_levels(now_utc, price, path)
    if not mine:
        return support, resistance, False
    s, r = nearest(mine, mine, price)
    return s, r, True


def near_level(side: int, price: float, support: float | None, resistance: float | None) -> str | None:
    """MA_M5 (owner, 7 Dec 2026): a SELL straight into a support (a BUY straight into a resistance) is refused. Levels are the M5 and M15 turning points of `levels`.
    Returns the reason text, or None when the way is clear (or there is no level)."""
    level, word = (support, "support") if side < 0 else (resistance, "resistance")
    if level is None:
        return None
    gap = (price - level) if side < 0 else (level - price)
    return f"{word} {level:.2f} is only {gap:.2f} away (less than {M5_SR_BLOCK:g})" if gap < M5_SR_BLOCK - TOL else None


# MA 1m and MA_S1 entry check (owner, 8 Dec 2026): NOT TESTED ON HISTORY. A crossover is refused when
#  (1) the 1-minute move is against it: one of the last M1_BIG_CANDLES closed candles is a big candle against the trade (body of at least M1_BIG_BODY_ATR x ATR14), or the last M1_DRIFT_CANDLES candles
#      moved at least M1_DRIFT_ATR x ATR14 against it;
#  (2) a reversal pattern against it sits at the nearest M5 / M15 support (SELL) or resistance (BUY): a hammer (shooting star at a resistance) or a double bottom W (double top M) on the 1-minute candles.
M1_BIG_BODY_ATR, M1_BIG_CANDLES, M1_DRIFT_ATR, M1_DRIFT_CANDLES = 1.5, 5, 3.0, 10
M1_PATTERN_ZONE, M1_PATTERN_LOOKBACK, M1_PATTERN_RECENT, M1_DOUBLE_TOL_ATR = 3.0, 30, 5, 0.5


def m1_against_trend(d: pd.DataFrame, side: int) -> str | None:
    """d = CLOSED M1 candles up to and including the cross candle. Reason text when the 1-minute move is against `side` (BUY = 1, SELL = -1), else None."""
    if len(d) < M1_DRIFT_CANDLES + 15:
        return None
    atr = float(m1_atr(d).iat[-1])
    if atr <= TOL:
        return None
    for _, c in d.iloc[-M1_BIG_CANDLES:].iterrows():
        body = side * (float(c.close) - float(c.open))
        if body <= -M1_BIG_BODY_ATR * atr:
            return f"a big {'sell' if side > 0 else 'buy'} candle of {abs(body):.2f} (more than {M1_BIG_BODY_ATR:g} x ATR {atr:.2f}) is against the {'BUY' if side > 0 else 'SELL'}"
    drift = side * (float(d.close.iat[-1]) - float(d.close.iat[-1 - M1_DRIFT_CANDLES]))
    if drift <= -M1_DRIFT_ATR * atr:
        return f"the last {M1_DRIFT_CANDLES} candles moved {abs(drift):.2f} (more than {M1_DRIFT_ATR:g} x ATR {atr:.2f}) against the {'BUY' if side > 0 else 'SELL'}"
    return None


def _wick_candle(c, up: bool, atr: float) -> bool:
    """Hammer (up=True: long lower wick) or shooting star (up=False: long upper wick): wick at least 60% of the range, body at most 35%, range at least half an ATR."""
    rng = float(c.high - c.low)
    if rng < 0.5 * atr or rng <= TOL:
        return False
    body = abs(float(c.close - c.open))
    wick = (min(float(c.open), float(c.close)) - float(c.low)) if up else (float(c.high) - max(float(c.open), float(c.close)))
    return wick >= 0.6 * rng and body <= 0.35 * rng


def _swings(d: pd.DataFrame, column: str) -> list:
    """Turning points of the last M1_PATTERN_LOOKBACK candles: the extreme of itself and 2 candles on each side (the newest 2 candles are not confirmed yet)."""
    x = d.iloc[-M1_PATTERN_LOOKBACK:].reset_index(drop=True)
    roll = x[column].rolling(5, center=True, min_periods=5)
    hit = x[column] == (roll.min() if column == "low" else roll.max())
    return [(int(i), float(x[column].iat[i])) for i in x.index[hit]]


def m1_pattern(d: pd.DataFrame, side: int, support: float | None, resistance: float | None) -> str | None:
    """A reversal pattern AGAINST `side` at the nearest M5 / M15 level, on closed M1 candles: for a SELL a hammer or a W (double bottom) at the support, for a BUY a shooting star or an M (double top) at the resistance.
    'At the level' = the candle's low (SELL) / high (BUY) within M1_PATTERN_ZONE of it. Returns the reason text, or None."""
    level = support if side < 0 else resistance
    if level is None or len(d) < M1_PATTERN_LOOKBACK:
        return None
    atr = float(m1_atr(d).iat[-1])
    if atr <= TOL:
        return None
    col = "low" if side < 0 else "high"
    near = lambda v: abs(v - level) <= M1_PATTERN_ZONE
    for _, c in d.iloc[-M1_PATTERN_RECENT:].iterrows():
        if near(float(c[col])) and _wick_candle(c, up=side < 0, atr=atr):
            return f"a {'hammer' if side < 0 else 'shooting star'} candle formed at the {'support' if side < 0 else 'resistance'} {level:.2f}"
    pts = [p for p in _swings(d, col) if near(p[1])]
    tol = max(M1_DOUBLE_TOL_ATR * atr, 0.3)
    x = d.iloc[-M1_PATTERN_LOOKBACK:].reset_index(drop=True)
    for a in range(len(pts)):
        for b in range(a + 1, len(pts)):
            if pts[b][0] - pts[a][0] < 4 or abs(pts[b][1] - pts[a][1]) > tol:
                continue
            ext = float(x.low.min()) if side < 0 else float(x.high.max())                 # the two turns are the extreme of the whole window (no deeper low / higher high)
            if abs(ext - pts[a][1]) > tol and abs(ext - pts[b][1]) > tol:
                continue
            mid = x.iloc[pts[a][0]:pts[b][0] + 1]                                         # a real bounce between the two turns: at least 2 x ATR
            bounce = float(mid.high.max()) - pts[b][1] if side < 0 else pts[b][1] - float(mid.low.min())
            if bounce >= 2 * atr:
                return f"a {'W (double bottom)' if side < 0 else 'M (double top)'} formed at the {'support' if side < 0 else 'resistance'} {level:.2f}"
    return None


def m1_entry_check(d: pd.DataFrame, side: int, support: float | None, resistance: float | None) -> str | None:
    """MA 1m / MA_S1 (owner, 8 Dec 2026): the reason a crossover is refused, or None."""
    return m1_against_trend(d, side) or m1_pattern(d, side, support, resistance)


M1_MIN_ADX15, ADX_SPAN = 25.0, 14                 # MA 1m (owner, 10 Dec 2026) and MA 1m scalp (owner, 11 Dec 2026): no entry in a flat market = ADX(14) of the last finished 15-minute candle under 25 (research/ma_any_of_three: loses less in all 4 tests, still a loss)


def adx15(d: pd.DataFrame) -> float | None:
    """ADX(14) of the last 15-minute candle finished when the last M1 candle of d closed (15-minute candles built from d; None when too few)."""
    if len(d) < 2:
        return None
    end = d.time.iat[-1] + pd.Timedelta(minutes=1)
    h = d.set_index("time")[["high", "low", "close"]].resample("15min").agg({"high": "max", "low": "min", "close": "last"}).dropna()
    h = h[h.index + pd.Timedelta(minutes=15) <= end]
    if len(h) < 3 * ADX_SPAN:
        return None
    up, down = h.high.diff(), -h.low.diff()
    plus = up.where((up > down) & (up > 0), 0.0)
    minus = down.where((down > up) & (down > 0), 0.0)
    tr = pd.concat([h.high - h.low, (h.high - h.close.shift()).abs(), (h.low - h.close.shift()).abs()], axis=1).max(axis=1)
    sm = lambda x: x.ewm(alpha=1 / ADX_SPAN, adjust=False).mean()
    a = sm(tr)
    p, m = sm(plus) / a, sm(minus) / a
    return float(sm((100 * (p - m).abs() / (p + m)).fillna(0.0)).iat[-1])


def m1_flat(d: pd.DataFrame) -> str | None:
    """MA 1m and MA 1m scalp: the reason a crossover is refused as a flat market, or None (always None when M1_MIN_ADX15 is 0)."""
    if M1_MIN_ADX15 <= 0:
        return None
    a = adx15(d)
    if a is None:
        return "15-minute ADX cannot be measured (too few candles)"
    return f"flat market: 15-minute ADX {a:.1f} is under {M1_MIN_ADX15:g}" if a < M1_MIN_ADX15 else None


def h1_trend(m5: pd.DataFrame, as_of) -> int:
    """1-hour trend known at `as_of` (server time), from the closed M5 candles: +1 when the last closed 1-hour close is above its EMA 50, -1 when below, 0 when there are fewer than 50 hours."""
    as_of = pd.Timestamp(as_of)
    five = m5[m5.time + pd.Timedelta(minutes=5) <= as_of].set_index("time").close.astype(float)
    h = five.resample("60min").last().dropna()
    h = h[h.index + pd.Timedelta(minutes=60) <= as_of]
    if len(h) < 50:
        return 0
    ema = float(h.ewm(span=50, adjust=False).mean().iat[-1])
    return 1 if float(h.iat[-1]) > ema else -1 if float(h.iat[-1]) < ema else 0


# MA_M5 "Reel" rules (owner, 8 Dec 2026, taken from the Lab Reel bot; NOT TESTED ON HISTORY here; the London-session version of the idea failed in research/ema_pivot_reel):
#  - entries only when the cross candle closes inside the Asia + New York window: not from 07:00 to 16:00 UTC, and not on a Friday from 20:30 UTC; an open trade is closed at 07:00 UTC (and on Friday at 20:30 UTC)
#  - BUY only when the close is above the daily pivot P, SELL only when it is below (Traditional pivots of the previous trading day of the broker server)
#  - the daily pivots P, R1-R3, S1-S3 are added to the support / resistance levels (so the target can be the next pivot)
#  - stop = beyond the last M5_SWING_CANDLES-candle swing + M5_SWING_ATR x ATR, at least M5_MIN_ATR_STOP x ATR; the target must give at least 1R, otherwise 1.5 x the stop
M5_SWING_CANDLES, M5_SWING_ATR, M5_MIN_ATR_STOP = 10, 0.1, 0.5
REEL_NO_ENTRY_FROM, REEL_NO_ENTRY_TO, REEL_FRIDAY_END = 7 * 60, 16 * 60, 20 * 60 + 30      # UTC minutes of the day
PIVOT_MIN_CANDLES = 120                                                                      # 600 one-minute candles = 120 M5 candles for the previous day to count


def pivots(m5: pd.DataFrame, as_of) -> dict | None:
    """Traditional daily pivots from the previous trading day of the broker server (the latest earlier day with at least PIVOT_MIN_CANDLES M5 candles); None when there is none.
    m5 = closed M5 candles (naive server time, high / low / close)."""
    as_of = pd.Timestamp(as_of)
    x = m5[m5.time + pd.Timedelta(minutes=5) <= as_of]
    prior = x[x.time < as_of.normalize()]
    if prior.empty:
        return None
    day = prior.time.dt.normalize()
    counts = day.value_counts()
    full = [d for d, n in counts.items() if n >= PIVOT_MIN_CANDLES]
    if not full:
        return None
    one = prior[day == max(full)]
    h, l, c = float(one.high.max()), float(one.low.min()), float(one.close.iloc[-1])
    p = (h + l + c) / 3.0
    return dict(P=p, R1=2 * p - l, S1=2 * p - h, R2=p + (h - l), S2=p - (h - l), R3=h + 2 * (p - l), S3=l - 2 * (h - p))


def pivot_side(side: int, price: float, pv: dict | None) -> str | None:
    """Reason text when the close is on the wrong side of the daily pivot P (BUY needs it above, SELL below), or when there is no pivot; None when fine."""
    if pv is None:
        return "no daily pivot yet (no full previous day)"
    if side > 0 and price <= pv["P"]:
        return f"BUY needs the close above the daily pivot {pv['P']:.2f} (close {price:.2f})"
    if side < 0 and price >= pv["P"]:
        return f"SELL needs the close below the daily pivot {pv['P']:.2f} (close {price:.2f})"
    return None


def reel_session(close_utc) -> str | None:
    """Reason text when a cross candle that closes at `close_utc` (UTC) is outside the Asia + New York window, else None."""
    m = close_utc.hour * 60 + close_utc.minute
    if REEL_NO_ENTRY_FROM <= m < REEL_NO_ENTRY_TO:
        return "London hours (07:00-16:00 UTC): no entry"
    if close_utc.weekday() == 4 and m >= REEL_FRIDAY_END:
        return "Friday after 20:30 UTC: no entry"
    return None


def reel_close_due(now_utc, opened_utc) -> str | None:
    """Reason text when an open MA_M5 trade must be closed now: at 07:00 UTC (a trade opened inside the window) or from 20:30 UTC on Friday."""
    m = now_utc.hour * 60 + now_utc.minute
    if now_utc.weekday() == 4 and m >= REEL_FRIDAY_END:
        return "Friday 20:30 UTC close"
    om = opened_utc.hour * 60 + opened_utc.minute
    if REEL_NO_ENTRY_FROM <= m < REEL_NO_ENTRY_TO and not (REEL_NO_ENTRY_FROM <= om < REEL_NO_ENTRY_TO):
        return "London open 07:00 UTC close"
    return None


def levels_pivots(m5: pd.DataFrame, as_of) -> tuple[list, list, dict | None]:
    """sr.levels plus the daily pivots P, R1-R3, S1-S3 in both lists (the pivot P too); also returns the pivots."""
    lows, highs = levels(m5, as_of)
    pv = pivots(m5, as_of)
    if pv:
        extra = [float(v) for v in pv.values()]
        lows, highs = list(lows) + extra, list(highs) + extra
    return lows, highs, pv


def swing_level(m5: pd.DataFrame, as_of, side: int) -> float | None:
    """The lowest low (BUY) / highest high (SELL) of the last M5_SWING_CANDLES closed M5 candles."""
    x = m5[m5.time + pd.Timedelta(minutes=5) <= pd.Timestamp(as_of)].tail(M5_SWING_CANDLES)
    if len(x) < M5_SWING_CANDLES:
        return None
    return float(x.low.min()) if side > 0 else float(x.high.max())


def plan(side: int, bid: float, spread: float, support: float | None, resistance: float | None, atr: float, swing: float | None = None) -> dict:
    """The MA_M5 stop and target of a trade entered now. Owner, 3 Dec 2026: support and resistance never refuse a crossover any more; they only shape the stop and target.
    Stop  : BUFFER beyond the level behind the entry, never nearer than MIN_STOP, never farther than 3 x ATR (or MIN_STOP); MIN_STOP when there is no level.
    Target: BUFFER before the level ahead; when there is none, or it gives less than MIN_TARGET, FALLBACK_R x the stop."""
    entry = bid + spread if side > 0 else bid
    extra = spread if side < 0 else 0.0                                            # a SELL closes at the Ask
    behind, ahead = (support, resistance) if side > 0 else (resistance, support)
    limit = max(MAX_STOP_ATR * atr, MIN_STOP)
    risk, stop_why = MIN_STOP, "minimum stop"
    if swing is not None and atr > 0:                                                  # Reel stop: beyond the last 10-candle swing (a SELL stop is hit on the Ask)
        level = swing - side * M5_SWING_ATR * atr + extra
        risk, stop_why = max(side * (entry - level), M5_MIN_ATR_STOP * atr), f"beyond the {M5_SWING_CANDLES}-candle swing"
        if risk > MAX_STOP_ATR * atr:
            risk, stop_why = MAX_STOP_ATR * atr, f"{MAX_STOP_ATR:g} x ATR cap (the swing is farther)"
    elif behind is not None:
        level = behind - side * BUFFER + extra
        distance = side * (entry - level)
        if distance > limit:
            risk, stop_why = limit, "3 x ATR cap (the level is farther)"
        elif distance >= MIN_STOP:
            risk, stop_why = distance, "beyond the level"
    reward, target_why = None, "before the level"
    if ahead is not None:
        reward = side * (ahead - side * BUFFER + extra - entry)
    if reward is None or reward < max(MIN_TARGET, risk if swing is not None else 0.0) - TOL:
        reward, target_why = FALLBACK_R * risk, f"{FALLBACK_R:g} x the stop (no level with room)"
    sl, tp = entry - side * risk, entry + side * reward
    return dict(ok=True, support=support, resistance=resistance, entry=entry, sl=round(sl, 2), tp=round(tp, 2), reward=reward, risk=risk,
                why=f"stop {risk:.2f} ({stop_why}), target {reward:.2f} ({target_why})")


# MA_M1 EXIT IN USE (owner, 4 Dec 2026): first stop 6.00 and no fixed target (configuration); once +5.00, the stop goes to +1.00. Then every closed M1 candle first picks one of two exits,
# so an open trade can switch between them:
#   LINE  (strong move)  the move of the last 20 candles is at least 0.35 efficient in the trade direction AND ATR(14) is at least its 240-candle median: BUY 3.00 below EMA 9, SELL 3.00 above EMA 21.
#   TREND (otherwise)    trend and volume: trend over = close; volume at least the 20-candle average = 0.25 x ATR behind EMA 21; lower volume = 3.00 behind the best price.
# Switching did NOT beat either exit alone on 2015-2022 (research/ma_dynamic_exit). m1_target_trail, lock_stop and the runner functions below no longer manage MA_M1 trades.
M1_ARM, M1_FIRST_LOCK, M1_LINE_GAP, M1_LINE_SPAN = 5.0, 1.0, 3.0, {1: 9, -1: 21}
# MA_S1 (MA 1m scalp, owner, 7 Dec 2026): same EMA 9/21 entry; stop 2.50 from the fill, target 4.00; fast profit lock +1/+2/+3 below (7 Dec 2026 change) (never back). 60-candle limit as MA_M1.
S1_STOP, S1_TARGET = 2.5, 4.0
# MA_M1 profit ladder (owner, 7 Dec 2026, "book profit, positive exit only"): when the BEST price has moved +3 / +5 / +7 / +10 from the fill the stop is moved to at least +0.3 / +1.5 / +3.5 / +6.0;
# beyond +10 it keeps 60% of the best gain. It only ever tightens; the +5 first lock and the EMA line / trend and volume exits still apply on top (the highest stop wins).
M1_LADDER, M1_LADDER_AFTER, M1_LADDER_KEEP = ((3.0, 0.3), (5.0, 1.5), (7.0, 3.5), (10.0, 6.0)), 10.0, 0.6


# MA_M1 and MA_S1 quick exit (owner, 9 Dec 2026: "no +1 in time: close it"; 90 s for MA 1m, 45 s for the scalp): once QUICK_S have passed since the fill, a trade whose best price never reached +QUICK_GAIN is closed at market.
# The scalp value is 42 so that the 3-second checks of the same minute reach it (about 45 s; later if the bot is between two checks). Replaces the 5-minute stalled-trade rule of 8 Dec.
# Ticks of the real demo trades to 9 Dec: MA_M1 (90 s) -42 -> +37, MA_S1 (45 s) -22 -> +4; but some trades that later ran far are closed too (6 of 31 at 90 s). In-sample, a few days only.
# MA_M1 quick exit OFF (owner, 11 Dec 2026, "version B"): MA_M1 keeps only the -6 stop and the 60-candle close. research/ma1_exit_4way, real ticks 1 Sep - 29 Nov 2026, 1740 entries:
# live rules -516 -> version B -389 (better in both halves, still a loss; worst drawdown 617 vs 567). MA_S1 keeps its 42-second quick exit.
QUICK_S, QUICK_GAIN = {"MA_S1": 42.0}, 1.0


def quick_exit(strategy: str, held_s: float | None, best_gain: float) -> bool:
    return strategy in QUICK_S and held_s is not None and held_s >= QUICK_S[strategy] and best_gain < QUICK_GAIN - TOL


def m1_ladder_gain(gain: float):
    """Stop position (price units from the fill, + = in profit) for the best gain so far, or None under the first step."""
    lock = None
    for level, stop in M1_LADDER:
        if gain >= level - TOL:
            lock = stop
    if lock is not None and gain > M1_LADDER_AFTER + TOL:
        lock = max(lock, gain * M1_LADDER_KEEP)
    return lock
# MA_S1 fast profit lock (owner, 7 Dec 2026): when the BEST price has moved +1 / +2 / +3 from the fill the stop is moved to 0 (no loss) / +1 / +2 from the fill; from +3 on it follows 1.00 behind the best price. Never back.
S1_LOCKS, S1_FOLLOW_FROM, S1_FOLLOW_GAP = ((1.5, -0.5), (2.0, 1.5), (3.0, 2.5)), 2.0, 0.5   # owner, 8 Dec 2026: best +1.5 -> stop -0.5; +2 -> +1.5; +3 -> +2.5; +3.5 -> +3.0 (from +2.0 the stop is 0.5 behind the best price)


def s1_lock_gain(gain: float):
    """Stop position (price units from the fill, + = in profit) for a best gain, or None while the best gain is under the first step."""
    lock = None
    for level, stop in S1_LOCKS:
        if gain >= level - TOL:
            lock = stop
    if lock is not None and gain >= S1_FOLLOW_FROM - TOL:
        lock = max(lock, gain - S1_FOLLOW_GAP)
    return lock
# MA_S1 (owner, 8 Dec 2026): while the 1-minute trend still favours the trade the stop is NOT put close to the price: it stays at least S1_TREND_GAP (1.50) behind the best price (the fast lock above is used only
# when the trend does not favour the trade, or is unknown). Never back.
S1_TREND_GAP = 1.5


# MA_S1 (owner, 8 Dec 2026): wait before moving the stop. For the first S1_HOLD_S seconds after the fill the stop stays at the first stop (-2.50) and the target stays, unless the best price has reached
# S1_HOLD_BREAK (+3.00): then the normal lock starts at once. Replay of 10 days: waiting 8 minutes alone was +33 better than moving at once; with the +3.00 exception it was about equal (-2). Owner chose the exception.
S1_HOLD_S, S1_HOLD_BREAK = 480.0, 3.0


def s1_waiting(held_s: float | None, best_gain: float) -> bool:
    """True while the MA_S1 stop must not be moved yet (held_s = seconds since the fill; None = unknown, then no waiting)."""
    return held_s is not None and held_s < S1_HOLD_S and best_gain < S1_HOLD_BREAK - TOL


def s1_trend_with(d: pd.DataFrame, side: int) -> bool:
    """d = CLOSED M1 candles (oldest first, needs close). True when EMA 9 is on the trade's side of EMA 21 and the last close is beyond EMA 21 (the trend test of the MA 1m exit). Too few candles: False."""
    if len(d) < 30:
        return False
    close = d.close.astype(float)
    fast, slow = float(close.ewm(span=9, adjust=False).mean().iat[-1]), float(close.ewm(span=21, adjust=False).mean().iat[-1])
    return bool(side * (fast - slow) > 0 and side * (float(close.iat[-1]) - slow) > 0)


def s1_trend_lock(gain: float) -> float:
    """Stop position (from the fill) while the trend favours the trade: S1_TREND_GAP behind the best gain."""
    return gain - S1_TREND_GAP


# MA_S1 extra entry rule (owner, 7 Dec 2026): while an MA_S1 trade is open, a new crossover is NOT opened when the volume is very weak AND the market is sideways.
# very weak = the cross candle's tick volume is below S1_WEAK_VOL x the average of the 20 candles before it; sideways = efficiency of the last 20 closed candles (|net move| / path) below S1_SIDEWAYS_EFF.
S1_WEAK_VOL, S1_SIDEWAYS_EFF, S1_QUIET_CANDLES = 0.5, 0.25, 20


def s1_quiet(d: pd.DataFrame) -> dict:
    """d = CLOSED M1 candles up to and including the cross candle (oldest first; needs close, tick_volume). block = weak volume AND sideways. Too little data: no block."""
    if len(d) < S1_QUIET_CANDLES + 2:
        return dict(block=False, weak=False, sideways=False, vol_ratio=None, efficiency=None)
    vol = (d.tick_volume if "tick_volume" in d else d.volume).astype(float)
    avg = float(vol.iloc[-S1_QUIET_CANDLES - 1:-1].mean())
    ratio = float(vol.iat[-1]) / avg if avg > TOL else 1.0
    last = d.close.astype(float).iloc[-S1_QUIET_CANDLES - 1:]
    path = float(last.diff().abs().sum())
    eff = abs(float(last.iat[-1] - last.iat[0])) / path if path > TOL else 0.0
    weak, side = ratio < S1_WEAK_VOL, eff < S1_SIDEWAYS_EFF
    return dict(block=bool(weak and side), weak=bool(weak), sideways=bool(side), vol_ratio=round(ratio, 3), efficiency=round(eff, 3))
M1_LOOSE_ATR, M1_WEAK_BEHIND, M1_VOLUME_CANDLES = 0.25, 3.0, 20
M1_STRONG_EFFICIENCY, M1_EFFICIENCY_CANDLES, M1_ATR_MEDIAN_CANDLES = 0.35, 20, 240
M1_MODE_NAMES = {"LINE": "EMA line", "TREND": "Trend + volume"}


def m1_atr(d: pd.DataFrame) -> pd.Series:
    pc = d.close.astype(float).shift(1)
    return pd.concat([d.high - d.low, (d.high - pc).abs(), (d.low - pc).abs()], axis=1).max(axis=1).ewm(alpha=1 / 14, adjust=False).mean()


def m1_mode(d: pd.DataFrame, side: int) -> str:
    """LINE or TREND from CLOSED M1 candles (oldest first). Too few candles to know the usual ATR: TREND."""
    close = d.close.astype(float)
    if len(close) < M1_ATR_MEDIAN_CANDLES:
        return "TREND"
    last = close.iloc[-M1_EFFICIENCY_CANDLES - 1:]
    path = float(last.diff().abs().sum())
    efficiency = side * float(last.iat[-1] - last.iat[0]) / path if path > TOL else 0.0
    atr = m1_atr(d)
    return "LINE" if efficiency >= M1_STRONG_EFFICIENCY and float(atr.iat[-1]) >= float(atr.iloc[-M1_ATR_MEDIAN_CANDLES:].median()) - TOL else "TREND"


def m1_exit_step(d: pd.DataFrame, side: int, entry: float, best: float) -> dict:
    """What the newest CLOSED M1 candle asks for: {mode, exit, stop, why}. d needs high, low, close, tick_volume, oldest first.
    The caller only ever tightens the stop and ignores a stop the price has already passed."""
    mode, close = m1_mode(d, side), d.close.astype(float)
    if mode == "LINE":
        span = M1_LINE_SPAN[side]
        return dict(mode=mode, exit=False, stop=float(close.ewm(span=span, adjust=False).mean().iat[-1]) - side * M1_LINE_GAP, why=f"EMA line: {M1_LINE_GAP:g} beyond EMA {span}")
    fast = float(close.ewm(span=9, adjust=False).mean().iat[-1])
    slow = float(close.ewm(span=21, adjust=False).mean().iat[-1])
    if not (side * (fast - slow) > 0 and side * (float(close.iat[-1]) - slow) > 0):
        return dict(mode=mode, exit=True, stop=None, why="trend and volume: the 1-minute trend is over")
    volume = d.tick_volume.astype(float)
    if float(volume.iat[-1]) >= float(volume.iloc[-M1_VOLUME_CANDLES:].mean()):
        return dict(mode=mode, exit=False, stop=slow - side * M1_LOOSE_ATR * float(m1_atr(d).iat[-1]), why="trend and volume: behind EMA 21")
    return dict(mode=mode, exit=False, stop=entry + side * (side * (best - entry) - M1_WEAK_BEHIND), why=f"trend and volume: low volume, {M1_WEAK_BEHIND:g} behind the best")


M1_NEAR_TARGET, M1_FLOOR_NEAR, M1_FLOOR_HIT, M1_FOLLOW = 0.75, 2.0, 1.0, 3.0     # MA_M1 (owner, 4 Dec 2026): move target and stop together near the target


def m1_target_trail(side: int, entry: float, target_dist: float, best: float, current_sl: float, current_tp: float) -> tuple[float, float] | None:
    """MA_M1, once the best price is within 0.75 of the target (T = the first target distance): the target moves 3.00 beyond the best price and the stop locks T - 2.00;
    when T itself has been reached the stop locks T - 1.00, and then follows 3.00 behind the best price. Nothing ever moves back. None while the price is not near the target."""
    gain = side * (best - entry)
    if target_dist <= 0 or gain < target_dist - M1_NEAR_TARGET - TOL:
        return None
    locked = target_dist - M1_FLOOR_NEAR if gain < target_dist - TOL else max(target_dist - M1_FLOOR_HIT, gain - M1_FOLLOW)
    sl = entry + side * locked
    tp = entry + side * (max(gain, target_dist) + M1_FOLLOW)
    sl = sl if side * (sl - current_sl) > 0.005 else current_sl
    tp = tp if side * (tp - current_tp) > 0.005 else current_tp
    return sl, tp


def lock_stop(side: int, entry: float, best: float, current_sl: float) -> float | None:
    """The new stop of the profit lock, or None when the stop stays. best = the best closing-side price seen since entry (Bid for a BUY, Ask for a SELL)."""
    gain = side * (best - entry)
    if gain < LOCK_START - TOL:
        return None
    new = entry + side * max(LOCK_MIN, gain - TRAIL)
    return new if side * (new - current_sl) > 0.005 else None



def lock_stop_r(side: int, entry: float, best: float, current_sl: float, risk: float) -> float | None:
    """MA_M5 trailing stop, in price units (owner, 3 Dec 2026; it was measured in R before, the name is kept for the caller). Once the best price is +4.00, the stop is at least +1.00
    and follows 4.00 behind the best price. The result can only tighten the stop in the trade direction. risk (the first stop distance) only has to be positive."""
    if side not in (-1, 1) or risk <= TOL:
        return None
    gain = side * (best - entry)
    if gain < M5_LOCK_START - TOL:
        return None
    new = entry + side * max(M5_LOCK_MIN, gain - M5_TRAIL)
    return new if side * (new - current_sl) > 0.005 else None


def lock_stop_candle(side: int, entry: float, extreme: float | None, current_sl: float) -> float | None:
    """MA_M5 candle trail (owner, 7 Dec 2026). extreme = highest high (BUY) / lowest low (SELL) of the COMPLETED M5 candles that opened after the entry.
    Once that extreme is M5_CANDLE_START from the entry the stop is at least +1.00 and sits M5_CANDLE_GAP behind the extreme. Only tightens; None = no change."""
    if side not in (-1, 1) or extreme is None:
        return None
    gain = side * (extreme - entry)
    if gain < M5_CANDLE_START - TOL:
        return None
    new = entry + side * max(M5_LOCK_MIN, gain - M5_CANDLE_GAP)
    return new if side * (new - current_sl) > 0.005 else None


M5_HALF_FROM, M5_HALF_SHARE = 10.0, 0.5        # MA_M5 (owner, 10 Dec 2026): once the best price is +10.00 from the entry, the stop is at least entry + half of the best gain (research/ma_m5_stop_lock: better in both periods, about +0.29 a trade)


def m5_half_lock(side: int, entry: float, best: float | None, current_sl: float) -> float | None:
    """MA_M5 half-profit lock, on top of the candle trail. best = best price since the entry. Only tightens; None = no change."""
    if side not in (-1, 1) or best is None:
        return None
    gain = side * (best - entry)
    if gain < M5_HALF_FROM - TOL:
        return None
    new = entry + side * M5_HALF_SHARE * gain
    return new if side * (new - current_sl) > 0.005 else None


def m5_pause_after_cross(paused: bool, cross: int, side: int) -> bool:
    """Opposite M5 cross pauses management; a fresh same-direction cross resumes it."""
    if cross == -side:
        return True
    if cross == side:
        return False
    return paused


def m5_tp_extension(side: int, tp: float, price: float, risk: float,
                     previous_gap: float | None) -> float | None:
    """Return a TP extended by 1R only when price newly enters the final 0.25R zone.

    `previous_gap` is the prior active-check distance to TP in R-price units.
    None allows a first check already inside the near zone to trigger once.
    """
    if side not in (-1, 1) or risk <= TOL:
        return None
    gap = side * (tp - price)
    threshold = M5_TP_NEAR_R * risk
    entered_zone = previous_gap is None or previous_gap > threshold + TOL
    if entered_zone and 0.0 <= gap <= threshold + TOL:
        return tp + side * M5_TP_EXTENSION_R * risk
    return None


def runner_trend(d: pd.DataFrame, side: int) -> dict:
    """Evaluate runner direction using completed M1 candles only.

    Requires EMA9/EMA21 alignment, EMA21 slope in the trade direction,
    close on the correct side of EMA21, and no opposite crossover on the
    latest completed candle. The caller is responsible for excluding the
    currently-forming candle.
    """
    if side not in (-1, 1) or d is None or len(d) < 22:
        return dict(strong=False, atr=None, ema21=None, bar=None, why="insufficient M1 candles or invalid side")
    x = d.sort_values("time").reset_index(drop=True) if "time" in d else d.reset_index(drop=True)
    close = pd.to_numeric(x["close"], errors="coerce")
    high = pd.to_numeric(x["high"], errors="coerce")
    low = pd.to_numeric(x["low"], errors="coerce")
    if close.isna().any() or high.isna().any() or low.isna().any():
        return dict(strong=False, atr=None, ema21=None, bar=None, why="invalid OHLC data")
    fast = close.ewm(span=9, adjust=False).mean()
    slow = close.ewm(span=21, adjust=False).mean()
    diff = fast - slow
    prev_diff = float(diff.iat[-2])
    last_diff = float(diff.iat[-1])
    aligned = side * last_diff > 0
    slope_ok = side * float(slow.iat[-1] - slow.iat[-2]) > 0
    close_ok = side * float(close.iat[-1] - slow.iat[-1]) > 0
    opposite_cross = (side > 0 and last_diff < 0 <= prev_diff) or (side < 0 and last_diff > 0 >= prev_diff)
    prev_close = close.shift(1)
    tr = pd.concat([high - low, (high - prev_close).abs(), (low - prev_close).abs()], axis=1).max(axis=1)
    atr = float(tr.ewm(alpha=1 / 14, adjust=False).mean().iat[-1])
    strong = bool(aligned and slope_ok and close_ok and not opposite_cross and atr > 0)
    return dict(strong=strong, atr=atr, ema21=float(slow.iat[-1]),
                bar=str(x["time"].iat[-1]) if "time" in x else None,
                why="trend confirmed" if strong else "trend conditions not all satisfied")



def runner_best_price(side: int, saved_best: float | None, price: float, *, frozen: bool = False) -> float:
    """Track the best executable-side price; keep it unchanged while an active runner is paused."""
    if side not in (-1, 1):
        raise ValueError("side must be +1 (BUY) or -1 (SELL)")
    if frozen and saved_best is not None:
        return float(saved_best)
    if saved_best is None:
        return float(price)
    return (max if side > 0 else min)(float(saved_best), float(price))


def runner_tp_extension(side: int, tp: float | None, price: float, atr: float,
                        extensions: int, last_extension_bar: str | None, bar: str) -> float | None:
    """Return the next TP only inside the final 0.25 ATR; caller commits bar/count only after broker success."""
    if side not in (-1, 1) or tp is None or atr <= TOL or extensions >= RUNNER_MAX_EXTENSIONS:
        return None
    if str(last_extension_bar) == str(bar):
        return None
    gap = side * (float(tp) - float(price))
    if 0.0 <= gap <= RUNNER_TP_NEAR_ATR * float(atr) + TOL:
        return float(tp) + side * RUNNER_TP_EXTENSION_ATR * float(atr)
    return None

def runner_stop(side: int, entry: float, ema21: float, atr: float, current_sl: float) -> float | None:
    """EMA21 runner stop, never worse than breakeven and never loosened."""
    if side not in (-1, 1) or atr <= TOL:
        return None
    candidate = float(ema21) - side * RUNNER_SL_ATR_BUFFER * float(atr)
    candidate = max(candidate, float(entry)) if side > 0 else min(candidate, float(entry))
    return candidate if side * (candidate - float(current_sl)) > 0.005 else None
