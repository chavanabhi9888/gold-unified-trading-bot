"""MA demo tick, run by the scheduler every minute. Re-uses the generic execution functions of gold_unified.demo (account block, gates, order, protection check, sync) with its own configuration,
approval file and ledger.

  1. market closed and nothing open -> sleep, no MT5
  2. read GOLD M1 and M5 candles from the Standard terminal (read-only), apply the rules, save a snapshot for the dashboard
  3. not approved, or a locked rule file changed -> nothing is sent (signals are only written to the log)
  4. otherwise, with a signal or an open trade: demo terminal, verified demo account, kill switch, sync, 60-candle time limit, safety limits, order, Telegram, record everything
"""
from __future__ import annotations

import html
import json
import time
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from gold_unified import atomic

from . import APPROVAL, CONFIG, HEARTBEAT, LEDGER, LOCKED_FILES, M1_FAMILY, MARKET, MINUTES, NAMES, ROOT, SNAPSHOT, VERSIONS
from . import alerts, bounce, experiments, health, liquidity, reliability, rules, sr

STD_TERMINAL = "C:/Program Files/XMTrading MT5/terminal64.exe"
SERVER_TZ = ZoneInfo("Europe/Athens")
CHART_CANDLES = 100
WATCH_UNTIL_S, WATCH_PAUSE_S, WATCH_LAST_SECOND = 50.0, 3.0, 55      # profit lock: with a trade open, the tick keeps checking the price until just before the next tick


def _heartbeat(state: str, extra: dict | None = None) -> None:
    HEARTBEAT.parent.mkdir(parents=True, exist_ok=True)
    atomic.write_text(HEARTBEAT, json.dumps({"utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "state": state, **(extra or {})}))


def to_server(utc: datetime) -> datetime:
    return utc.astimezone(SERVER_TZ).replace(tzinfo=None)


def to_utc(server: datetime) -> datetime:
    return server.replace(tzinfo=SERVER_TZ).astimezone(timezone.utc)


def check_lock(cfg, root=ROOT) -> tuple[bool, str]:
    """The approved configuration holds the SHA-256 of every rule file; a missing or changed file means the approved rules are not the running rules."""
    from gold_unified.demo.config import config_hash
    want = (cfg.raw.get("lock") or {}).get("files") or {}
    bad = [f for f in LOCKED_FILES if not (root / f).exists() or want.get(f) != config_hash(root / f)]
    return (False, "rule files differ from the locked version: " + ", ".join(bad)) if bad else (True, "rules locked")


def approval_state(cfg, approval_path=None) -> tuple[bool, str]:
    from gold_unified.demo.config import check_approval
    ok, why = check_approval(cfg, approval_path or APPROVAL)
    if not ok:
        return False, why.replace("config/DEMO_APPROVAL.txt", "config/MA_DEMO_APPROVAL.txt")
    return check_lock(cfg)


def frame(rates, minutes: int, server_now: datetime):
    """MT5 rates -> closed candles, spread in dollars exactly as in the study (a zero is replaced by the last real one)."""
    import pandas as pd
    d = pd.DataFrame(rates)
    d["time"] = pd.to_datetime(d["time"], unit="s")
    d = d[d.time + pd.Timedelta(minutes=minutes) <= pd.Timestamp(server_now)].reset_index(drop=True)
    d["spread"] = d.spread.astype(float).where(d.spread > 0).ffill().fillna(35) * 0.01
    d["volume"] = d["tick_volume"].astype("int64")
    return d[["time", "open", "high", "low", "close", "volume", "spread"]]


def collect(mt5, now_utc: datetime) -> dict:
    """{'M1': frame, 'M5': frame} of closed candles from the Standard terminal. The caller holds the MT5 lock."""
    if not mt5.initialize(path=STD_TERMINAL, timeout=20000):
        raise RuntimeError(f"Standard terminal not reachable: {mt5.last_error()}")
    try:
        mt5.symbol_select("GOLD", True)
        m1 = mt5.copy_rates_from_pos("GOLD", mt5.TIMEFRAME_M1, 0, rules.M1_WINDOW)      # noqa: bar-limit (the study's facts need a long warm-up)
        m5 = mt5.copy_rates_from_pos("GOLD", mt5.TIMEFRAME_M5, 0, rules.M5_WINDOW)      # noqa: bar-limit (warm-up of the averages)
        d1 = mt5.copy_rates_from_pos("GOLD", mt5.TIMEFRAME_D1, 0, 120)                   # noqa: bar-limit (LIQ_M5 daily ATR, owner 11 Dec 2026)
    finally:
        mt5.shutdown()
    if m1 is None or m5 is None or len(m1) == 0 or len(m5) == 0:
        raise RuntimeError("no candles from the Standard terminal")
    now = to_server(now_utc)
    out = dict(M1=frame(m1, 1, now), M5=frame(m5, 5, now))
    if d1 is not None and len(d1):
        out["D1"] = frame(d1, 1440, now)                                                  # closed daily candles only (today's is still forming)
    return out


def level_text(level: float | None) -> str:
    """A support / resistance level for a reason text. There may be none; no price is put in its place."""
    return "none" if level is None else f"{level:.2f}"


def evaluate(data: dict, cfg, led, now_utc: datetime) -> tuple[list, dict, dict]:
    """(signals, candles to mark, decisions) of every strategy, each judged on its own: an error in one never takes away the others' signals.
    A failed strategy gets no candle mark, so it is looked at again on the next tick. Failures are counted and reported by ma_demo.health; they are not a failure of the tick."""
    signals, mark, decisions, results = [], {}, {}, {}
    for name, scfg in cfg.strategies.items():
        try:
            got = _evaluate_one(name, scfg, data, cfg, led, now_utc)
        except Exception as e:
            results[name] = e
            led.log("ERROR", "evaluate", f"{name}: {type(e).__name__}: {e}; the other strategy continues")
            decisions[name] = dict(cross=0, signal=False, why=f"evaluation failed: {type(e).__name__}")
            continue
        signals += got[0]
        mark.update(got[1])
        decisions.update(got[2])
        results[name] = True if got[3] else None
    try:
        health.record(led, {n: r for n, r in results.items() if cfg.strategies[n].enabled}, reliability.flags(cfg), time.time())
    except Exception as e:                                                    # health bookkeeping never costs a signal
        led.log("ERROR", "health", f"{type(e).__name__}: {e}")
    return signals, mark, decisions


def _evaluate_bounce(name: str, scfg, data: dict, led, now_utc: datetime) -> tuple[list, dict, dict, bool]:
    """SR_M15 (owner, 8 Dec 2026): judged once on every closed 15-minute candle; one position at a time; only the owner's typed levels."""
    from gold_unified.demo.model import DemoSignal
    from gold_unified.store import signal_id
    m5 = data["M5"]
    if not scfg.enabled or not len(m5):
        return [], {}, {}, False
    m15 = bounce.m15_of(m5, m5.time.iat[-1] + timedelta(minutes=5))
    if not len(m15):
        return [], {}, {}, False
    bar = m15.time.iat[-1].to_pydatetime()
    if led.get_state(f"last_bar:{name}") == str(bar):
        return [], {}, {}, False
    mark = {name: str(bar)}
    close = float(m15.close.iat[-1])
    x = bounce.setup(m15, sr.manual_levels(now_utc, close), sr.ASSUMED_SPREAD)
    decisions = {name: dict(cross=x["side"], signal=x["signal"], why=x["why"], bar=str(bar))}
    if not x["signal"]:
        return [], mark, decisions, True
    closed = to_utc(bar + timedelta(minutes=15))
    age_s = (now_utc - closed).total_seconds()
    if not 0 <= age_s <= 60 * scfg.max_signal_age_min:
        return [], mark, decisions, True
    side = x["side"]
    sid = signal_id(name, VERSIONS[name], MARKET, str(bar), side)
    if any(t.get("strategy") == name for t in led.open_trades()):
        decisions[name] = dict(decisions[name], signal=False, why=x["why"] + "; NO TRADE: a trade of this bot is already open")
        led.log("INFO", "sr_skip", f"{name} candle {bar}: a trade of this bot is already open; signal {sid} not traded")
        return [], mark, decisions, True
    signal = DemoSignal(signal_id=sid, strategy=name, version=VERSIONS[name], market=MARKET, symbol=scfg.resolve_symbol(MARKET), direction=side, bar_time=str(bar), timeframe="M15",
                        signal_time_utc=closed.isoformat(), entry_ref=close, sl=x["sl"], tp=x["tp"], news_class="VALID", group="GOLD", reason=x["why"], source="ma_demo on Standard GOLD candles",
                        payload=dict(atr=x["atr"], support=x["support"], resistance=x["resistance"], kind=x["kind"]), ref_close=close, ref_feed="standard")
    led.set_state(f"sr_kind:{sid}", x.get("trail", x["kind"]))                                    # how this trade's stop trails
    return [signal], mark, decisions, True


def _evaluate_liq(name: str, scfg, data: dict, led, now_utc: datetime) -> tuple[list, dict, dict, bool]:
    """LIQ_M5 (owner, 11 Dec 2026, ma_demo/liquidity.py): judged once on every closed 5-minute candle; one position at a time."""
    from gold_unified.demo.model import DemoSignal
    from gold_unified.store import signal_id
    m5 = data["M5"]
    if not scfg.enabled or not len(m5):
        return [], {}, {}, False
    bar = m5.time.iat[-1].to_pydatetime()
    if led.get_state(f"last_bar:{name}") == str(bar):
        return [], {}, {}, False
    mark = {name: str(bar)}
    close = float(m5.close.iat[-1])
    x = liquidity.setup(m5, data.get("D1"), bar + timedelta(minutes=5), sr.ASSUMED_SPREAD)
    decisions = {name: dict(cross=x["side"], signal=x["signal"], why=x["why"], bar=str(bar))}
    if not x["signal"]:
        return [], mark, decisions, True
    closed = to_utc(bar + timedelta(minutes=5))
    age_s = (now_utc - closed).total_seconds()
    if not 0 <= age_s <= 60 * scfg.max_signal_age_min:
        return [], mark, decisions, True
    side = x["side"]
    sid = signal_id(name, VERSIONS[name], MARKET, str(bar), side)
    if any(t.get("strategy") == name for t in led.open_trades()):
        decisions[name] = dict(decisions[name], signal=False, why=x["why"] + "; NO TRADE: a trade of this bot is already open")
        led.log("INFO", "liq_skip", f"{name} candle {bar}: a trade of this bot is already open; signal {sid} not traded")
        return [], mark, decisions, True
    signal = DemoSignal(signal_id=sid, strategy=name, version=VERSIONS[name], market=MARKET, symbol=scfg.resolve_symbol(MARKET), direction=side, bar_time=str(bar), timeframe="M5",
                        signal_time_utc=closed.isoformat(), entry_ref=close, sl=x["sl"], tp=x["tp"], news_class="VALID", group="GOLD", reason=x["why"], source="ma_demo on Standard GOLD candles",
                        payload=dict(atr=x["atr"], level=x["level"]), ref_close=close, ref_feed="standard")
    return [signal], mark, decisions, True


def _evaluate_one(name: str, scfg, data: dict, cfg, led, now_utc: datetime) -> tuple[list, dict, dict]:
    """Evaluate every unprocessed MA_M1 closed candle; MA_M5 remains latest-candle only."""
    from gold_unified.demo.model import DemoSignal
    from gold_unified.demo.safety import adaptive_ma_stop, adaptive_ma_target
    from gold_unified.store import signal_id

    if name == bounce.NAME:
        return _evaluate_bounce(name, scfg, data, led, now_utc)
    if name == liquidity.NAME:
        return _evaluate_liq(name, scfg, data, led, now_utc)
    signals, mark, decisions = [], {}, {}
    judged = True                                                             # False: there was nothing to judge this time (no health result)
    for _ in (name,):                                                         # one pass: "continue" below means "nothing more for this strategy"
        minutes = MINUTES[name]
        d = data["M1" if minutes == 1 else "M5"]
        if not scfg.enabled or not len(d):
            judged = False
            continue

        latest_bar = d.time.iat[-1].to_pydatetime()
        cursor = led.get_state(f"last_bar:{name}")

        if name in M1_FAMILY:
            # If the saved cursor is present, process every later candle.
            # On first run / cursor loss, only inspect the newest closed candle:
            # never replay an unknown historical backlog.
            cursor_idx = None
            if cursor:
                matches = d.index[d.time.astype(str) == str(cursor)].tolist()
                if matches:
                    cursor_idx = matches[-1]
            if cursor_idx is None:
                scan_indices = [len(d) - 1]
            else:
                scan_indices = list(range(max(cursor_idx + 1, rules.M1_NEEDED - 1), len(d)))

            mark[name] = str(latest_bar)
            if not scan_indices:
                judged = False
                decisions[name] = dict(cross=0, signal=False, why="no unprocessed M1 candles", bar=str(latest_bar))
                continue

            f, slow, crosses = rules.averages(d, 9, 21)
            atrs = rules.atr14(d)
            for idx in scan_indices:
                side = int(crosses[idx])
                bar = d.time.iat[idx].to_pydatetime()
                closed = to_utc(bar + timedelta(minutes=1))
                age_s = (now_utc - closed).total_seconds()
                fresh = 0 <= age_s <= 60 * scfg.max_signal_age_min
                if not side:
                    if idx == scan_indices[-1]:
                        decisions[name] = dict(cross=0, signal=False, why="no EMA 9/21 cross on the newest unprocessed candle", bar=str(bar))
                    continue

                close_price = float(d.close.iat[idx])
                atr = float(atrs.iat[idx])
                decision = dict(cross=side, signal=bool(atr > 0), atr=atr, stop_dist=atr,
                                close=close_price, bar=str(bar),
                                why="EMA 9/21 bullish crossover" if side > 0 else "EMA 9/21 bearish crossover")
                decisions[name] = decision
                sid = signal_id(name, VERSIONS[name], MARKET, str(bar), side)

                if not atr > 0:
                    led.log("WARN", "invalid_atr", f"{name} candle {bar}: ATR is not positive; signal {sid} skipped")
                    continue
                if not fresh:
                    led.log("INFO", "stale_signal", f"{name} crossover on {bar} is {age_s:.1f}s old; maximum age is {60 * scfg.max_signal_age_min}s; skipped")
                    continue

                # Freeze S/R from completed candles as of this signal. These levels are
                # never recalculated from post-entry candles (no look-ahead).
                sr_as_of = bar + timedelta(minutes=1)
                lows, highs = sr.levels(data["M5"], sr_as_of)
                support, resistance = sr.nearest(lows, highs, close_price)
                if name == "MA_M1":                                                  # owner 7 Dec 2026: near a support only BUY, near a resistance only SELL (same $4 rule as MA 5m)
                    b_sup, b_res, mine = sr.block_levels(now_utc, close_price, support, resistance)           # owner 8 Dec 2026: his / her own dashboard levels, while fresh
                    blocked = sr.near_level(side, close_price, b_sup, b_res)
                    if blocked and mine:
                        blocked += " (your own level)"
                    if blocked:
                        led.log("INFO", "sr_skip", f"{name} {'BUY' if side > 0 else 'SELL'} candle {bar}: {blocked}; signal {sid} not traded")
                        continue
                if name in ("MA_M1", "MA_S1"):
                    flat = sr.m1_flat(d.iloc[:idx + 1])                               # owner 10 Dec 2026 (MA_M1), 11 Dec 2026 (MA_S1): 15-minute ADX 25 or more, else no entry
                    if flat:
                        led.log("INFO", "flat_skip", f"{name} {'BUY' if side > 0 else 'SELL'} candle {bar}: {flat}; signal {sid} not traded")
                        continue
                refused = sr.m1_entry_check(d.iloc[:idx + 1], side, support, resistance)         # owner 8 Dec 2026: 1m trend against the entry, or a reversal pattern (hammer, W, M) at the M5 / M15 level
                if refused:
                    led.log("INFO", "trend_skip", f"{name} {'BUY' if side > 0 else 'SELL'} candle {bar}: {refused}; signal {sid} not traded")
                    continue
                frozen = {"atr": atr, "support": support, "resistance": resistance}
                entry = close_price + (sr.ASSUMED_SPREAD if side > 0 else 0.0)
                dist = adaptive_ma_stop(entry, side, frozen, scfg, sr.ASSUMED_SPREAD)       # provisional levels; the executor measures them again from the actual fill
                sl = entry - side * dist
                tp, rr, _ = adaptive_ma_target(entry, side, dist, frozen, scfg)
                try:                                                                # recorded only: never blocks or changes an entry
                    diag = experiments.entry_diagnostics(d, idx, data["M5"], side)
                except Exception as e:
                    diag = dict(error=type(e).__name__)
                word = "above" if side > 0 else "below"
                quiet = sr.s1_quiet(d.iloc[:idx + 1]) if name in M1_FAMILY else None          # MA 1m and MA_S1: weak volume + sideways (used when another trade of the same strategy is open)
                signals.append(DemoSignal(
                    signal_id=sid, strategy=name, version=VERSIONS[name], market=MARKET,
                    symbol=scfg.resolve_symbol(MARKET), direction=side, bar_time=str(bar),
                    timeframe="M1", signal_time_utc=closed.isoformat(), entry_ref=close_price,
                    sl=sl, tp=tp, sl_dist=dist, news_class="VALID", group="GOLD",
                    reason=(f"EMA 9 crossed {word} EMA 21 on a closed M1 candle; stop {dist:.2f}; target {dist * rr:.2f}; at best +1.5 / +2 / +3 the stop moves to -0.5 / +1.5 / +2.5, then follows {sr.S1_FOLLOW_GAP:g} behind" if name == "MA_S1" else
                            f"EMA 9 crossed {word} EMA 21 on a closed M1 candle; stop {dist:.2f}; no fixed target (safety target {dist * rr:.2f}); after +{sr.M1_ARM:g} the stop goes to +{sr.M1_FIRST_LOCK:g} and follows the EMA line or trend and volume, picked each candle"),
                    source="ma_demo on Standard GOLD candles",
                    payload={"atr": atr, "stop_dist": dist, "risk_reward": rr,
                             "support": support, "resistance": resistance,
                             "sr_frozen_as_of": sr_as_of.isoformat(), "diag": diag, "quiet": quiet},
                    ref_close=close_price, ref_feed="standard"
                ))
            continue

        # MA_M5: one position at a time. A crossover printed while an M5
        # position is open is deliberately consumed; re-entry requires a later
        # newly closed EMA 20/50 crossover after the position is flat.
        if any(t.get("strategy") == "MA_M5" for t in led.open_trades()):
            judged = False
            mark[name] = str(latest_bar)
            decisions[name] = dict(cross=0, signal=False,
                                    why="MA_M5 position already open; wait for it to close and then a new EMA 20/50 crossover",
                                    bar=str(latest_bar))
            continue

        # MA_M5: retain the original single-latest-candle rule and S/R plan.
        if cursor == str(latest_bar):
            judged = False
            continue
        mark[name] = str(latest_bar)
        x = rules.DECIDE[name](d)
        decisions[name] = dict(x, bar=str(latest_bar))
        closed = to_utc(latest_bar + timedelta(minutes=minutes))
        age_s = (now_utc - closed).total_seconds()
        fresh = 0 <= age_s <= 60 * scfg.max_signal_age_min
        if not x["signal"]:
            continue
        side = x["cross"]
        as_of = latest_bar + timedelta(minutes=minutes)
        lows, highs, pv = sr.levels_pivots(data["M5"], as_of)                                # owner 8 Dec 2026 (Reel rules): the daily pivots are levels too
        support, resistance = sr.nearest(lows, highs, x["close"])
        swing = sr.swing_level(data["M5"], as_of, side)
        p = sr.plan(side, x["close"], sr.ASSUMED_SPREAD, support, resistance, x["stop_dist"] / rules.STOP_ATR, swing=swing)
        reel = sr.reel_session(closed) or sr.pivot_side(side, x["close"], pv)
        b_sup, b_res, mine = sr.block_levels(now_utc, x["close"], support, resistance)       # owner 8 Dec 2026: own dashboard levels, while fresh
        blocked = sr.near_level(side, x["close"], b_sup, b_res)                              # owner 7 Dec 2026: not into a near support / resistance
        if blocked and mine:
            blocked += " (your own level)"
        if reel:
            p = dict(p, ok=False, why=reel)
        elif blocked:                                                                      # owner 7 Dec 2026: a trade at the level is allowed only when the 1-hour trend backs it
            trend = sr.h1_trend(data["M5"], latest_bar + timedelta(minutes=minutes))
            word_t = "up" if trend > 0 else "down" if trend < 0 else "unknown"
            if trend == side:
                p = dict(p, why=p["why"] + f"; {blocked}, allowed: the 1h trend is {word_t}")
            else:
                p = dict(p, ok=False, why=f"{blocked}, and the 1h trend ({word_t}) does not back a {'BUY' if side > 0 else 'SELL'}")
        decisions[name] = dict(x, bar=str(latest_bar), signal=p["ok"], why=x["why"] + ("; " if p["ok"] else "; NO TRADE: ") + p["why"])
        if not fresh:
            continue
        sid = signal_id(name, VERSIONS[name], MARKET, str(latest_bar), side)
        if not p["ok"]:
            led.log("INFO", "sr_skip", f"{name} {'BUY' if side > 0 else 'SELL'} candle {latest_bar}: {p['why']}; signal {sid} not traded")
            continue
        word = "above" if side > 0 else "below"
        fast, slow_span = rules.SPANS[name]
        signals.append(DemoSignal(signal_id=sid, strategy=name, version=VERSIONS[name], market=MARKET, symbol=scfg.resolve_symbol(MARKET), direction=side,
                                  bar_time=str(latest_bar), timeframe="M5", signal_time_utc=closed.isoformat(), entry_ref=x["close"], sl=p["sl"], tp=p["tp"],
                                  news_class="VALID", group="GOLD", reason=f"EMA {fast} crossed {word} EMA {slow_span}; {x['why']}; support {level_text(support)}, resistance {level_text(resistance)}; {p['why']}",
                                  source="ma_demo on Standard GOLD candles", payload=dict({k: x[k] for k in ("score", "cut", "atr") if k in x}, support=support, resistance=resistance, swing=swing), ref_close=x["close"], ref_feed="standard"))
    return signals, mark, decisions, judged


def save_snapshot(data: dict, decisions: dict, now_utc: datetime, path=None) -> None:
    """What the dashboard shows: the last candles with the two averages, the newest decision and the last cross of each strategy."""
    path = path or SNAPSHOT
    try:
        old = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        old = {}
    out = dict(updated=now_utc.isoformat(timespec="seconds"), strategies={})
    for name, (fast, slow) in rules.SPANS.items():
        minutes = MINUTES[name]
        d = data["M1" if minutes == 1 else "M5"]
        f, s, cross = rules.averages(d, fast, slow)
        tail = d.iloc[-CHART_CANDLES:]
        bars = [[to_utc(t.to_pydatetime()).isoformat(), float(o), float(h), float(lo), float(c), int(v)] for t, o, h, lo, c, v in
                zip(tail.time, tail.open, tail.high, tail.low, tail.close, tail.volume)]
        before = (old.get("strategies") or {}).get(name) or {}
        last_cross = before.get("last_cross")
        x = decisions.get(name)
        if x and x["cross"]:
            last_cross = dict(bar_close=to_utc(datetime.fromisoformat(x["bar"]) + timedelta(minutes=minutes)).isoformat(), side=x["cross"], signal=x["signal"], why=x["why"], score=x.get("score"))
        atr = float(rules.atr14(d).iat[-1])
        m5 = data["M5"]
        as_of5 = m5.time.iat[-1] + timedelta(minutes=5)
        lows, highs, _pv = sr.levels_pivots(m5, as_of5) if name == "MA_M5" else (*sr.levels(m5, as_of5), None)
        support, resistance = sr.nearest(lows, highs, float(d.close.iat[-1]))
        plans = {side: sr.plan(1 if side == "BUY" else -1, float(d.close.iat[-1]), sr.ASSUMED_SPREAD, support, resistance, atr,
                               swing=sr.swing_level(m5, as_of5, 1 if side == "BUY" else -1) if name == "MA_M5" else None) for side in ("BUY", "SELL")}
        out["strategies"][name] = dict(support=support, resistance=resistance, plans=plans, bars=bars, fast=[round(float(v), 3) for v in f.iloc[-CHART_CANDLES:]], slow=[round(float(v), 3) for v in s.iloc[-CHART_CANDLES:]], spans=[fast, slow],
                                       fast_now=float(f.iat[-1]), slow_now=float(s.iat[-1]), close=float(d.close.iat[-1]), atr=atr, candles=int(len(d)), last_cross=last_cross,
                                       )
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic.write_text(path, json.dumps(out))


def manage_time_limit(mt5, cfg, led, approval_path=None) -> int:
    """Close an MA_M1 trade once 60 candles (counted from the entry candle) have finished. MA_M5 has no time limit: it closes at the next opposite crossover (manage_lock)."""
    from gold_unified.demo import executor as ex
    closed = 0
    for t in led.open_trades():
        pos = (mt5.positions_get(ticket=t["ticket"]) or [None])[0]
        if pos is None:
            continue
        if t["strategy"] == liquidity.NAME:                                                # owner 11 Dec 2026: closed at the end of the broker day of the entry
            opened = datetime.fromtimestamp(int(pos.time), timezone.utc).replace(tzinfo=None)      # MT5 position time is broker server time
            if liquidity.day_end_due(to_server(datetime.now(timezone.utc)), opened):
                closed += int(reliability.close(mt5, cfg, led, pos, "LIQ_M5: end of the broker day", "time_stop"))
            continue
        if t["strategy"] == bounce.NAME:                                                   # no time limit; only closed before the weekend (Friday 20:30 UTC)
            now_u = datetime.now(timezone.utc)
            if now_u.weekday() == 4 and now_u.hour * 60 + now_u.minute >= sr.REEL_FRIDAY_END:
                closed += int(reliability.close(mt5, cfg, led, pos, "SR_M15: Friday 20:30 UTC close", "time_stop"))
            continue
        if t["strategy"] == "MA_M5":                                                       # owner 8 Dec 2026 (Reel rules): close at 07:00 UTC and on Friday 20:30 UTC; no other time limit
            now_u = datetime.now(timezone.utc)
            due = sr.reel_close_due(now_u, to_utc(datetime.fromtimestamp(int(pos.time), timezone.utc).replace(tzinfo=None)))
            if due:
                closed += int(reliability.close(mt5, cfg, led, pos, f"MA_M5 session end: {due}", "time_stop"))
            continue
        minutes = MINUTES[t["strategy"]]
        rates = mt5.copy_rates_from_pos(t["symbol"], mt5.TIMEFRAME_M1 if minutes == 1 else mt5.TIMEFRAME_M5, 1, rules.HOLD_CANDLES + 10)   # noqa: bar-limit (candles since the entry)
        entry_bar = int(pos.time) // (60 * minutes) * (60 * minutes)
        seen = sum(1 for b in (rates if rates is not None else []) if int(b["time"]) >= entry_bar)
        if seen >= rules.HOLD_CANDLES:
            closed += int(reliability.close(mt5, cfg, led, pos, f"time limit: {rules.HOLD_CANDLES} candles", "time_stop"))
    return closed


def enforce_kill(mt5, cfg, led) -> dict:
    """Kill file, tripped state, and an automatic stop on THIS bot's own loss (closed plus open) against the starting balance. The account is shared, so account equity is not used."""
    from gold_unified.demo import executor as ex
    from gold_unified.demo.safety import kill_status, trip_kill
    a = mt5.account_info()
    if led.get_state("start_balance") is None and a is not None:
        led.set_state("start_balance", a.balance)
    start = led.get_state("start_balance")
    if start and not led.get_state("kill"):
        loss = sum(float(t["net_pnl"] or 0.0) for t in led.closed_trades()) + sum(float(p.profit) for p in ex._positions(mt5, cfg))
        pct = 100.0 * loss / float(start)
        if pct <= -cfg.risk["kill_on_drawdown_pct"]:
            trip_kill(led, f"MA demo loss {pct:.1f}% of the starting balance reached the limit -{cfg.risk['kill_on_drawdown_pct']}%")
    killed, why = kill_status(cfg, led)
    closed = 0
    if killed:
        for p in ex._positions(mt5, cfg):
            closed += int(reliability.close(mt5, cfg, led, p, f"emergency kill switch: {why}", "kill_switch"))
    return dict(killed=killed, reason=why, flattened=closed)


def note_m1_mode(led, ticket: int, mode: str) -> None:
    """Records which exit an open MA_M1 trade is using, and every switch, for the dashboard."""
    name = sr.M1_MODE_NAMES[mode]
    if led.get_state(f"m1_mode:{ticket}") == name:
        return
    led.set_state(f"m1_mode:{ticket}", name)
    at = datetime.now(timezone.utc).astimezone(ZoneInfo("Asia/Kolkata")).strftime("%H:%M")
    past = [x for x in (led.get_state(f"m1_mode_history:{ticket}") or "").split("; ") if x]
    led.set_state(f"m1_mode_history:{ticket}", "; ".join((past + [f"{at} {name}"])[-20:]))
    led.log("INFO", "m1_exit_switch", f"ticket {ticket}: exit is now {name}")


def quick_close(mt5, cfg, led, pos, strategy: str, side: int, price: float, tick) -> bool:
    """Close an MA_M1 / MA_S1 trade that never reached +sr.QUICK_GAIN (see sr.quick_exit). True when it was closed."""
    saved = led.get_state(f"best:{pos.ticket}")
    best = float(price if saved is None else (max if side > 0 else min)(float(saved), price))
    led.set_state(f"best:{pos.ticket}", best)
    now, opened = getattr(tick, "time", None), getattr(pos, "time", None)
    held = None if not now or not opened else float(now) - float(opened)
    if not sr.quick_exit(strategy, held, side * (best - pos.price_open)):
        return False
    ticks = getattr(mt5, "copy_ticks_range", None)                          # a +1 between two 3-second checks still counts
    got = ticks(pos.symbol, int(opened), int(now) + 1, mt5.COPY_TICKS_ALL) if ticks else None
    if got is not None and len(got):
        prices = got["bid"] if side > 0 else got["ask"]
        best = (max if side > 0 else min)(best, float(prices.max() if side > 0 else prices.min()))
        led.set_state(f"best:{pos.ticket}", best)
        if not sr.quick_exit(strategy, held, side * (best - pos.price_open)):
            return False
    return bool(reliability.close(mt5, cfg, led, pos, f"quick exit: no +{sr.QUICK_GAIN:g} within {held:.0f} seconds", "time_stop"))


def manage_lock(mt5, cfg, led, approval_path=None) -> dict:
    """Manage MA stops. MA_M5 trails until the first opposite completed M5
    EMA20/50 cross and then closes the trade. MA_M1: +1.00 lock after +5.00, then the exit is picked per candle (sr.m1_exit_step).
    """
    import pandas as pd
    from gold_unified.demo import executor as ex
    from gold_unified.demo.freeze import frozen
    out = dict(moved=0, closed=0)
    fix = reliability.flags(cfg)
    for t in led.open_trades():
        pos = (mt5.positions_get(ticket=t["ticket"]) or [None])[0]
        if pos is None or reliability.pending_close(led, t["ticket"]):          # a pending close is retried by reliability.run_pending
            continue
        side = 1 if pos.type == mt5.POSITION_TYPE_BUY else -1
        tick, sym = mt5.symbol_info_tick(pos.symbol), mt5.symbol_info(pos.symbol)
        if tick is None or sym is None:
            continue
        price = tick.bid if side > 0 else tick.ask

        if t["strategy"] == liquidity.NAME:                                    # owner 11 Dec 2026: fixed stop and target, no trailing, no lock
            continue
        if t["strategy"] == "MA_M5":
            initial_sl = t.get("sl_initial")
            if initial_sl is None:
                led.log("ERROR", "m5_trailing_no_initial_sl",
                        f"ticket {pos.ticket}: initial SL missing; M5 trailing skipped")
                continue
            initial_risk = abs(float(pos.price_open) - float(initial_sl))
            if initial_risk <= sr.TOL:
                led.log("ERROR", "m5_trailing_invalid_risk",
                        f"ticket {pos.ticket}: initial risk is not positive")
                continue

            # Owner, 3 Dec 2026: the trade is closed at the first opposite EMA 20/50 crossover on a completed M5 candle that closed after the entry.
            # An unavailable or short feed leaves the broker stop and target as they are until the candles can be read again.
            rates = mt5.copy_rates_from_pos(pos.symbol, mt5.TIMEFRAME_M5, 1, rules.M5_WINDOW)
            if rates is None or len(rates) < rules.M5_NEEDED:
                if led.get_state(f"m5_trail_feed_warned:{pos.ticket}") != "1":
                    led.log("WARN", "m5_trailing_feed_unavailable",
                            f"ticket {pos.ticket}: insufficient completed M5 candles; no crossover exit or trailing until they are readable")
                    led.set_state(f"m5_trail_feed_warned:{pos.ticket}", "1")
                continue
            frame = pd.DataFrame(rates).sort_values("time").reset_index(drop=True)
            frame["time"] = pd.to_datetime(frame["time"], unit="s")
            crosses = rules.averages(frame, 20, 50)[2]
            bar_key = f"m5_trail_bar:{pos.ticket}"
            last_bar = led.get_state(bar_key)
            entry_epoch = getattr(pos, "time", None)
            entry_time = pd.to_datetime(int(entry_epoch), unit="s") if entry_epoch else frame.time.iat[-1]
            # every completed candle that closed after the entry and was not looked at yet (also after a gap: PC asleep, bot paused)
            fresh = (frame.time + pd.Timedelta(minutes=5) > entry_time)
            if last_bar is not None:
                fresh &= frame.time > pd.Timestamp(last_bar)
            against = [i for i in frame.index[fresh] if int(crosses[i]) == -side]
            if against:
                cross_bar = str(frame.time.iat[against[0]])
                done = reliability.close(mt5, cfg, led, pos, f"MA_M5 opposite EMA20/50 crossover on the completed M5 candle {cross_bar}", "opposite_cross")
                out["closed"] += int(done)
                if done:
                    led.log("INFO", "m5_opposite_cross_exit", f"ticket {pos.ticket}: closed at the opposite crossover of {cross_bar}")
                continue                                                # a failed close is tried again at the next check
            led.set_state(bar_key, str(frame.time.iat[-1]))

            saved = led.get_state(f"best:{pos.ticket}")
            best = price if saved is None else (max if side > 0 else min)(float(saved), price)
            led.set_state(f"best:{pos.ticket}", best)

            new_sl = pos.sl
            if frozen("MA_M5"):                                                # owner 11 Dec 2026: trailing paused (config/TRAILING_FREEZE.txt); the crossover exit above still applies
                continue
            # owner, 7 Dec 2026: no price-by-price trailing. The stop only follows the best candle extreme of COMPLETED M5 candles that opened after the entry (so it changes at most once per candle);
            # the trade then runs until the next opposite EMA 20/50 crossover or this stop.
            after = frame[frame.time >= entry_time]
            extreme = None if after.empty else float(after.high.max() if side > 0 else after.low.min())
            candidate = sr.lock_stop_candle(side, pos.price_open, extreme, pos.sl)
            half = sr.m5_half_lock(side, pos.price_open, best, pos.sl)                   # owner 10 Dec 2026: from +10, keep at least half of the best gain
            trail_word = "candle trail"
            if half is not None and (candidate is None or side * (half - candidate) > 0):
                candidate, trail_word = half, f"half-profit lock (best {best:.2f})"
            if candidate is not None:
                candidate = round(candidate, sym.digits)
                gap = side * (price - candidate)
                if gap <= 0:
                    out["closed"] += int(reliability.close(mt5, cfg, led, pos,
                        f"MA_M5 {trail_word}: price is already through the locked stop", "trailing_stop", level=candidate))
                    continue
                if gap > (getattr(sym, "trade_stops_level", 0) or 0) * sym.point:
                    new_sl = candidate

            new_tp = pos.tp
            if pos.tp:
                tp_gap_key = f"m5_tp_previous_gap:{pos.ticket}"
                previous_gap = led.get_state(tp_gap_key)
                extension = sr.m5_tp_extension(side, float(pos.tp), price, initial_risk,
                                               None if previous_gap is None else float(previous_gap))
                if extension is not None:
                    candidate_tp = round(extension, sym.digits)
                    # Never move TP backward, including after broker rounding.
                    if side * (candidate_tp - float(pos.tp)) > 0.005:
                        new_tp = candidate_tp
                led.set_state(tp_gap_key, side * (float(new_tp) - price))

            if new_sl != pos.sl or new_tp != pos.tp:
                if reliability.modify(mt5, cfg, led, pos, new_sl, new_tp,
                                      f"MA_M5 {trail_word if new_sl != pos.sl else 'candle trail'}: SL {new_sl:.2f}, TP {new_tp:.2f}", approval_path):
                    out["moved"] += int(new_sl != pos.sl)
                    if new_tp != pos.tp:
                        count_key = f"m5_tp_extensions:{pos.ticket}"
                        count = int(led.get_state(count_key) or 0) + 1
                        led.set_state(count_key, count)
                        led.log("INFO", "m5_tp_extended",
                                f"ticket {pos.ticket}: TP extension {count}; {pos.tp:.2f} -> {new_tp:.2f} (+1R)")
            continue

        if t["strategy"] == bounce.NAME and frozen(bounce.NAME):              # owner 11 Dec 2026: trailing / weak-stop / half lock paused (config/TRAILING_FREEZE.txt)
            continue
        if t["strategy"] == bounce.NAME:                                       # owner 8 Dec 2026: the stop is judged only on CLOSED 15-minute candles (bounce.new_stop)
            rates = mt5.copy_rates_from_pos(pos.symbol, mt5.TIMEFRAME_M15, 1, 100)       # noqa: bar-limit (candles since the entry)
            opened = getattr(pos, "time", None)
            if rates is None or not len(rates) or not opened or t.get("sl_initial") is None:
                continue
            f = pd.DataFrame(rates).sort_values("time").reset_index(drop=True)
            want = bounce.new_stop(led.get_state(f"sr_kind:{t.get('signal_id')}") or "bounce", side, pos.price_open, float(t["sl_initial"]), pos.tp, f[f.time >= int(opened) // 900 * 900])
            weak = bounce.weak_stop(side, pos.price_open, sr.manual_levels(datetime.now(timezone.utc), price), f, int(opened))          # owner 9 Dec 2026: lost momentum beyond a level
            if weak is not None and (want is None or side * (weak - want) > 0):
                want = weak
            saved = led.get_state(f"best:{pos.ticket}")
            best = float(price if saved is None else (max if side > 0 else min)(float(saved), price))
            led.set_state(f"best:{pos.ticket}", best)
            half = bounce.half_lock(side, pos.price_open, best, pos.sl)                # owner 10 Dec 2026: from +10, keep at least half of the best gain
            sr_word = "trail on closed 15m candles"
            if half is not None and (want is None or side * (half - want) > 0):
                want, sr_word = half, f"half-profit lock (best {best:.2f})"
            if want is None:
                continue
            new_sl = round(want, sym.digits)
            if side * (new_sl - pos.sl) <= 0.005:                              # the stop never moves back
                continue
            if side * (price - new_sl) <= 0:
                out["closed"] += int(reliability.close(mt5, cfg, led, pos, f"SR_M15: price already back at the stop to be set {new_sl:.2f}", "trailing_stop", level=new_sl))
            elif side * (price - new_sl) > (getattr(sym, "trade_stops_level", 0) or 0) * sym.point:
                out["moved"] += int(reliability.modify(mt5, cfg, led, pos, new_sl, pos.tp, f"SR_M15 {sr_word}: stop to {new_sl:.2f}", approval_path))
            continue

        if t["strategy"] in M1_FAMILY and quick_close(mt5, cfg, led, pos, t["strategy"], side, price, tick):          # owner 9 Dec 2026: no +1 in time (MA_M1 90 s, MA_S1 45 s) = out
            out["closed"] += 1
            continue

        if t["strategy"] in M1_FAMILY and frozen(t["strategy"]):               # owner 11 Dec 2026: profit lock / ladder / per-candle exit paused; the quick exit above still applies
            continue
        if t["strategy"] == "MA_S1":                                           # scalp (owner, 7 Dec 2026): stop 2, target 4 (set at the order); once +3.00 the stop trails 2.00 behind the best price, never back
            saved = led.get_state(f"best:{pos.ticket}")
            best = float(price if saved is None else (max if side > 0 else min)(float(saved), price))
            led.set_state(f"best:{pos.ticket}", best)
            gain_best = side * (best - pos.price_open)
            lock = sr.s1_lock_gain(gain_best)
            if lock is None:
                continue
            tick_time, opened = getattr(tick, "time", None), getattr(pos, "time", None)
            if sr.s1_waiting(None if not tick_time or not opened else float(tick_time) - float(opened), gain_best):          # owner 8 Dec 2026: wait 8 min before the first stop move (unless +3.00 is reached)
                continue
            # owner 8 Dec 2026: the earlier trend hold (stop 1.50 behind the best price while the 1m trend backs the trade) is replaced by the fast ladder above (best +1.5 / +2 / +3 / +3.5 -> stop -0.5 / +1.5 / +2.5 / +3.0)
            min_gap = (getattr(sym, "trade_stops_level", 0) or 0) * sym.point
            new_sl = round(pos.price_open + side * lock, sym.digits)
            if side * (new_sl - pos.sl) <= 0.005:                              # the stop never moves back
                continue
            if side * (price - new_sl) <= 0:
                out["closed"] += int(reliability.close(mt5, cfg, led, pos, f"MA_S1: price already back at the stop to be set {new_sl:.2f}", "trailing_stop", level=new_sl))
            elif side * (price - new_sl) > min_gap:
                out["moved"] += int(reliability.modify(mt5, cfg, led, pos, new_sl, pos.tp, f"MA_S1 profit lock: best price {best:.2f}, stop to {new_sl:.2f}", approval_path))
            continue

        # MA_M1 (owner, 4 Dec 2026): nothing moves until the trade has been +5.00; then the stop goes to +1.00 and every later closed M1 candle picks the exit (EMA line, or trend and volume).
        saved = led.get_state(f"best:{pos.ticket}")
        best = float(price if saved is None else (max if side > 0 else min)(float(saved), price))
        led.set_state(f"best:{pos.ticket}", best)
        gain = side * (best - pos.price_open)
        ladder = sr.m1_ladder_gain(gain)                                        # owner, 7 Dec 2026: book profit early, positive exit only
        armed = gain >= sr.M1_ARM - sr.TOL
        if not armed and ladder is None:
            continue
        min_gap = (getattr(sym, "trade_stops_level", 0) or 0) * sym.point
        lock_gain = max(sr.M1_FIRST_LOCK if armed else -1e9, -1e9 if ladder is None else ladder)
        floor = round(pos.price_open + side * lock_gain, sym.digits)
        new_sl, why = floor, ("first lock at +1.00" if lock_gain == sr.M1_FIRST_LOCK else f"profit ladder at +{lock_gain:.2f}")
        done_bar = None                                                         # the candle to mark once its stop really is at the broker
        rates = mt5.copy_rates_from_pos(pos.symbol, mt5.TIMEFRAME_M1, 1, 500)      # noqa: bar-limit (240-candle ATR median and warm-up)
        if armed and rates is not None and len(rates) >= 22:
            frame = pd.DataFrame(rates).sort_values("time").reset_index(drop=True)
            bar, bar_key = str(frame.time.iat[-1]), f"m1_trail_bar:{pos.ticket}"
            seen = led.get_state(bar_key)
            if seen is None:
                led.set_state(bar_key, bar)                                         # only candles that close after +5.00 count
            elif str(seen) != bar:
                step = sr.m1_exit_step(frame, side, pos.price_open, best)
                note_m1_mode(led, pos.ticket, step["mode"])
                if step["exit"]:
                    done = reliability.close(mt5, cfg, led, pos, f"MA_M1 {step['why']}", "trend_exit")
                    out["closed"] += int(done)
                    if done:
                        led.set_state(bar_key, bar)
                    continue                                                        # a failed close stays pending (or is tried again at the next check)
                done_bar = bar
                candidate = round(step["stop"], sym.digits)
                if side * (candidate - new_sl) > 0 and side * (price - candidate) > min_gap:
                    new_sl, why = candidate, step["why"]
        mark = lambda: led.set_state(f"m1_trail_bar:{pos.ticket}", done_bar) if done_bar else None
        if not fix["retry_stop_moves"]:
            mark()                                                                  # the earlier behaviour: marked whether or not the move succeeds
        if side * (new_sl - pos.sl) <= 0.005:                         # the stop never moves back
            mark()
            continue
        if side * (price - new_sl) <= 0:
            done = reliability.close(mt5, cfg, led, pos, f"MA_M1: price already back at the stop to be set {new_sl:.2f}", "trailing_stop", level=new_sl)
            out["closed"] += int(done)
            if done:
                mark()
        elif side * (price - new_sl) > min_gap:
            moved = reliability.modify(mt5, cfg, led, pos, new_sl, pos.tp, f"MA_M1 {why}: best price {best:.2f}, stop to {new_sl:.2f}", approval_path)
            out["moved"] += int(moved)
            if moved:
                mark()
    return out


def account_guard(mt5, cfg, led, approval_path, approved: bool) -> None:
    """Approved: approval and account. Not approved (managing open trades only): the account must still be the approved DEMO account."""
    from gold_unified.demo import executor as ex
    if approved:
        ex.guard(mt5, cfg, led, approval_path)
        return
    from gold_unified.demo.config import verify_account
    ok, why = verify_account(mt5, cfg)
    if not ok:
        led.log("CRITICAL", "account_guard", why)
        raise ex.AccountBlocked(why)


def safety_pass(mt5, cfg, led, alert=None, now_utc: datetime | None = None, approved: bool = True) -> dict:
    """Orphans, pending closes and late replies. Run before every broker sync."""
    stops = {name: (s.stop_min_usd or sr.MIN_STOP) for name, s in cfg.strategies.items()}
    adopted = reliability.adopt_orphans(mt5, cfg, led, now_utc or datetime.now(timezone.utc), stops, alert)
    reliability.reconcile(mt5, cfg, led)
    closed = reliability.run_pending(mt5, cfg, led, alert=alert)
    return dict(adopted=len(adopted), closed=closed)


def make_alert(led):
    """Record a warning in the outbox. Delivery (and every retry) happens outside the MT5 lock."""
    def alert(message: str) -> None:
        key = "safety:" + "".join(c for c in message.split(" after ")[0].split(" still ")[0] if c != "\n")[:80]
        alerts.queue(led, key, f"MA DEMO ALERT - {alerts.BOT}\n{message}\n{alerts.status_text(led)}", time.time())
    return alert


def telegram_delivery(led):
    """deliver(id, text) -> True only when every configured chat has it. Independent of MT5."""
    def deliver(item_id: str, text: str) -> bool:
        from gold_unified.demo.telegram_trade import Notifier, send_once_per_chat
        from gold_unified.guard import load_env_file
        n = Notifier(load_env_file(ROOT / ".env"))
        return n.configured and send_once_per_chat(n, led, f"alert_chat:{item_id}", html.escape(text))
    return deliver


def flush_alerts(led, new_only: bool = False) -> None:
    try:
        alerts.flush(led, telegram_delivery(led), time.time(), new_only)
    except Exception as e:                                       # a warning problem never stops trading management
        led.log("WARN", "notify", f"alert delivery failed: {type(e).__name__}")


def terminal_unusable(cfg, led, why: str) -> None:
    """The demo terminal cannot be used: count the outage and warn about closes that are waiting. Needs nothing from MT5."""
    f = reliability.flags(cfg)
    alerts.link_down(led, why, f, time.time())
    reliability.alert_overdue(led, alert=make_alert(led), f=f)


def load_for_tick(path, led, ledger_path):
    """(configuration, '' or what is wrong with it). A wrong configuration blocks new entries but never the management of open trades:
    when the file cannot be read at all, the last copy that could be is used, for management only."""
    from gold_unified.demo.config import load_config
    path, ledger_path = Path(path), Path(ledger_path)
    good = ledger_path.with_name(ledger_path.stem + "_last_good_config.toml")
    try:
        cfg = load_config(path)
    except Exception as e:
        error = f"the configuration cannot be read ({type(e).__name__}: {str(e)[:200]})"
        if not good.exists():
            report_config_error(led, error + "; there is no earlier copy, so NOTHING is managed")
            raise
        return load_config(good), error
    try:
        experiments.limit_params(cfg.raw)
    except Exception as e:
        return cfg, f"[position_limits] is invalid ({str(e)[:200]})"
    problem = reliability.settings_problem(cfg.raw)
    if problem:
        return cfg, problem
    text = path.read_text(encoding="utf-8")
    if not good.exists() or good.read_text(encoding="utf-8") != text:
        atomic.write_text(good, text)
    return cfg, ""


def report_config_error(led, error: str) -> None:
    """An error in the log and a warning, repeated at most once an hour while it lasts."""
    now = time.time()
    last = led.get_state("config_alert")
    if last and last.split("|", 1)[1] == error and now - float(last.split("|", 1)[0]) < 3600:
        return
    led.set_state("config_alert", f"{now}|{error}")
    led.log("ERROR", "config", error)
    alerts.queue(led, f"config:{int(now)}", f"MA DEMO ALERT - {alerts.BOT}\nConfiguration error: {error}\nNew entries are BLOCKED. Fix config/ma_demo_execution.toml and approve it again.\n{alerts.status_text(led)}", now)


def sync(mt5, cfg, led) -> dict:
    from gold_unified.demo import executor as ex
    reliability.record_late_changes(mt5, led, reliability.flags(cfg))
    before = [t["ticket"] for t in led.open_trades()]
    out = ex.sync_trades(mt5, cfg, led)
    reliability.classify_exits(cfg, led, before)
    return out


def watch(mt5, cfg, led, approval_path, t0: float, until_s: float = WATCH_UNTIL_S, pause_s: float = WATCH_PAUSE_S, clock=time.time, sleep=time.sleep, approved: bool = True) -> dict:
    """While an MA trade is open: check the price every few seconds until just before the next minute's tick. The shared MT5 lock is held only for each short check."""
    from gold_unified.demo import executor as ex
    from gold_unified.lock import FileLock, LockBusy
    out = dict(checks=0, moved=0, closed=0)
    alert = make_alert(led)
    first_minute = int(clock() // 60)
    while led.open_trades() and clock() - t0 + pause_s < until_s and not cfg.kill_file.exists():
        sleep(pause_s)
        if until_s == WATCH_UNTIL_S and (int(clock() // 60) != first_minute or int(clock() % 60) >= WATCH_LAST_SECOND):
            break                                                            # never run into the next scheduled tick (it would be skipped and a signal lost)
        flush_alerts(led, new_only=True)                                     # outside the MT5 lock
        try:
            with FileLock(ROOT / "work" / "mt5.lock", wait_s=1, ttl_s=60):
                if not mt5.initialize(path=cfg.terminal_path):
                    terminal_unusable(cfg, led, "the MT5 terminal cannot be reached")
                    continue
                try:
                    account_guard(mt5, cfg, led, approval_path, approved)
                    alerts.link_ok(led, time.time())
                    safety_pass(mt5, cfg, led, alert, approved=approved)
                    r = manage_lock(mt5, cfg, led, approval_path)
                    sync(mt5, cfg, led)
                finally:
                    mt5.shutdown()
            out.update(checks=out["checks"] + 1, moved=out["moved"] + r["moved"], closed=out["closed"] + r["closed"])
        except LockBusy:
            continue
        except ex.AccountBlocked as e:
            terminal_unusable(cfg, led, str(e))
            break
        except Exception as e:
            led.log("ERROR", "watch", f"{type(e).__name__}: {e}")
            break
    return out


def blocked_by_limits(cfg, led, strategy: str, now_utc: datetime) -> str:
    """The extra safety limits (UTC day). '' when a new trade is allowed."""
    today = now_utc.astimezone(timezone.utc).date().isoformat()
    lost = sum(float(t["net_pnl"] or 0.0) for t in led.closed_trades() if str(t["close_time"])[:10] == today)
    limit = float(cfg.raw["rule"]["daily_loss_stop_usd"])
    if lost <= -limit:
        return f"daily loss stop: this bot's closed result today is ${lost:.2f} (limit -${limit:.0f})"
    cap = int(cfg.raw["rule"]["max_trades_per_day"][strategy])
    n = led.rows("SELECT COUNT(*) AS n FROM trades WHERE strategy=? AND substr(open_time,1,10)=?", (strategy, today))[0]["n"]
    return f"{strategy} already opened {n} trades today (limit {cap})" if n >= cap else ""


def market_closed(close: datetime) -> bool:
    from gold_unified.demo.schedule import market_open
    return not market_open(close - timedelta(minutes=1))


def run_tick(now_utc: datetime | None = None, force: bool = False, config_path=None, approval_path=None, ledger_path=None, collect_fn=None, snapshot_path=None, watch_s: float = WATCH_UNTIL_S) -> dict:
    from gold_unified.demo.ledger import DemoLedger
    led = DemoLedger(ledger_path or LEDGER)
    try:
        return _run_tick(led, now_utc, force, config_path or CONFIG, approval_path, ledger_path or LEDGER, collect_fn, snapshot_path, watch_s)
    finally:
        flush_alerts(led)                                                       # also when the tick fails, and also when there is nothing to do (retries)


def _run_tick(led, now_utc, force, config_path, approval_path, ledger_path, collect_fn, snapshot_path, watch_s) -> dict:
    t0 = time.time()
    now = now_utc or datetime.now(timezone.utc)
    cfg, config_error = load_for_tick(config_path, led, ledger_path)
    if config_error:
        report_config_error(led, config_error)
        approved, why = False, "invalid configuration: " + config_error
    else:
        approved, why = approval_state(cfg, approval_path)
    killed = cfg.kill_file.exists() or bool(led.get_state("kill"))
    close = now.astimezone(timezone.utc).replace(second=0, microsecond=0)
    fix = reliability.flags(cfg)
    may_manage = approved or bool(config_error) or fix["manage_when_unapproved"]     # without approval or with a wrong configuration: manage what is open, never open anything
    if not force and market_closed(close) and not (may_manage and (led.open_trades() or killed)):
        _heartbeat("sleeping" if approved else "idle_not_approved", {"why": why if not approved else "market closed"})
        return {"state": "sleeping", "reason": "market closed"}
    import MetaTrader5 as mt5
    from gold_unified.lock import FileLock
    signals, mark = [], {}
    with FileLock(ROOT / "work" / "mt5.lock", wait_s=40, ttl_s=120):
        try:
            data = (collect_fn or collect)(mt5, now)
            signals, mark, decisions = evaluate(data, cfg, led, now)
            try:
                save_snapshot(data, decisions, now, snapshot_path)
            except Exception as e:                                       # only the dashboard picture: never costs a signal
                led.log("ERROR", "snapshot", f"{type(e).__name__}: {e}")
        except Exception as e:
            led.log("ERROR", "collect", f"{type(e).__name__}: {e}")
            if not (may_manage and (led.open_trades() or killed)):
                _heartbeat("mt5_error", {"why": str(e)[:200]})
                return {"state": "mt5_error", "reason": str(e)}
        if not approved:
            for s in signals:
                led.log("INFO", "signal_not_approved", f"{s.strategy} {'BUY' if s.direction > 0 else 'SELL'} on the candle {s.bar_time}: nothing sent (not approved)")
            for name, bar in mark.items():
                led.set_state(f"last_bar:{name}", bar)
            if not (may_manage and (led.open_trades() or killed or reliability.scan_due(cfg, led, now, False))):
                _heartbeat("idle_not_approved", {"why": why})
                return {"state": "idle", "reason": why, "signals": len(signals)}
            if led.open_trades():
                led.log("WARN", "unapproved_managing", f"no valid approval ({why}): no new entries; {len(led.open_trades())} open trade(s) are still managed")
            result = _trade(mt5, cfg, led, [], {}, now, approval_path or APPROVAL, t0, approved=False)
            if result["state"] == "awake":                                          # blocked / mt5_error keep their own state
                result.update(state="idle", reason=why, signals=len(signals), managed=True)
        else:
            result = None
        with_signal = {s.strategy for s in signals}
        if result is None:
            for name, bar in mark.items():
                if name not in with_signal:
                    led.set_state(f"last_bar:{name}", bar)
            if not signals and not led.open_trades() and not killed and not alerts.is_down(led) and not reliability.scan_due(cfg, led, now, True):
                _heartbeat("awake_done", {"seconds": round(time.time() - t0, 1)})
                return {"state": "awake", "orders": []}
            result = _trade(mt5, cfg, led, signals, mark, now, approval_path or APPROVAL, t0)
    managing = result.get("state") == "awake" or result.get("managed")
    if managing and led.open_trades() and not result.get("kill", {}).get("killed"):      # outside the lock: the other bots can use MT5 between the checks
        result["watch"] = watch(mt5, cfg, led, approval_path or APPROVAL, t0, until_s=watch_s, approved=approved)
        _heartbeat("awake_done" if approved else "managing_not_approved", {"seconds": round(time.time() - t0, 1)})
    return result


def _trade(mt5, cfg, led, signals, mark, now, ap, t0, approved: bool = True) -> dict:
    """The demo-account part of a tick. The caller holds the MT5 lock."""
    from gold_unified.demo import executor as ex
    from gold_unified.demo.telegram_trade import IST, Notifier, candle_chart, entry_messages, exit_chart, exit_messages, ist_now, send_once_per_chat
    from gold_unified.guard import load_env_file
    notifier = Notifier(load_env_file(ROOT / ".env"))
    summary = {"state": "awake", "orders": [], "rejections": 0}
    alert = make_alert(led)

    def chart_frame(symbol, minutes):
        import pandas as pd
        r = mt5.copy_rates_from_pos(symbol, mt5.TIMEFRAME_M1 if minutes == 1 else mt5.TIMEFRAME_M5, 0, 90)    # noqa: bar-limit (chart display window)
        if r is None or len(r) == 0:
            return None
        d = pd.DataFrame(r)
        d["time"] = pd.to_datetime(d["time"], unit="s")
        return d[["time", "open", "high", "low", "close"]]

    if not mt5.initialize(path=cfg.terminal_path):
        led.log("ERROR", "mt5", f"initialize failed {mt5.last_error()}" + ("; a signal is waiting and is retried while fresh" if signals else ""))
        terminal_unusable(cfg, led, f"the MT5 terminal cannot be reached {mt5.last_error()}")
        _heartbeat("mt5_error")
        return {**summary, "state": "mt5_error"}
    try:
        try:
            account_guard(mt5, cfg, led, ap, approved)
        except (ex.NotApproved, ex.AccountBlocked) as e:
            led.log("CRITICAL", "guard", str(e))
            if isinstance(e, ex.AccountBlocked):
                terminal_unusable(cfg, led, str(e))
            _heartbeat("blocked", {"why": str(e)})
            return {**summary, "state": "blocked", "reason": str(e)}
        alerts.link_ok(led, time.time())
        safety = safety_pass(mt5, cfg, led, alert, now, approved)
        kill = enforce_kill(mt5, cfg, led)
        synced = sync(mt5, cfg, led)
        timed = manage_time_limit(mt5, cfg, led, ap) if not kill["killed"] else 0
        sync(mt5, cfg, led)
        locked = manage_lock(mt5, cfg, led, ap) if not kill["killed"] else dict(moved=0, closed=0)
        sync(mt5, cfg, led)
        summary.update(kill=kill, sync=synced, time_stops=timed, profit_lock=locked, safety=safety)
        acct3 = str(mt5.account_info().login)[-3:]

        def notify(sig, out):
            plan = out["plan"]
            df = chart_frame(sig.symbol, MINUTES[sig.strategy])
            png = candle_chart(df, out["fill"], out["sl"], out["tp"], f"{NAMES[sig.strategy]} {sig.symbol} {sig.timeframe}", sig.direction, signal_time=sig.bar_time) if df is not None else None
            row = led.rows("SELECT checks FROM decisions WHERE signal_id=? ORDER BY id DESC LIMIT 1", (sig.signal_id,))
            cap, det = entry_messages(strategy=sig.strategy, version=sig.version, symbol=sig.symbol, timeframe=sig.timeframe, direction=sig.direction, reason=sig.reason, signal_bar=sig.bar_time,
                                      signal_closed_ist=datetime.fromisoformat(sig.signal_time_utc).astimezone(IST).strftime("%Y-%m-%d %H:%M"), fill=out["fill"], sl=out["sl"], tp=out["tp"],
                                      protective_tp=False, lots=out["lots"], risk_usd=plan["risk_usd"], risk_price_usd=plan["risk_price_usd"],
                                      risk_costs_usd=plan["risk_slippage_usd"] + plan["risk_commission_usd"], conversion_rate=plan["conversion_rate"], reference_equity=plan["reference_equity"],
                                      real_equity=plan["equity"], spread=plan["spread"], slippage=(out["fill"] - plan["price"]) * sig.direction, account_last3=acct3,
                                      checks_passed=len(json.loads(row[0]["checks"])) if row else 0, experimental=True, now_ist=ist_now(), feed_offset=plan.get("feed_offset"))
            notifier.send(f"{NAMES[sig.strategy]} DEMO (unproven, observation)\n" + cap, png, details=det)

        handled = set(mark)
        messages = []                                          # owner 8 Dec 2026: every order first, the Telegram messages after (a chart and a send took seconds, so MA 1m scalp then saw a moved price)
        if not kill["killed"]:
            for s in signals:
                if s.strategy in M1_FAMILY and any(t["direction"] != s.direction for t in led.open_trades(s.strategy)):      # owner, 4 Dec 2026: one side at a time (each strategy on its own)
                    led.log("INFO", "one_side_skip", f"{s.strategy} {'BUY' if s.direction > 0 else 'SELL'} not opened: an opposite {s.strategy} trade is still open; signal {s.signal_id}")
                    continue
                if s.strategy in M1_FAMILY and ((s.payload or {}).get("quiet") or {}).get("block") and led.open_trades(s.strategy):      # owner, 7 Dec 2026 (MA_S1 and MA_M1)
                    q = s.payload["quiet"]
                    led.log("INFO", "quiet_skip", f"{s.strategy} {'BUY' if s.direction > 0 else 'SELL'} not opened: a {s.strategy} trade is open and the market is quiet (volume {q['vol_ratio']} x average, efficiency {q['efficiency']}); signal {s.signal_id}")
                    continue
                if s.strategy == "MA_M1":
                    try:
                        refused = experiments.limit_reason(experiments.limit_params(cfg.raw), led.open_trades("MA_M1"), s.direction, (s.sl_dist or 0.0) * 100.0 * cfg.fixed_lot)
                    except Exception as e:                                          # a wrong setting never means "no limit"
                        refused = f"invalid [position_limits]: {e}"
                    if refused:
                        led.log("INFO", "position_limit_skip", f"MA_M1 not opened: {refused}; signal {s.signal_id}")
                        continue
                reason = blocked_by_limits(cfg, led, s.strategy, now)
                if reason:
                    led.log("WARN", "safety_limit", f"{reason}; signal {s.signal_id} skipped")
                    continue
                try:
                    if s.strategy == "MA_M5":
                        quote = mt5.symbol_info_tick(s.symbol)
                        if quote is not None:                             # retain the M5 live-price S/R recheck
                            p = sr.plan(s.direction, quote.bid, quote.ask - quote.bid, s.payload["support"], s.payload["resistance"], s.payload["atr"], swing=s.payload.get("swing"))
                            if not p["ok"]:
                                led.log("INFO", "sr_skip", f"{s.strategy} at the live price: {p['why']}; signal {s.signal_id} not traded")
                                continue
                            s = replace(s, sl=p["sl"], tp=p["tp"])
                    r = ex.process_signal(mt5, cfg, led, s, now_utc=now, approval_path=ap, notify=lambda *args: messages.append(args))
                    if r.get("order_ok"):
                        summary["orders"].append(f"{s.strategy} {s.symbol}")
                    elif r["decision"] == "REJECT":
                        summary["rejections"] += 1
                        led.log("WARN", "reject", f"{s.strategy}: " + "; ".join(r["reasons"])[:600])
                except (ex.NotApproved, ex.AccountBlocked) as e:
                    led.log("CRITICAL", "guard", str(e))
                    handled.discard(s.strategy)
                    break
                except Exception as e:                                              # a fault during an order: never leave without looking at the broker
                    led.log("ERROR", "order", f"{s.strategy}: {type(e).__name__}: {e}")
                    handled.discard(s.strategy)
                    break
            safety_pass(mt5, cfg, led, alert, now, approved)                        # adopt or close anything an order left behind
        for args in messages:
            try:
                notify(*args)
            except Exception as e:
                led.log("WARN", "notify", f"telegram notification failed: {type(e).__name__}")
        for name in handled:                                   # a candle with a signal is marked only after the order step, so a passing fault is retried while the signal is fresh
            led.set_state(f"last_bar:{name}", mark[name])
        sync(mt5, cfg, led)
        for t in led.closed_trades():
            if led.get_state(f"exit_notified:{t['ticket']}") is None and notifier.configured:
                cap, det = exit_messages(t, acct3)
                try:                                                          # a missing chart never changes the message
                    df = chart_frame(t["symbol"], MINUTES[t["strategy"]])
                    png = exit_chart(df, t, f"{NAMES[t['strategy']]} {t['symbol']}") if df is not None else None
                except Exception:
                    png = None
                if send_once_per_chat(notifier, led, f"exit_notified:{t['ticket']}", f"{NAMES[t['strategy']]} DEMO\n" + cap, png, det):
                    led.set_state(f"exit_notified:{t['ticket']}", "1")
    finally:
        mt5.shutdown()
    if signals or summary.get("time_stops"):
        led.log("INFO", "tick", json.dumps({k: v for k, v in summary.items() if k != "state"}, default=str)[:900])
    _heartbeat("awake_done", {"seconds": round(time.time() - t0, 1)})
    return {**summary, "seconds": round(time.time() - t0, 1)}
