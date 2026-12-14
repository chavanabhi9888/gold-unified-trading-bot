"""The "Next trade" panel of the dashboard: for each strategy its rule in short, when it checks, what is still missing for the next trade, the levels, and the last signal and demo trade.
READ-ONLY and places no order: closed candles of the local stores and the ledgers. It is a plain restatement of the FROZEN rules (legacy\\, never modified); the strategies themselves decide.
charts.py calls build() every 5 minutes and saves the result inside live.json.
Liquidity break 5m (11 Dec 2026): 5-minute and daily candles are read from the Standard terminal (read-only, under mt5.lock, short wait), the same feed as the bot."""
from __future__ import annotations

import json
from datetime import datetime, timezone

import pandas as pd

from gold_unified import digest as D
from gold_unified.demo.schedule import market_open
from gold_unified.newscal import NewsCalendar

import server as S

H4PB_SL_ATR = (0.8, 3.0)               # legacy/h4pb/strategies.py: the stop distance is clipped to this many H4 ATR
P6_MAX_SL = 15.0                       # legacy/p6/config.py MAX_SL (support / resistance setups)
P6_ATR_STOP = {"P6": 1.5, "P9b": 2.5}  # legacy/p6/versions.py MIN_SL_ATR
SIDE = {1: "BUY", -1: "SELL"}


FIT_S4_ATR, FIT_GB4_ATR, FIT_LB_MIN = 1.0, 2.0, 10.0   # "fits the market now" (owner, 11 Dec 2026): S4 trigger within 1 H4 ATR; GB4 trigger within 2 H1 ATR; Level bounce: a level within max(10, M15 ATR)
FIT_MIN_ADX = 25.0                                      # MA 1m and MA 1m scalp: the bots' own 15-minute ADX rule


def fit(ok, why: str) -> dict:
    """Does the bot's rule fit the market now? ok False = the dashboard hides the bot (unless it has an open trade); None = unknown (shown)."""
    return dict(ok=None if ok is None else bool(ok), why=why)


def atr14(d: pd.DataFrame) -> float:
    tr = pd.concat([d.high - d.low, (d.high - d.close.shift()).abs(), (d.low - d.close.shift()).abs()], axis=1).max(axis=1)
    return float(tr.ewm(alpha=1 / 14, adjust=False).mean().iloc[-1])


def adx14(h: pd.DataFrame) -> float | None:
    """ADX(14) of closed candles (the same formula as ma_demo/sr.py adx15); None when fewer than 42."""
    if len(h) < 42:
        return None
    up, down = h.high.diff(), -h.low.diff()
    plus = up.where((up > down) & (up > 0), 0.0)
    minus = down.where((down > up) & (down > 0), 0.0)
    tr = pd.concat([h.high - h.low, (h.high - h.close.shift()).abs(), (h.low - h.close.shift()).abs()], axis=1).max(axis=1)
    sm = lambda x: x.ewm(alpha=1 / 14, adjust=False).mean()
    a = sm(tr)
    p, mi = sm(plus) / a, sm(minus) / a
    return float(sm((100 * (p - mi).abs() / (p + mi)).fillna(0.0)).iat[-1])


def chk(ok, text: str) -> dict:
    """ok True = met, False = not met, None = decided later."""
    return dict(ok=None if ok is None else bool(ok), text=text)


def when(t) -> str:
    return pd.Timestamp(t).tz_convert(D.IST).strftime("%a %d %b, %H:%M")


def next_h4_close(now: datetime, gold: bool = True) -> pd.Timestamp:
    t = D.next_close_ist(now, 240)
    while gold and not market_open((t - pd.Timedelta(minutes=1)).tz_convert("UTC").to_pydatetime()):
        t += pd.Timedelta(hours=4)
    return t


# ------------------------------------------------------------------------------------------------ one function per rule
def h4pb(m, now: datetime) -> dict:
    h, nxt = m.h4.iloc[-1], next_h4_close(now)
    side, f = m.d1_dir, D.forming_h4(m)
    lo, hi = (k * float(h.atr) for k in H4PB_SL_ATR)
    rule = ["H4 pullback to the 20 EMA, only in the direction of the daily trend (daily 50 EMA against 200 EMA, and close against 200 EMA).",
            "SELL: 20 EMA below 50 EMA; this candle's high reaches the 20 EMA and it closes back below it. BUY is the mirror. DEMO SIMPLE VERSION: no 50 EMA close check and no previous-candle check.",
            "Stop beyond the last 3 candles plus 0.25 ATR (kept between 0.8 and 3 ATR). First target 3 times the stop. Time limit 30 H4 candles. Several trades may be open.",
            "STEP TRAILING: at 30% of the way to the target the stop goes to the entry, then up one step each further 30% (or beyond a passed support / resistance). Then the target can move to the next level."]
    out = dict(rule=rule, timing="Only when an H4 candle closes (every 4 hours).", next_check=nxt.isoformat(),
               values=[["20 EMA (moves each candle)", f"{h.ema20:,.2f}"], ["50 EMA", f"{h.ema50:,.2f}"], ["Likely stop size", f"${lo:,.0f} to ${hi:,.0f} at 0.01 lot"], ["Target", "3 x the stop"]])
    if not side:
        return dict(out, tone="no", headline="No trade possible now: the daily trend has no clear direction.", checks=[chk(False, "Daily trend is clearly up or down")], fit=fit(False, "the daily trend has no clear direction"))
    d, word, back = side, "above" if side > 0 else "below", "dropped to" if side > 0 else "risen to"
    trend = (h.ema20 - h.ema50) * d > 0
    touched = None if f is None else ((f["low"] <= h.ema20) if d > 0 else (f["high"] >= h.ema20))
    checks = [chk(True, f"Daily trend is {'up' if d > 0 else 'down'}: only {SIDE[d]} is allowed"),
              chk(trend, f"H4 20 EMA {word} 50 EMA"),
              chk(touched, f"The candle now forming has {back} the 20 EMA" + ("" if f is None else f" ({'low' if d > 0 else 'high'} so far {f['low' if d > 0 else 'high']:,.2f})")),
              chk(None, f"That candle closes {word} the 20 EMA (known only at its close)")]
    if not trend:
        tone, headline = "no", "Waiting: the H4 20 and 50 EMA do not agree with the daily trend yet."
    else:
        tone, headline = "maybe", f"{SIDE[d]} can trigger at the next H4 close if the candle reaches about {h.ema20:,.0f} and closes back {word} it."
    return dict(out, tone=tone, headline=headline, checks=checks, fit=fit(trend, "H4 20 / 50 EMA agree with the daily trend" if trend else "the H4 20 / 50 EMA do not agree with the daily trend"))


def s4(m, now: datetime, news_guard: bool) -> dict:
    lv, nxt = D.s4_levels(m), next_h4_close(now)
    down = lv["slope"] <= 0
    level, side = (lv["ll"], "SELL") if down else (lv["hh"], "BUY")
    stop = 2.5 * lv["atr"]
    inside = (lv["close"] >= lv["ll"]) if down else (lv["close"] <= lv["hh"])
    rule = ["H4 breakout: BUY when an H4 candle closes above the highest high of the previous 80 candles; SELL when it closes below their lowest low.",
            "The H4 50 EMA must slope the same way. DEMO SIMPLE VERSION: any close beyond the range counts (not only the first). After +1R the stop follows 1R behind; the target moves ahead.",
            "Stop 2.5 ATR. First target 3 x the stop. After +1R (closed H4 candles) the stop follows 1R behind and the target stays 2R ahead. Time limit 40 days. Several trades may be open."]
    checks = [chk(True, f"50 EMA slopes {'down' if down else 'up'}: only {side} is possible"),
              chk(None, f"H4 candle closes {'below' if down else 'above'} {level:,.2f} (price {m.price:,.2f}, ${abs(m.price - level):,.0f} away)")]
    quiet = None
    try:
        a = NewsCalendar(D.ROOT / "data" / "calendar").assess(pd.Timestamp(now).tz_convert("UTC").tz_localize(None))
        quiet = a.status != "BLACKOUT"
        checks.append(chk(quiet, ("No news blackout right now" if quiet else "News blackout right now") + (" (S4N guard and demo news filter)" if news_guard else " (demo news filter); it is checked again at signal time")))
    except Exception:
        checks.append(chk(None, "News blackout: could not be checked"))
    return dict(rule=rule + (["S4N is S4 plus a no-new-entry window around major US news."] if news_guard else []), timing="Only when an H4 candle closes (every 4 hours).", next_check=nxt.isoformat(), tone="no",
                headline=f"{side} only if an H4 candle closes {'below' if down else 'above'} {level:,.0f}, which is ${abs(m.price - level):,.0f} {'below' if down else 'above'} the price.", checks=checks,
                values=[[f"{side} trigger now (changes as candles pass)", f"{level:,.2f}"], ["Stop size now", f"about ${stop:,.0f} at 0.01 lot"], ["Exit", "stop or target, both trailed after +1R"]],
                fit=fit(abs(m.price - level) <= FIT_S4_ATR * lv["atr"] and quiet is not False,
                        f"{side} trigger {level:,.0f} is ${abs(m.price - level):,.0f} away (shown within 1 H4 ATR = ${FIT_S4_ATR * lv['atr']:,.0f})" + ("; news blackout now" if quiet is False else "")))


def p6(m, now: datetime, name: str) -> dict:
    d1 = m.d1.close
    d_side = 1 if d1.iloc[-1] > d1.ewm(span=200, adjust=False).mean().iloc[-1] else -1
    h1_side = m.h1_dir
    tr = pd.concat([m.m15.high - m.m15.low, (m.m15.high - m.m15.close.shift()).abs(), (m.m15.low - m.m15.close.shift()).abs()], axis=1).max(axis=1)
    atr = float(tr.ewm(alpha=1 / 14, adjust=False).mean().iloc[-1])
    k = 0.0 if p6_no_min_stop(name) else P6_ATR_STOP[name]            # 0: the demo version without the minimum ATR stop
    fits = k * atr <= P6_MAX_SL
    agree = d_side == h1_side
    nxt = D.next_close_ist(now, 15)
    rule = ["M15 setups at support or resistance levels (rejection, bounce, breakout, breakdown) confirmed by volume, plus a few chart patterns.",
            "Only in the direction of both the daily 200 EMA and the H1 200 EMA.",
            "STEP TRAILING (demo): at +1R the stop goes to the entry, then 1R behind each further +1R (or beyond a passed support / resistance). Then the target can move to the next level.",
            (f"Level setups: stop $1.5 to $15 and at least {k} x M15 ATR." if k else "Level setups: stop $1.5 to $15. DEMO VERSION without the minimum ATR stop (not tested).") + " Target is the next level (" + ("no minimum, " if p6_no_min_rr(name) else "at least 1.5R, ") + "at most 3R)." + (" The signal candle must also close in its favourable half." if name == "P9b" else "")]
    if name == "P6":
        rule.append("P6 demo also: no entry with a recent support (SELL) or resistance (BUY) between entry and target.")
    checks = [chk(agree, f"Daily and H1 trends agree (daily {'up' if d_side > 0 else 'down'}, H1 {'up' if h1_side > 0 else 'down'})" + (f": only {SIDE[d_side]}" if agree else "")),
              chk(fits, f"Market quiet enough for a level setup: {k} x ATR = ${k * atr:,.2f}, limit $15 (M15 ATR ${atr:,.2f}, must be ${P6_MAX_SL / k:,.2f} or less)" if k else "The setup's stop (beyond the level) is $15 or less"),
              chk(None, "A setup forms at a level with the right volume")]
    if not agree:
        tone, headline = "no", "No trade possible now: the daily and H1 trends disagree."
    elif not fits:
        tone, headline = "no", f"Level setups are blocked now: the market is too volatile. {SIDE[d_side]} only; chart-pattern setups have separate stop limits."
    else:
        tone, headline = "maybe", f"{SIDE[d_side]} possible at any M15 close if a setup forms. There is no single trigger price."
    return dict(rule=rule, timing="At every M15 candle close.", next_check=nxt.isoformat(), tone=tone, headline=headline, checks=checks,
                values=[["Trigger price", "no single price: depends on the setup"], ["Stop size (level setups)", f"${max(1.5, k * atr):,.0f} to $15 at 0.01 lot" if fits else "blocked now"], ["Target", "1.5R to 3R"]],
                fit=fit(agree and fits, "trends agree and the market is quiet enough" if agree and fits else ("the daily and H1 trends disagree" if not agree else "the market is too volatile for a level setup")))


def p6_no_min_rr(name: str) -> bool:
    import tomllib
    try:
        return tomllib.loads((S.ROOT / "config" / "demo_execution.toml").read_text(encoding="utf-8"))["strategies"][name].get("variant", "").endswith("_no_min_rr")
    except (OSError, KeyError, ValueError):
        return False


def p6_no_min_stop(name: str) -> bool:
    import tomllib
    try:
        return tomllib.loads((S.ROOT / "config" / "demo_execution.toml").read_text(encoding="utf-8"))["strategies"][name].get("variant", "").startswith("no_min_atr_stop")
    except (OSError, KeyError, ValueError):
        return False


def h4b_long() -> bool:
    """True when the demo settings use the longer h4b breakout hours."""
    import tomllib
    try:
        return tomllib.loads((S.ROOT / "config" / "demo_execution.toml").read_text(encoding="utf-8"))["strategies"]["forward_h4b_native"].get("session_hours") == "long"
    except (OSError, KeyError, ValueError):
        return False


def h4b_trailing() -> bool:
    import tomllib
    try:
        return tomllib.loads((S.ROOT / "config" / "demo_execution.toml").read_text(encoding="utf-8"))["strategies"]["forward_h4b_native"].get("variant") == "trailing_breakout"
    except (OSError, KeyError, ValueError):
        return False


def h4b_window_end(name: str, range_end: pd.Timestamp) -> pd.Timestamp:
    """Last moment (UTC) a breakout of this session's range can be traded."""
    if not h4b_long():
        return range_end + pd.Timedelta(hours=3)
    if name == "London":
        return range_end.normalize() + pd.Timedelta(hours=13, minutes=30)
    return range_end.tz_convert("America/New_York").replace(hour=16, minute=0).tz_convert("UTC")


def h4b(m, now: datetime) -> dict:
    """Ranges are fixed in UTC (London 07:00-08:00, New York 13:30-14:30); the breakout window depends on the setting."""
    start = pd.Timestamp(now).tz_convert("UTC").normalize()
    windows = [(n, start + pd.Timedelta(days=i, minutes=a), start + pd.Timedelta(days=i, minutes=b)) for i in range(-1, 6) for n, a, b in (("London", 420, 480), ("New York", 810, 870))]
    n, a, b = next(w for w in windows if pd.Timestamp(now) < h4b_window_end(w[0], w[2]) and w[2].weekday() < 5)
    end = h4b_window_end(n, b)
    now_t = pd.Timestamp(now)
    phase = "waiting" if now_t < a else ("range" if now_t < b else "window")
    headline = {"waiting": f"Next chance: the {n} breakout window, {when(b)} to {end.tz_convert(D.IST):%H:%M} IST.",
                "range": f"The {n} range is forming until {b.tz_convert(D.IST):%H:%M} IST. Breakouts count after that.",
                "window": f"The {n} breakout window is open until {end.tz_convert(D.IST):%H:%M} IST."}[phase]
    rule = ["The range is the high and low of the first hour: London 12:30-13:30 IST, New York 19:00-20:00 IST.",
            ("Longer hours (not the tested strategy): breakouts until 19:00 IST for London, until the New York session ends for New York." if h4b_long() else "Breakouts count for 3 hours after the range."),
            "An M5 candle must close outside the range with high volume. Stop: the smaller of the range or 1.5 x ATR. Target: 3 x the stop."]
    checks = [chk(phase == "window", "Breakout window is open"), chk(None, "M5 candle closes outside the range" + ("" if h4b_trailing() else " with high volume"))]
    if h4b_trailing():
        rule = ["TRAILING BREAKOUT (demo learning, not proven; it lost in the 2015-2022 test).", rule[0], "The first M5 close outside the range, once per session and direction. Breakouts until 19:00 IST for London, until the New York session ends.",
                "Stop 2 x ATR. After +1R the stop follows 1R behind; the target keeps moving ahead."]
    return dict(rule=rule, timing="Every M5 close inside the breakout windows.", next_check=(b if phase != "window" else D.next_close_ist(now, 5)).isoformat(), tone="maybe" if phase == "window" else "no",
                headline=headline, checks=checks, values=[["Trigger price", "set by each session's range"], ["Target", "3 x the stop"]],
                fit=fit(phase != "waiting", f"the {n} range or breakout window is on" if phase != "waiting" else f"outside the session windows; next range from {a.tz_convert(D.IST):%H:%M} IST"))


def btc_h4b(m, now: datetime) -> dict:
    """The same windows and rules as the gold h4b, on BTCUSD."""
    x = h4b(m, now)
    x["rule"] = ["h4b on BTCUSD (demo only): the same rules as the gold h4b, weekdays only. It LOST in the 2018-2026 test on BTC (reports/btc/H4B.md).", *x["rule"][1:]]
    return x


def btc(now: datetime) -> dict:
    from btc_demo import status as bs
    lv, nxt = bs.store_levels(), next_h4_close(now, gold=False)
    rule = ["S4 on BTCUSD, DEMO SIMPLE VERSION: any H4 close beyond the previous 80 candles with the 50 EMA sloping the same way (not only the first).", "Stop 2.5 ATR. After +1R the stop follows 1R behind; the target starts at 3R and moves ahead. No news filter. Separate BTC demo."]
    base = dict(rule=rule, timing="Only when an H4 candle closes (every 4 hours).", next_check=nxt.isoformat(), tone="no")
    if not lv:
        return dict(base, headline="BTC candle data is not available.", checks=[], values=[], fit=fit(None, "BTC candle data is not available"))
    down = lv["slope"] <= 0
    level, side = (lv["ll"], "SELL") if down else (lv["hh"], "BUY")
    try:
        atr = atr14(bs.atomic.read_parquet(bs.STORE).iloc[-200:])
        near = fit(abs(lv["close"] - level) <= FIT_S4_ATR * atr, f"{side} trigger {level:,.0f} is ${abs(lv['close'] - level):,.0f} away (shown within 1 H4 ATR = ${FIT_S4_ATR * atr:,.0f})")
    except Exception:
        near = fit(None, "H4 ATR could not be read")
    return dict(base, fit=near, headline=f"{side} only if an H4 candle closes {'below' if down else 'above'} {level:,.0f}, which is ${abs(lv['close'] - level):,.0f} from the last H4 close.",
                checks=[chk(True, f"50 EMA slopes {'down' if down else 'up'}: only {side} is possible"), chk(None, f"H4 close {'below' if down else 'above'} {level:,.2f} (last close {lv['close']:,.2f})")],
                values=[[f"{side} trigger now", f"{level:,.2f}"]])


def gb4_numbers(m) -> dict:
    """What the NEXT H1 candle must do for GB4 (research/h1_momentum, V1 entry + rule C), from the closed candles of the local store. The bot itself decides on the Standard terminal's candles."""
    import sys
    sys.path.insert(0, str(D.ROOT / "research" / "h1_momentum"))
    import backtest as b
    import backtest_owner_rule as o
    h1 = m.h1.reset_index(drop=True)
    after = pd.concat([h1, h1.iloc[-1:]], ignore_index=True)                                     # one dummy row: atr_before(last) = ATR of the last CLOSED candle
    trigger = float(h1.high.iloc[-24:].max())
    return dict(trigger=trigger, atr=float(b.atr_before(after).iat[-1]), volume=float(h1.tick_volume.iloc[-10:].mean()), close=float(h1.close.iat[-1]),
                first=bool(h1.close.iat[-1] <= h1.high.iloc[-25:-1].max()), strong=bool(o.strong_market(h1, m.h4, m.d1)[-1]))


def gb4(m, now: datetime) -> dict:
    x = gb4_numbers(m)
    nxt = pd.Timestamp(now).tz_convert("UTC").floor("1h") + pd.Timedelta(hours=1)
    while not market_open((nxt - pd.Timedelta(minutes=1)).to_pydatetime()):
        nxt += pd.Timedelta(hours=1)
    rr = 4 if x["strong"] else 3
    rule = ["H1 breakout, BUY only: the candle closes above the highest high of the previous 24 candles (first time), its green body is at least 1 x ATR and its volume is above the previous 10-candle average.",
            "Stop 1.5 x ATR below. Target 4 x the stop in a strong market (daily close above its 200 EMA, H4 close above the 20 EMA, 20 EMA above 50 EMA), else 3 x.",
            "Rule C: after an H1 candle CLOSES above +1R (a wick does not count) the stop moves to +1R, once. Time limit 48 H1 candles. One trade at a time. Separate demo with its own approval."]
    checks = [chk(x["first"], "The last closed candle was not already a breakout"),
              chk(None, f"Next H1 candle CLOSES above {x['trigger']:,.2f} (last close {x['close']:,.2f})"),
              chk(None, f"Same candle is green with a body of ${x['atr']:,.2f} or more"),
              chk(None, f"Same candle's volume is above about {x['volume']:,.0f}")]
    gap = x["trigger"] - x["close"]
    headline = (f"BUY only if an H1 candle closes above {x['trigger']:,.2f} (${gap:,.2f} above the last close) with a ${x['atr']:,.2f}+ green body and volume above {x['volume']:,.0f}."
                if x["first"] and gap >= 0 else "BUY cannot trigger at the next H1 close: price is already beyond the range. A new first breakout is needed.")
    return dict(rule=rule, timing="Only when an H1 candle closes.", next_check=nxt.isoformat(), tone="no", headline=headline, checks=checks,
                values=[["BUY trigger (moves each candle)", f"close above {x['trigger']:,.2f}"], ["Stop size now (1.5 ATR)", f"about ${1.5 * x['atr']:,.2f} at 0.01 lot"],
                        ["Target if it triggered now", f"{rr} x the stop (market {'strong' if x['strong'] else 'not strong'})"], ["Rule C", "H1 close above +1R moves the stop to +1R"]],
                fit=fit(x["first"] and 0 <= gap <= FIT_GB4_ATR * x["atr"],
                        "price is already beyond the 24-candle high: a new first breakout is needed" if not x["first"] or gap < 0 else f"BUY trigger is ${gap:,.2f} above the last close (shown within 2 H1 ATR = ${FIT_GB4_ATR * x['atr']:,.2f})"))


# ------------------------------------------------------------------------------------------------ moving-average demo (MA 1m, MA 5m): shown from the bot's own saved snapshot
MA_RULES = {"MA_S1": ["EMA 9 / 21 on M1, BUY and SELL: a copy of MA 1m with its own stop and target. Every crossover is traded when the price, spread, broker and daily-limit checks pass, except against an open opposite MA 1m scalp trade (one side at a time) or in a flat market (15-minute ADX under 25). A cross is refused when the 1m move is against it (a big 1m candle, or a fast drift) or when a hammer / W is at the support (SELL) or a shooting star / M at the resistance (BUY).",
                      "Stop $2.50 from the actual entry. Target $4 from the entry.",
                      "When the best price reaches +$1 the stop moves to the entry (no loss), at +$2 to +$1, at +$3 to +$2; after that it follows $1 behind the best price. The stop never moves back. Closed after 60 candles. While an MA 1m scalp trade is open, a new crossover is skipped when the volume is very weak (under half the 20-candle average) and the market is sideways.",
                      "NOT PROVEN. A quick history check was poor. Demo observation only."],
            "MA_M1": ["EMA 9 / 21 on M1, BUY and SELL. Every crossover is traded when the price, spread, broker and daily-limit checks pass, except against an open opposite MA 1m trade (one side at a time). No SELL when an M5 / M15 support is less than $4 below the entry (no BUY when a resistance is less than $4 above). A cross is refused when the 1m move is against it (a big 1m candle, or a fast drift) or when a hammer / W is at the support (SELL) or a shooting star / M at the resistance (BUY).",
                      "Stop $6 from the actual entry. No fixed target (only a far safety target of $60).",
                      "Profit ladder: when the best price is +$3 / +$5 / +$7 / +$10 the stop is moved to at least +$0.30 / +$1.50 / +$3.50 / +$6 (beyond +$10 it keeps 60% of the best gain), so a trade that was in profit exits in profit. At +$5 the stop is at least +$1. Then each closed 1-minute candle picks the exit, also while the trade is open. Strong move: EMA line (BUY $3 below EMA 9, SELL $3 above EMA 21). Otherwise: trend and volume (trend over = close; high volume = behind EMA 21; low volume = $3 behind the best). The stop never moves back. Closed after 60 candles. While an MA 1m trade is open, a new crossover is skipped when the volume is very weak (under half the 20-candle average) and the market is sideways.",
                      "NOT PROVEN and not tested on history. Demo observation only."],
            "MA_M5": ["EMA 20 / 50 on M5, BUY and SELL. No trade when the cross candle closes at or after 23:12 server time. One MA 5m trade at a time. No SELL when an M5 / M15 support is less than $4 below the entry (no BUY when a resistance is less than $4 above), unless the 1h trend backs the trade (last closed 1h close below / above its EMA 50). Reel rules (8 Dec): BUY only above the daily pivot, SELL only below; no entry 07:00-16:00 UTC or Friday after 20:30 UTC, trade closed at 07:00 UTC / Friday 20:30 UTC; stop beyond the last 10-candle swing; daily pivots are targets too.",
                      "Support and resistance no longer refuse a trade. Stop beyond the level, at least $5, at most 3 x ATR (or $5). Target before the level, or 1.5 x the stop when no level has room.",
                      "No price-by-price trailing. Once a completed M5 candle has reached +$10, the stop moves (once per candle) to $10 behind the best candle high (BUY) or low (SELL), at least +$1. Half-profit lock: once the best price is +$10 from the entry, the stop is at least half of the best gain. The target moves 1R farther when price is within 0.25R of it. The trade closes at the next opposite crossover (or its stop or target). No time limit.",
                      "NOT PROVEN and not tested on history. Demo observation only."]}


def ma_snapshot(raw: str) -> dict:
    from ma_demo import SNAPSHOT
    saved = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    return dict(saved["strategies"][raw], updated=saved["updated"])


def ma(raw: str, now: datetime, m=None) -> dict:
    x = ma_snapshot(raw)
    minutes = 1 if raw in ("MA_M1", "MA_S1") else 5
    fast, slow = x["spans"]
    above = x["fast_now"] > x["slow_now"]
    side = "SELL" if above else "BUY"                                     # the next cross can only go the other way
    nxt = pd.Timestamp(now).tz_convert("UTC").floor(f"{minutes}min") + pd.Timedelta(minutes=minutes)
    while not market_open((nxt - pd.Timedelta(minutes=1)).to_pydatetime()):
        nxt += pd.Timedelta(minutes=minutes)
    age = (pd.Timestamp(now).tz_convert("UTC") - pd.Timestamp(x["updated"])).total_seconds() / 60
    trading = market_open(pd.Timestamp(now).tz_convert("UTC").to_pydatetime())
    stale = trading and age > 10
    checks = [chk(None, f"EMA {fast} closes {'below' if above else 'above'} EMA {slow} on an M{minutes} candle (now {x['fast_now']:,.2f} and {x['slow_now']:,.2f})")]
    if raw in ("MA_M1", "MA_S1"):
        checks.append(chk(True, "No model-score filter or support/resistance entry filter."))
    else:
        checks.append(chk(None, "That candle closes before 23:12 server time"))
    last = x.get("last_cross")
    seen = "No cross seen since the bot started."
    if last:
        seen = f"{'BUY' if last['side'] > 0 else 'SELL'} cross at {when(last['bar_close'])} IST: {'signal' if last['signal'] else 'not taken'} ({last['why']})"
    headline = (f"The bot's data is {age:.0f} minutes old: check the MA tick." if stale else f"Waiting for a cross. EMA {fast} is {'above' if above else 'below'} EMA {slow}, so the next possible signal is {side}.")
    values = [["Distance between the averages", f"${abs(x['fast_now'] - x['slow_now']):,.2f}"], *[[f"A {k} now would be", (f"stop {p['sl']:,.2f}, target {p['tp']:,.2f} (risk ${p['risk']:,.2f}, reward ${p['reward']:,.2f})" if p["ok"] else f"skipped: {p['why']}")] for k, p in ((x.get("plans") or {}).items() if raw == "MA_M5" else ())],
              *([["Stop and target", "closed after about 45 seconds if it never reached +$1; stop $2.50 from the entry, target $4, the stop is not moved in the first 8 minutes unless the best price reaches +$3; then stop to -$0.50 / +$1.50 / +$2.50 / +$3 when the best price is +$1.50 / +$2 / +$3 / +$3.50 (0.50 behind the best price from +$2)" if raw == "MA_S1" else "stop $6 from the entry; no fixed target; closed if it never reached +$1 (MA 1m after 90 seconds)"]] if raw in ("MA_M1", "MA_S1") else []), ["Last cross", seen]]
    out = dict(rule=MA_RULES[raw], timing=f"Every time an M{minutes} candle closes.", next_check=nxt.isoformat(), tone="no", headline=headline, checks=checks, values=values, fit=fit(True, "every crossover can trade"))
    if raw in ("MA_M1", "MA_S1") and m is not None:
        a = adx14(m.m15.iloc[-300:])
        out["fit"] = fit(None, "15-minute ADX cannot be measured") if a is None else fit(a >= FIT_MIN_ADX, f"15-minute ADX {a:.1f} ({'at least' if a >= FIT_MIN_ADX else 'under'} {FIT_MIN_ADX:g}: {'trending' if a >= FIT_MIN_ADX else 'flat market, crossovers are skipped'})")
    return out


# ------------------------------------------------------------------------------------------------ history (ledgers, read-only)
def last_signal(raw: str, now: datetime) -> dict | None:
    if raw == "S4_BTC":
        from btc_demo import LEDGER, status as bs
        row = bs.last_signal()
        if not row:
            return None
        at = D.ist_of_server(row["bar_time"]) + pd.Timedelta(minutes=240)
        return dict(at=at.isoformat(), side=SIDE[int(row["direction"])], demo=D.demo_info(row["signal_id"], LEDGER)["text"])
    if raw in ("GB4_C", "MA_M1", "MA_S1", "MA_M5", "H4B_BTC"):
        if raw == "H4B_BTC":
            from btc_demo import LEDGER as ledger
        elif raw == "GB4_C":
            from gb4_demo import LEDGER as ledger
        else:
            from ma_demo import LEDGER as ledger
        if not ledger.exists():
            return None
        c = S._ro(ledger)
        try:
            row = c.execute("SELECT signal_id, direction, bar_time FROM signals_seen WHERE strategy=? ORDER BY bar_time DESC LIMIT 1", (raw,)).fetchone()
        finally:
            c.close()
        if not row:
            return None
        at = D.ist_of_server(row["bar_time"]) + pd.Timedelta(minutes={"GB4_C": 60, "MA_M1": 1, "MA_S1": 1, "MA_M5": 5, "H4B_BTC": 5}[raw])
        return dict(at=at.isoformat(), side=SIDE[int(row["direction"])], demo=D.demo_info(row["signal_id"], ledger)["text"])
    last, demo = D.signal_view(raw, now)
    return None if last is None else dict(at=last["close_ist"].isoformat(), side=SIDE[last["side"]], demo=demo["text"])


def last_trade(bot: str, raw: str) -> dict | None:
    rows = [t for t in S.demo_trades(bot) if t["strategy_raw"] == raw]
    if not rows:
        return None
    t = rows[-1]
    return dict(id=t["id"], at=t["open"], side=t["side"], status=t["status"], pnl=t["pnl"], r=t["r"])


def level_bounce(m, now: datetime) -> dict:
    """SR_M15: what the last closed 15-minute candle says about the owner's typed levels."""
    from ma_demo import bounce, sr
    d = m.m15
    have = sr.manual_levels(now, float(d.close.iloc[-1]))
    x = bounce.setup(d, have, sr.ASSUMED_SPREAD)
    rule = ["Trades only the levels you type on My levels (used until you change them). Closed 15-minute candles only.",
            "BUY: a green 15-minute candle reaches a support and closes above it. SELL: a red candle reaches a resistance and closes below it. Entry after the candle closes.",
            "Breakout: a candle closes beyond a level and the next candle (same direction) closes farther: trade that way, open target, trailing stop.",
            "Stop: past the level by its recent false breaks, at least $5 past it. Bounce target: just before the next level; no trade when it is nearer than the stop.",
            "Bounce stop: to the entry at 50% of the way, to 50% at 70%, 20% behind up to 90%. Breakout stop: after 1R, behind the last 3 candles. Every trade: once +$10, the stop keeps at least half of the best gain. One trade at a time, 4 a day. Not backtested."]
    values = [["Your levels", ", ".join(f"{v:,.2f}" for v in have) or "none typed: the bot waits"]]
    if x["signal"]:
        values.append(["The last candle", f"{'BUY' if x['side'] > 0 else 'SELL'}: stop {x['sl']:,.2f}, target {x['tp']:,.2f}"])
    price, room = float(m.price), max(FIT_LB_MIN, atr14(d.iloc[-200:]))
    gap = min((abs(price - v) for v in have), default=None)
    near = fit(False, "no levels typed") if gap is None else fit(gap <= room, f"nearest level is ${gap:,.2f} from the price (shown within ${room:,.2f}, the larger of $10 and the M15 ATR)")
    return dict(rule=rule, timing="Every time a 15-minute candle closes.", next_check=D.next_close_ist(now, 15).isoformat(), tone="no", headline=x["why"][:1].upper() + x["why"][1:] + ".",
                checks=[chk(bool(have), "Your levels are typed")], values=values, fit=near)


def liquidity_break(now: datetime) -> dict:
    """LIQ_M5 (owner, 11 Dec 2026, ma_demo/liquidity.py): yesterday's high / low, today's breaks and what the bot would do. READ-ONLY."""
    import MetaTrader5 as mt5
    from gold_unified.lock import FileLock
    from ma_demo import liquidity as L, rules, sr
    from ma_demo.tick import STD_TERMINAL, frame, to_server
    rule = ["A separate demo bot from the liquidity research. Idea (not observable in MT5): stop-loss and breakout orders wait just beyond yesterday's high and low; when price closes beyond, they can push it further.",
            "BUY: the first 15-minute candle today (between 04:30 and 01:30 IST) that closes above yesterday's high, if today opened below it; then the next two 5-minute candles must both close green and above it. SELL: the same below yesterday's low, with red candles. Entry after the second candle.",
            f"Stop: {L.STOP_ATR} x the daily ATR back inside yesterday's range. No trade when that stop is more than {L.MAX_RISK_ATR} x the daily ATR away. Target: {L.TARGET_R} x the stop. No trailing.",
            "Closed at the end of the broker day (02:20 IST). One trade at a time, at most 2 a day.",
            "NOT SHOWN PROFITABLE. Per trade at 0.01 lot: 2015-19 -0.33, 2020-22 +0.08, Jul-Dec 2026 -1.06 (18 trades) (reports/liquidity_entry_check). Demo observation only."]
    base = dict(rule=rule, timing="Every time a 5-minute candle closes.", next_check=D.next_close_ist(now, 5).isoformat(), tone="no")
    with FileLock(S.ROOT / "work" / "mt5.lock", wait_s=20, ttl_s=120):
        if not mt5.initialize(path=STD_TERMINAL, timeout=15000):
            raise RuntimeError("Standard terminal not reachable")
        try:
            mt5.symbol_select("GOLD", True)
            r5 = mt5.copy_rates_from_pos("GOLD", mt5.TIMEFRAME_M5, 0, rules.M5_WINDOW)
            rd = mt5.copy_rates_from_pos("GOLD", mt5.TIMEFRAME_D1, 0, 120)
        finally:
            mt5.shutdown()
    srv = pd.Timestamp(to_server(now)).tz_localize(None)
    m5, d1 = frame(r5, 5, srv.to_pydatetime()), frame(rd, 1440, srv.to_pydatetime())
    st = L.day_state(m5, srv)
    if st is None:
        return dict(base, headline="Waiting for today's candles.", checks=[], values=[], fit=fit(None, "no candles for today yet"))
    atr = L.daily_atr(d1, st["today"])
    x = L.setup(m5, d1, st["last_bar"] + pd.Timedelta(minutes=5), sr.ASSUMED_SPREAD)
    ist = lambda ts: D.ist_of_server(ts).strftime("%H:%M")
    rows = [["Yesterday (broker day)", f"high {st['pdh']:,.2f} · low {st['pdl']:,.2f}"],
            ["Daily ATR", "unknown" if atr is None else f"{atr:,.2f} (stop {L.STOP_ATR * atr:,.2f} inside the level; no trade if over {L.MAX_RISK_ATR * atr:,.2f} from the entry)"],
            ["Price now", f"{st['last_close']:,.2f} · {st['pdh'] - st['last_close']:,.2f} to the high, {st['last_close'] - st['pdl']:,.2f} to the low"]]
    open_sides, checks = 0, []
    for side, word, lv in ((1, "BUY (above yesterday's high)", st["pdh"]), (-1, "SELL (below yesterday's low)", st["pdl"])):
        b = st["breaks"][side]
        if not b["counts"]:
            txt, ok = "not today: the day opened beyond this level", False
        elif b["state"] == "waiting":
            txt, ok = f"15m close beyond at {ist(b['bar'] + pd.Timedelta(minutes=5))} IST ({b['close']:,.2f}); waiting for two {'green' if side > 0 else 'red'} 5m candles", True
            open_sides += 1
        elif b["state"] != "none":
            word2 = "confirmed by two 5m candles" if b["state"] == "confirmed" else "the next 5m candles did not agree"
            txt, ok = f"done: 15m close beyond at {ist(b['bar'] + pd.Timedelta(minutes=5))} IST ({b['close']:,.2f}), {word2}; no more today", False
        else:
            txt, ok = f"waiting for a 15m close {'above' if side > 0 else 'below'} {lv:,.2f}", True
            open_sides += 1
        rows.append([word, txt])
        checks.append(chk(ok, f"{word.split(' ')[0]} still possible today"))
    if x["signal"]:
        rows.append(["Signal on the last candle", f"{'BUY' if x['side'] > 0 else 'SELL'}: stop {x['sl']:,.2f}, target {x['tp']:,.2f}"])
    gap = min(abs(st["last_close"] - st["pdh"]), abs(st["last_close"] - st["pdl"]))
    near = fit(False, "both sides already used or not possible today") if not open_sides else \
        fit(True, f"a break is still possible today; nearest level ${gap:,.2f} away")
    return dict(base, headline=x["why"][:1].upper() + x["why"][1:] + ".", checks=checks, values=rows, fit=near)


def switched_off(raw: str) -> bool:
    """True for an MA-family bot with enabled = false in its config (read-only; unknown or unreadable = not off)."""
    try:
        import ma_demo
        from gold_unified.demo.config import load_config
        s = load_config(ma_demo.CONFIG).strategies.get(raw)
        return s is not None and not s.enabled
    except Exception:
        return False


def build(now: datetime | None = None, market=None) -> dict:
    now = now or datetime.now(timezone.utc)
    m = market or D.load_market()
    plan = [("GB4", "GB4-C", "GB4_C", lambda: gb4(m, now)), ("H4PB", "h4pb", "forward_h4pb_native", lambda: h4pb(m, now)), ("H4B", "h4b", "forward_h4b_native", lambda: h4b(m, now)),
            ("S4", "S4", "S4", lambda: s4(m, now, False)),
            ("MA1", "MA 1m", "MA_M1", lambda: ma("MA_M1", now, m)), ("MAS1", "MA 1m scalp", "MA_S1", lambda: ma("MA_S1", now, m)), ("MA5", "MA 5m", "MA_M5", lambda: ma("MA_M5", now, m)),
            ("LB15", "Level bounce 15m", "SR_M15", lambda: level_bounce(m, now)), ("LIQ5", "Liquidity break 5m", "LIQ_M5", lambda: liquidity_break(now)),
            ("P6", "P6", "P6", lambda: p6(m, now, "P6")), ("P9b", "P9b", "P9b", lambda: p6(m, now, "P9b")), ("BTC", "S4 BTC", "S4_BTC", lambda: btc(now)),
            ("BTCH4B", "h4b BTC", "H4B_BTC", lambda: btc_h4b(m, now))]
    items = []
    for bot, name, raw, fn in plan:
        try:
            item = fn()
        except Exception as e:
            item = dict(rule=[], timing="", next_check=None, tone="no", headline=f"Could not be calculated ({type(e).__name__}).", checks=[], values=[], fit=fit(None, "could not be calculated"))
        for key, get in (("last_signal", lambda: last_signal(raw, now)), ("last_trade", lambda: last_trade(bot, raw))):
            try:
                item[key] = get()
            except Exception:
                item[key] = None
        if switched_off(raw):
            item.update(headline="Switched off by you: no new trades.", checks=[], tone="no", next_check=None, fit=fit(False, "switched off"))
        items.append(dict(item, id=bot, name=name, raw=raw))
    data_to = D.ist_of_server(m.m15.time.iloc[-1]) + pd.Timedelta(minutes=15)
    try:
        import watch_charts
        charts = watch_charts.attach(items, m, now)                      # BUY / SELL conditions and one chart per timeframe
    except Exception:
        charts = {}
    return dict(updated=pd.Timestamp(now).isoformat(), price=round(float(m.price), 2), data_to=data_to.isoformat(), items=items, charts=charts)
