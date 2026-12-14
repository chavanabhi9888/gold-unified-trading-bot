"""BUY and SELL conditions and the chart data of the "Next trade" panel, one chart per timeframe a strategy uses, with the indicators that strategy really uses.
READ-ONLY and places no order. It restates the FROZEN rules (legacy\\, never modified); the strategies decide. No active strategy uses a sloped trend line: every trigger line drawn here is flat or a moving average.
watch.build() calls attach(). Series colours: "a" = fast average, "b" = slow average, "c" = long average."""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from gold_unified import digest as D
from gold_unified.newscal import NewsCalendar
from gold_unified.timezone import server_to_utc

HERE = Path(__file__).resolve().parent
M5_FILE = D.ROOT / "reports" / "trade_charts" / "gold_m5.json"      # saved every minute by news_watch.py
BARS = dict(D1=110, H4=90, H1=90, M15=96, M5=110, M1=90)
MIN = dict(D1=1440, H4=240, H1=60, M15=15, M5=5, M1=1)


def num(x, d=2):
    return None if x is None or not np.isfinite(x) else round(float(x), d)


def money(x) -> str:
    return f"{x:,.2f}"


def check(ok, text):
    return dict(ok=None if ok is None else bool(ok), text=text)


def side_box(side, state, headline, checks, values):
    """state: ready = only the candle close is missing; waiting = something else is missing; blocked = the trend filter does not allow this side."""
    return dict(side=side, state=state, headline=headline, checks=checks, values=values)


# ------------------------------------------------------------------------------------------------ chart helpers
def utc_iso(server_times: pd.Series) -> list[str]:
    return [t.isoformat() for t in server_to_utc(pd.DatetimeIndex(server_times))]


def forming(m, tf: str) -> dict | None:
    """The candle of this timeframe that is still open, from the M15 candles since its open (server time)."""
    base = m.h1 if tf == "H1" else m.d1 if tf == "D1" else m.h4
    t = pd.Timestamp(m.m15.time.iloc[-1]).floor({"H1": "1h", "H4": "4h", "D1": "1D"}[tf])
    x = m.m15[m.m15.time >= t]
    if x.empty or t <= pd.Timestamp(base.time.iloc[-1]):
        return None
    return dict(time=t, open=float(x.open.iloc[0]), high=float(x.high.max()), low=float(x.low.min()), close=float(x.close.iloc[-1]), tick_volume=float(x.tick_volume.sum()) if "tick_volume" in x else 0.0)


def chart(tf, title, frame, lines, explain, times=None, form=None, volume=False, levels=(), zones=(), vlines=None, box=None):
    """frame = CLOSED candles (full history); lines = [(name, colour, full-length series, dashed)]. Only the last BARS[tf] candles are sent; the averages are computed on the full history."""
    n = BARS[tf]
    d = frame.iloc[-n:]
    stamps = times[-len(d):] if times is not None else utc_iso(d.time)
    vol = d["tick_volume"] if "tick_volume" in d else d.get("volume", pd.Series(0, index=d.index))
    bars = [[t, num(r.open), num(r.high), num(r.low), num(r.close), int(v)] for t, r, v in zip(stamps, d.itertuples(), vol)]
    series = [dict(name=name, color=col, dash=dash, values=[num(v) for v in pd.Series(s).iloc[-len(d):]]) for name, col, s, dash in lines]
    out = dict(tf=tf, title=title, bars=bars, series=series, explain=explain, levels=list(levels), zones=list(zones), forming=False)
    if form is not None:
        bars.append([utc_iso(pd.Series([form["time"]]))[0], num(form["open"]), num(form["high"]), num(form["low"]), num(form["close"]), int(form.get("tick_volume", 0))])
        for s in series:
            s["values"].append(None)
        out["forming"] = True
    if volume:
        out["volume"] = volume if isinstance(volume, dict) else {}
    if box:
        out["box"] = box
    return out


def level(value, name, kind="ref"):
    return dict(value=num(value), name=name, kind=kind)


# ------------------------------------------------------------------------------------------------ h4pb
def h4pb(m, charts):
    d1, h4 = m.d1, m.h4
    e20, e50 = h4.close.ewm(span=20, adjust=False).mean(), h4.close.ewm(span=50, adjust=False).mean()
    de50, de200 = d1.close.ewm(span=50, adjust=False).mean(), d1.close.ewm(span=200, adjust=False).mean()
    dc, ef, es, atr = float(d1.close.iloc[-1]), float(h4.ema20.iloc[-1]), float(h4.ema50.iloc[-1]), float(h4.atr.iloc[-1])
    last, f = h4.iloc[-1], D.forming_h4(m)
    sides = []
    for d, name in ((1, "BUY"), (-1, "SELL")):
        hi = "above" if d > 0 else "below"
        a_ok, b_ok = (de50.iloc[-1] - de200.iloc[-1]) * d > 0, (dc - de200.iloc[-1]) * d > 0
        daily = bool(m.d1_dir == d)
        t1, t2, prev = (ef - es) * d > 0, (last.close - es) * d > 0, (last.close - ef) * d > 0
        touched = None if f is None else ((f["low"] <= ef) if d > 0 else (f["high"] >= ef))
        edge = max(ef, es) if d > 0 else min(ef, es)
        checks = [check(a_ok, f"Daily 50 EMA {hi} daily 200 EMA ({money(de50.iloc[-1])} vs {money(de200.iloc[-1])})"),
                  check(b_ok, f"Daily close {hi} daily 200 EMA (close {money(dc)})"),
                  check(t1, f"H4 20 EMA {hi} 50 EMA ({money(ef)} vs {money(es)})"),
                  check(touched if (daily and t1) else None, f"Candle's {'low' if d > 0 else 'high'} reaches the 20 EMA (about {money(ef)})"),
                  check(None, f"Same candle closes {hi} the 20 EMA (about {money(ef)}). Confirmed only at the H4 close")]
        state = "blocked" if not daily else "ready" if t1 else "waiting"
        head = {"blocked": f"Blocked by the daily trend. It needs the daily 50 EMA and the daily close {hi} the 200 EMA ({money(de200.iloc[-1])}).",
                "waiting": "Daily trend allows it, but the H4 set-up is not in place yet.",
                "ready": "Can confirm at an H4 close: needs a touch of the 20 EMA and a close back " + hi + " it."}[state]
        lo_s, hi_s = 0.8 * atr, 3.0 * atr
        values = [["Pullback touches (20 EMA)", f"about {money(ef)}"], ["Candle must close", f"{hi} about {money(ef)}"], ["Stop distance", f"${lo_s:,.0f} to ${hi_s:,.0f}"]]
        if state != "blocked":
            values += [[f"Example if filled at {money(edge)}", f"stop {money(edge - d * hi_s)} to {money(edge - d * lo_s)}"], ["Target", f"3 x stop: {money(edge + d * 3 * lo_s)} to {money(edge + d * 3 * hi_s)}"]]
        sides.append(side_box(name, state, head, checks, values))
    charts["h4pb_D1"] = chart("D1", "D1: which side is allowed", d1, [("Daily 50 EMA", "b", de50, False), ("Daily 200 EMA", "c", de200, False)],
                              ["This chart only decides the allowed side.", "BUY: 50 EMA above 200 EMA and daily close above 200 EMA. SELL: both below. Anything else: no trade.", "Only completed daily candles count."],
                              form=forming(m, "D1"), levels=[level(de200.iloc[-1], "200 EMA")])
    charts["h4pb_H4"] = chart("H4", "H4: pullback and confirmation", h4, [("20 EMA", "a", e20, False), ("50 EMA", "b", e50, False)],
                              ["1. Trend: 20 EMA above 50 EMA for BUY, below for SELL.", "2. The signal candle comes back to the 20 EMA, then closes on the trend side again. Only the close confirms it.",
                               "Stop: beyond the last 3 candles plus 0.25 ATR (14), kept between 0.8 and 3 ATR. The moving averages are the trend line here; no sloped trend line is used."],
                              form=f)
    return sides, ["h4pb_D1", "h4pb_H4"]


# ------------------------------------------------------------------------------------------------ S4 / BTC
def breakout(h4, atr_now, news_note):
    """BUY and SELL boxes of the frozen S4 breakout on closed H4 candles."""
    hh, ll = float(h4.high.iloc[-80:].max()), float(h4.low.iloc[-80:].min())
    e50 = h4.close.ewm(span=50, adjust=False).mean()
    slope = float(e50.iloc[-1] - e50.iloc[-7])
    prev_hh, prev_ll = float(h4.high.iloc[-81:-1].max()), float(h4.low.iloc[-81:-1].min())
    last = float(h4.close.iloc[-1])
    sides = []
    for d, name, trig, inside in ((1, "BUY", hh, last <= prev_hh), (-1, "SELL", ll, last >= prev_ll)):
        slope_ok = slope * d > 0
        word = "above" if d > 0 else "below"
        checks = [check(slope_ok, f"H4 50 EMA sloping {'up' if d > 0 else 'down'} (change over 6 candles: {slope:+,.2f})"), check(None, f"H4 candle CLOSES {word} {money(trig)} (the {'highest high' if d > 0 else 'lowest low'} of the last 80 candles)")]
        if news_note is not None:
            checks.append(check(None, news_note))
        stop = 2.5 * atr_now
        state = "blocked" if not slope_ok else "ready"
        head = (f"Blocked: the 50 EMA slopes {'down' if d > 0 else 'up'}." if not slope_ok else f"Triggers only on an H4 close {word} {money(trig)}, ${abs(trig - last):,.0f} from the last close.")
        sides.append(side_box(name, state, head, checks, [["Trigger (moves as candles pass)", f"close {word} {money(trig)}"], ["Stop (2.5 ATR)", f"about ${stop:,.0f}: near {money(trig - d * stop)}"],
                                                          ["Target", "starts at 3 x the stop, then moves ahead"], ["Exit", "after +1R the stop follows 1R behind; 40-day limit"]]))
    return sides, e50


def breakout_chart(title, h4, e50, times=None, form=None):
    up, dn = h4.high.shift(1).rolling(80).max(), h4.low.shift(1).rolling(80).min()
    return chart("H4", title, h4, [("50 EMA", "b", e50, False), ("80-candle high", "a", up, True), ("80-candle low", "c", dn, True)],
                 ["Dashed lines are the 80-candle channel: the highest high and lowest low of the 80 candles BEFORE each candle. They are the only breakout lines (no sloped trend line).",
                  "BUY needs a close above the upper line while the 50 EMA rises. SELL needs a close below the lower line while it falls.", "A wick through the line is not enough: the H4 candle must close beyond it.",
                  "Any close beyond the channel counts (not only the first). Stop 2.5 ATR; after +1R it follows 1R behind and the target moves ahead."], times=times, form=form,
                 levels=[level(h4.high.iloc[-80:].max(), "BUY trigger", "buy"), level(h4.low.iloc[-80:].min(), "SELL trigger", "sell")])


def s4(m, charts, now, guard):
    try:
        a = NewsCalendar(D.ROOT / "data" / "calendar").assess(pd.Timestamp(now).tz_convert("UTC").tz_localize(None))
        note = ("News blackout right now" if a.status == "BLACKOUT" else "No news blackout right now") + "; checked again at signal time"
    except Exception:
        note = "News blackout is checked at signal time"
    sides, e50 = breakout(m.h4, float(m.h4.atr.iloc[-1]), note)
    if "s4_H4" not in charts:
        charts["s4_H4"] = breakout_chart("H4: 80-candle breakout and 50 EMA", m.h4, e50, form=D.forming_h4(m))
    return sides, ["s4_H4"]


def btc(charts):
    from btc_demo import STORE
    from gold_unified import atomic
    h = atomic.read_parquet(STORE).reset_index(drop=True)
    pc = h.close.shift(1)
    atr = float(pd.concat([h.high - h.low, (h.high - pc).abs(), (h.low - pc).abs()], axis=1).max(axis=1).ewm(alpha=1 / 14, adjust=False).mean().iloc[-1])
    sides, e50 = breakout(h, atr, None)
    charts["btc_H4"] = breakout_chart("BTCUSD H4: 80-candle breakout and 50 EMA", h, e50, times=[pd.Timestamp(t).isoformat() for t in h.time])
    return sides, ["btc_H4"]


# ------------------------------------------------------------------------------------------------ P6 / P9b
def p6_data() -> dict:
    r = subprocess.run([sys.executable, "-I", str(HERE / "p6_levels.py")], capture_output=True, text=True, timeout=120, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if r.returncode != 0:
        raise RuntimeError("p6_levels failed")
    return json.loads(r.stdout.strip().splitlines()[-1])


def p6(m, charts, name, info):
    d1, h1, m15 = m.d1, m.h1, m.m15
    de200, he200 = d1.close.ewm(span=200, adjust=False).mean(), h1.close.ewm(span=200, adjust=False).mean()
    pc = m15.close.shift(1)
    atr = float(pd.concat([m15.high - m15.low, (m15.high - pc).abs(), (m15.low - pc).abs()], axis=1).max(axis=1).ewm(alpha=1 / 14, adjust=False).mean().iloc[-1])
    vol20 = float(m15.tick_volume.iloc[-20:].mean())                       # the average the NEXT candle is compared with (previous 20)
    import watch
    k = 0.0 if watch.p6_no_min_stop(name) else {"P6": 1.5, "P9b": 2.5}[name]      # 0: demo version without the minimum ATR stop
    fits = k * atr <= 15.0
    levels, waiting = (info or {}).get("levels", []), (info or {}).get("patterns", [])
    sup = [x for x in levels if x["role"] == "support"]
    res = [x for x in levels if x["role"] == "resistance"]

    def zone_text(rows, price_above):
        rows = sorted(rows, key=lambda x: abs(x["level"] - m.price))[:3]
        return ", ".join(f"{x['lo']:,.2f}-{x['hi']:,.2f} ({x['tf']}, {x['touches']} touches)" for x in rows) or "none near the price"

    sides = []
    for d, side in ((1, "BUY"), (-1, "SELL")):
        word = "above" if d > 0 else "below"
        day_ok = (d1.close.iloc[-1] - de200.iloc[-1]) * d > 0
        hour_ok = (h1.close.iloc[-1] - he200.iloc[-1]) * d > 0
        checks = [check(day_ok, f"Daily close {word} daily 200 EMA ({money(d1.close.iloc[-1])} vs {money(de200.iloc[-1])})"),
                  check(hour_ok, f"H1 close {word} H1 200 EMA ({money(h1.close.iloc[-1])} vs {money(he200.iloc[-1])})"),
                  check(fits, f"Level set-ups: {k} x M15 ATR = ${k * atr:,.2f} must be $15 or less" if k else "Level set-ups: the stop (beyond the level) is $15 or less; no minimum ATR stop (demo version)"),
                  check(None, "One of the set-ups below completes on a closed M15 candle")]
        if name == "P9b":
            checks.append(check(None, f"The signal candle closes in its {'upper' if d > 0 else 'lower'} half"))
        checks.append(check(None, "Stop $1.5 to $15; the next opposite level is the target, however near" if watch.p6_no_min_rr(name) else "Stop $1.5 to $15, and the next opposite level is at least 1.5 x the stop away"))
        if d > 0:
            values = [["Bounce: candle dips into support, closes above the zone", f"volume {1.2 * vol20:,.0f}+ (1.2x)"], ["Support zones", zone_text(sup, False)],
                      ["Breakout: close above resistance, then a green candle", f"breaking candle volume {1.2 * vol20:,.0f}+"], ["Resistance zones", zone_text(res, True)],
                      ["Patterns", "hammer at support, bull flag, triple bottom"]]
        else:
            values = [["Rejection: candle reaches resistance, closes below the zone", f"volume under {1.0 * vol20:,.0f} (weak)"], ["Resistance zones", zone_text(res, True)],
                      ["Breakdown: close below support, then a red candle", f"breaking candle volume {1.2 * vol20:,.0f}+ (1.2x)"], ["Support zones", zone_text(sup, False)],
                      ["Patterns", "bear flag"]]
        pats = [p for p in waiting if p["side"] == side]
        values += [[f"{p['name']} waiting", f"close {word} {p['trigger']:,.2f} within {p['candles_left']} candles; cancelled beyond {p['cancel']:,.2f}"] for p in pats] or [["Pattern waiting now", "none"]]
        values.append(["Target", "next opposite level, 1.5R to 3R"])
        allowed = day_ok and hour_ok
        state = "blocked" if not allowed else "ready" if fits or pats else "waiting"
        head = (f"Blocked: needs both the daily close and the H1 close {word} their 200 EMA." if not allowed else
                "Level set-ups are blocked by volatility; only a pattern can trigger." if not fits else "Allowed. There is no single price: a set-up must complete at a zone.")
        sides.append(side_box(side, state, head, checks, values))
    if "p6_D1" not in charts:
        charts["p6_D1"] = chart("D1", "D1: daily 200 EMA filter", d1, [("Daily 200 EMA", "c", de200, False)], ["Completed daily close above the 200 EMA: only BUY. Below: only SELL."],
                                form=forming(m, "D1"), levels=[level(de200.iloc[-1], "200 EMA")])
        charts["p6_H1"] = chart("H1", "H1: 200 EMA filter", h1, [("H1 200 EMA", "c", he200, False)], ["The last completed H1 close must be on the SAME side as the daily filter. If the two disagree, nothing is traded."],
                                form=forming(m, "H1"), levels=[level(he200.iloc[-1], "200 EMA")])
        zones = [dict(lo=x["lo"], hi=x["hi"], name=f"{x['tf']} {x['role']}", kind="buy" if x["role"] == "support" else "sell") for x in levels]
        plines = [level(p["trigger"], f"{p['name']} trigger", "buy" if p["side"] == "BUY" else "sell") for p in waiting]
        charts["p6_M15"] = chart("M15", "M15: entry zones, volume and confirmation", m15, [], [
            "Shaded bands are support and resistance zones the strategy can enter from (M15, H4, D1 swing levels with 2+ touches; H1 levels are used only as targets). The nearest few on each side are shown.",
            "A level changes role after 2 closes beyond its zone.", "Volume bars are compared with the average of the previous 20 candles: 1.2x or more is strong; below 1.0x is weak.",
            "Confirmation is always a CLOSED M15 candle. Pattern lines are flat breakout lines; no sloped trend line is used." + ("" if waiting else " No flag or triple-bottom pattern is waiting now.")],
            volume=dict(lines=[dict(value=num(1.2 * vol20, 0), name="1.2x"), dict(value=num(vol20, 0), name="1.0x")]), zones=zones, levels=plines)
    return sides, ["p6_D1", "p6_H1", "p6_M15"]


# ------------------------------------------------------------------------------------------------ h4b
def true_range(d):
    pc = d.close.shift(1)
    return pd.concat([d.high - d.low, (d.high - pc).abs(), (d.low - pc).abs()], axis=1).max(axis=1)


def m5_frame() -> pd.DataFrame:
    rows = json.loads(M5_FILE.read_text(encoding="utf-8"))["bars"]
    d = pd.DataFrame(rows, columns=["utc", "open", "high", "low", "close", "tick_volume"])
    d["utc"] = pd.to_datetime(d.utc, utc=True)
    return d


def h4b(m, charts, now, m5=None):
    m5 = m5_frame() if m5 is None else m5
    atr5 = float(true_range(m5).ewm(alpha=1 / 14, adjust=False).mean().iloc[-1])
    atr_h1 = float(true_range(m.h1).ewm(alpha=1 / 14, adjust=False).mean().iloc[-1])
    last = m5.utc.iloc[-1]
    ranges = []                                                              # sessions whose range has at least started, newest last
    for back in range(4, -1, -1):
        day = last.normalize() - pd.Timedelta(days=back)
        for name, a, b in (("London", 420, 480), ("New York", 810, 870)):
            start, end = day + pd.Timedelta(minutes=a), day + pd.Timedelta(minutes=b)
            x = m5[(m5.utc >= start) & (m5.utc < end)]
            if len(x):
                ranges.append(dict(name=name, start=start, end=end, hi=float(x.high.max()), lo=float(x.low.min()), done=last + pd.Timedelta(minutes=5) >= end))
    if not ranges:
        raise ValueError("no session range in the saved M5 candles")
    r = ranges[-1]
    import watch
    stop_until = watch.h4b_window_end(r["name"], r["end"])
    live = pd.Timestamp(now) < stop_until and pd.Timestamp(now) >= r["start"]
    window = live and r["done"] and pd.Timestamp(now) >= r["end"]
    import watch
    trail = watch.h4b_trailing()
    height, fits = r["hi"] - r["lo"], trail or r["hi"] - r["lo"] <= 2.0 * atr_h1
    vavg = m5.tick_volume.rolling(20).mean()
    need = 1.5 * float(m5.tick_volume.iloc[-19:].sum()) / 18.5               # the frozen average includes the signal candle itself
    ist = lambda t: t.tz_convert(D.IST).strftime("%H:%M")
    title = f"{r['name']} range {ist(r['start'])}-{ist(r['end'])} IST"
    sides = []
    for d, side, edge in ((1, "BUY", r["hi"]), (-1, "SELL", r["lo"])):
        word = "above" if d > 0 else "below"
        checks = [check(window, f"Time window open ({ist(r['end'])}-{ist(stop_until)} IST)"), check(None, f"M5 candle closes {word} {money(edge)}"), check(None, f"Volume of that candle above about {need:,.0f}")]
        if r["done"] and not fits:                                           # shown only when it blocks the session
            checks.insert(0, check(False, f"Range ${height:,.2f} is too wide (limit ${2 * atr_h1:,.2f})"))
        stop = 2.0 * atr5 if trail else min(abs(edge - (r["lo"] if d > 0 else r["hi"])), 1.5 * atr5)
        if trail:
            checks = checks[:2]                                                  # the trailing version has no volume filter
        state = "waiting" if not (window and fits) else "ready"
        head = "No trade from this range: it is too wide." if not fits else (f"{side} if an M5 candle closes {word} {money(edge)}{'' if trail else ' with high volume'}." if window else f"The {r['name']} range is still forming. Wait until {ist(r['end'])} IST; the lines can still move." if pd.Timestamp(now) < r["end"] else f"Window closed. Last {r['name']} range shown.")
        sides.append(side_box(side, state, head, checks, [["Stop (at the line)", f"about ${stop:,.2f}"], ["Target", "moves ahead (trailing)" if trail else "3 x the stop"]]))
    shown = m5.iloc[-BARS["M5"]:].reset_index(drop=True)
    idx = np.flatnonzero((shown.utc >= r["start"]) & (shown.utc < r["end"]))
    box = dict(from_=int(idx[0]), to=int(idx[-1]), lo=num(r["lo"]), hi=num(r["hi"]), name=f"{r['name']} range") if len(idx) else None
    charts["h4b_M5"] = chart("M5", "M5: session range, breakout and volume. " + title, m5, [], [
        f"The shaded box is the first hour of the {r['name']} session. Its top is the BUY line, its bottom the SELL line.",
        ("TRAILING BREAKOUT (demo): the first M5 CLOSE outside the box inside the time window. No volume or range-size filter." if trail else
         "Confirmation: an M5 candle CLOSES outside the box inside the time window, with volume above 1.5 x the 20-candle average (the line on the volume bars)."),
        ("Stop 2 x ATR; after +1R it follows 1R behind and the target moves ahead." if trail else "No moving average and no higher-timeframe trend filter: both BUY and SELL are possible.")], times=[t.isoformat() for t in m5.utc],
        volume=dict(avg=[num(1.5 * v, 0) for v in vavg.iloc[-len(shown):]], avg_name="1.5 x 20-candle average"), levels=[level(r["hi"], "BUY line", "buy"), level(r["lo"], "SELL line", "sell")], box=box)
    charts["h4b_H1"] = chart("H1", "H1: only for the range-size check", m.h1, [], [f"H1 ATR (14) is ${atr_h1:,.2f}. " + ("The trailing version does not use the range-size limit." if trail else f"A session range taller than 2 x this (${2 * atr_h1:,.2f}) is skipped."),
                                                                                 "H1 gives no trend direction to this strategy."], form=forming(m, "H1"))
    return sides, ["h4b_M5", "h4b_H1"]


# ------------------------------------------------------------------------------------------------ GB4 rule C
def gb4(m, charts):
    import watch
    x = watch.gb4_numbers(m)
    h1, h4, d1 = m.h1, m.h4, m.d1
    e20, e50 = h4.close.ewm(span=20, adjust=False).mean(), h4.close.ewm(span=50, adjust=False).mean()
    de200 = d1.close.ewm(span=200, adjust=False).mean()
    stop, rr = 1.5 * x["atr"], 4 if x["strong"] else 3
    gap = x["trigger"] - x["close"]
    buy = side_box("BUY", "ready" if x["first"] and gap >= 0 else "waiting",
                   f"Needs an H1 close above {money(x['trigger'])} with a strong green body and volume." if x["first"] and gap >= 0 else "Price is already beyond the range: a new first breakout is needed.",
                   [check(x["first"], "The last closed candle was not already a breakout"), check(None, f"H1 candle CLOSES above {money(x['trigger'])}"),
                    check(None, f"Green body of ${x['atr']:,.2f} or more (1 x ATR)"), check(None, f"Volume above about {x['volume']:,.0f} (10-candle average)")],
                   [["Trigger (moves each candle)", f"close above {money(x['trigger'])}"], [f"Example if filled at {money(x['trigger'])}", f"stop {money(x['trigger'] - stop)}"],
                    [f"Target ({rr} x stop, market {'strong' if x['strong'] else 'not strong'})", f"{money(x['trigger'] + rr * stop)}"],
                    ["Rule C", f"H1 close above {money(x['trigger'] + stop)} moves the stop there"]])
    sell = side_box("SELL", "blocked", "This strategy has no SELL side: SELL lost in the history test.", [check(False, "BUY only")], [])
    line = h1.high.shift(1).rolling(24).max()
    charts["gb4_H1"] = chart("H1", "H1: 24-candle breakout, candle body and volume", h1, [("24-candle high", "a", line, True)],
                             ["The dashed line is the highest high of the 24 candles BEFORE each candle. It is the only breakout line.",
                              "BUY needs a first H1 CLOSE above it, a green body of at least 1 x ATR (14) of the candle before, and volume above the average of the previous 10 candles.",
                              "Entry at the next candle. Stop 1.5 x ATR. Rule C: after an H1 close above +1R the stop moves to +1R."],
                             form=forming(m, "H1"), volume=dict(lines=[dict(value=num(x["volume"], 0), name="10-candle average")]), levels=[level(x["trigger"], "BUY trigger", "buy")])
    charts["gb4_H4"] = chart("H4", "H4: chooses the target (1:4 or 1:3)", h4, [("20 EMA", "a", e20, False), ("50 EMA", "b", e50, False)],
                             ["Strong market needs the last H4 close above the 20 EMA and the 20 EMA above the 50 EMA (and the daily check).", "These do not block a trade. They only choose the target."], form=D.forming_h4(m))
    charts["gb4_D1"] = chart("D1", "D1: chooses the target (daily 200 EMA)", d1, [("Daily 200 EMA", "c", de200, False)],
                             ["Strong market also needs the last completed daily close above the 200 EMA. Strong: target 1:4. Otherwise: 1:3."], form=forming(m, "D1"), levels=[level(de200.iloc[-1], "200 EMA")])
    return [buy, sell], ["gb4_H1", "gb4_H4", "gb4_D1"]


# ------------------------------------------------------------------------------------------------ moving-average demo (MA 1m, MA 5m)
def ma(raw: str, charts: dict):
    import watch
    x = watch.ma_snapshot(raw)
    tf = "M1" if raw in ("MA_M1", "MA_S1") else "M5"
    fast, slow = x["spans"]
    above = x["fast_now"] > x["slow_now"]
    extra = ("Every unprocessed closed M1 EMA 9/21 crossover is evaluated; no model score and no support or resistance rule." if raw in ("MA_M1", "MA_S1") else "Every 20/50 crossover before 23:12 server time; support and resistance only set the stop and target.")
    sides = []
    for d, name in ((1, "BUY"), (-1, "SELL")):
        possible = above == (d < 0)
        head = (f"Next possible signal: a {tf} close where EMA {fast} crosses {'above' if d > 0 else 'below'} EMA {slow}." if possible
                else f"EMA {fast} is already {'above' if d > 0 else 'below'} EMA {slow}: a {name} needs an opposite cross first.")
        checks = [check(None if possible else False, f"EMA {fast} crosses {'above' if d > 0 else 'below'} EMA {slow} at a candle close"),
                  check(True, "No model-score or S/R entry filter" if raw in ("MA_M1", "MA_S1") else "Before 23:12 server time")]
        sides.append(side_box(name, "ready" if possible else "waiting", head, checks, [["Stop and target at the current price", ("stop $2.50, target $4, stop to -$0.50 / +$1.50 / +$2.50 / +$3 at +$1.50 / +$2 / +$3 / +$3.50 (not moved in the first 8 minutes unless +$3)" if raw == "MA_S1" else "stop $6 from the entry; no fixed target") if raw in ("MA_M1", "MA_S1") else ((lambda p: "not known yet" if not p else f"stop {p['sl']:,.2f}, target {p['tp']:,.2f}" if p["ok"] else f"skipped: {p['why']}")((x.get("plans") or {}).get(name)))], ["Exit", "stop (moves to +$1 at +$5, then EMA line or trend and volume), trend over, or after 60 candles" if raw == "MA_M1" else "stop or target (both can move), or the opposite crossover; no time limit"]]))
    frame = pd.DataFrame([dict(time=b[0], open=b[1], high=b[2], low=b[3], close=b[4], tick_volume=b[5]) for b in x["bars"]])
    key = f"{raw.lower()}_{tf}"
    charts[key] = chart(tf, f"{tf}: EMA {fast} and EMA {slow}", frame, [(f"EMA {fast}", "a", pd.Series(x["fast"]), False), (f"EMA {slow}", "b", pd.Series(x["slow"]), False)],
                       [
    f"BUY: EMA {fast} crosses above EMA {slow}. SELL: EMA {fast} crosses below EMA {slow}. Only closed candles count.",
    extra,
    (
        "Stop $2.50 from the entry, target $4. At +$1 / +$2 / +$3 the stop moves to 0 / +$1 / +$2. One side at a time. Demo observation only." if raw == "MA_S1" else "Stop $6 from the entry, no fixed target. One side at a time. At +$5 the stop moves to +$1, then the exit is picked each candle: EMA line (strong move) or trend and volume. Demo observation only."
        if raw == "MA_M1"
        else "Stop beyond the level, at least $5. Once a completed candle is +$4, the stop follows $6 behind the best candle high/low (once per candle). Closes at the opposite crossover. Demo observation only."
    )
    ], times=[b[0] for b in x["bars"]], volume=dict())      # the saved times are already UTC
    return sides, [key]


def attach(items: list, m, now: datetime) -> dict:
    """Adds "sides" (BUY / SELL) and "charts" (keys) to every panel item and returns the charts. A problem in one strategy never removes the others."""
    charts: dict = {}
    try:
        info = p6_data()
    except Exception:
        info = None
    build = dict(GB4=lambda: gb4(m, charts), H4PB=lambda: h4pb(m, charts), H4B=lambda: h4b(m, charts, now), S4=lambda: s4(m, charts, now, False), S4N=lambda: s4(m, charts, now, True),
                 P6=lambda: p6(m, charts, "P6", info), P9b=lambda: p6(m, charts, "P9b", info), BTC=lambda: btc(charts), BTCH4B=lambda: ([], []),
                 MA1=lambda: ma("MA_M1", charts), MAS1=lambda: ma("MA_S1", charts), MA5=lambda: ma("MA_M5", charts), LB15=lambda: ([], []), LIQ5=lambda: ([], []))
    for item in items:
        try:
            item["sides"], item["charts"] = build[item["id"]]()
        except Exception as e:
            item["sides"], item["charts"], item["chart_error"] = [], [], type(e).__name__
    return charts
