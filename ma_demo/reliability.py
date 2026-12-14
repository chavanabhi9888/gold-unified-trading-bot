"""Execution reliability of the MA demo bot (audit of 4 Dec 2026). MA bot only: the executor shared with the other demos is not changed.

[reliability] in config/ma_demo_execution.toml switches each fix; `enabled = false` restores the earlier behaviour.
  retry_safety_close     a close that did not happen stays pending (in the ledger, so also after a restart) and is retried with growing pauses until the position is gone.
                         Two kinds: a SAFETY close is mandatory; a TRAILING close (CONDITIONAL below) is checked again before every delayed attempt and cancelled if no longer true
  adopt_orphans          a broker position with the bot's magic that the ledger does not know is adopted, protected and managed
  reconcile_replies      after a failed or lost reply the broker position is read back; what the broker really holds is recorded
  retry_stop_moves       a candle's trailing step is marked done only after the stop really moved
  manage_when_unapproved without a valid approval there are no new entries, but open trades are still managed (stops are only ever tightened)
  classify_exits         initial stop / trailing stop / stop moved by hand are told apart with a price tolerance
Nothing here can open a position."""
from __future__ import annotations

import json
import time
from datetime import datetime

from . import sr

SWITCHES = ("retry_safety_close", "adopt_orphans", "reconcile_replies", "retry_stop_moves", "manage_when_unapproved", "classify_exits", "link_alerts", "health_alerts")
DEFAULTS = dict(enabled=True, **{k: True for k in SWITCHES}, retry_first_s=3.0, retry_max_s=30.0, safety_close_alert_s=60.0, alert_repeat_s=300.0, orphan_scan_s=300.0, stop_tolerance=0.05,
                disconnect_alert_s=(60.0, 300.0, 1800.0), disconnect_repeat_s=1800.0,
                health_critical_after=3, health_repeat_s=1800.0)
REQUESTS_KEPT = 5
CONDITIONAL = ("trailing_stop", "trend_exit")      # exit types that depend on the current price / candles; every other close (unsafe fill, kill switch, time limit, MA 5m opposite cross) is mandatory
UNSAFE_MARKS = ("ADAPTIVE EXIT INVALID", "PROTECTION COULD NOT BE VERIFIED")      # written by the executor when it decides a fill must be closed at once
OUTSIDE = "change made outside the bot"
FIRST_PROTECTION = "actual-fill protection"


def _usable(key: str, value) -> bool:
    positive = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0
    default = DEFAULTS[key]
    if isinstance(default, bool):
        return isinstance(value, bool)
    if isinstance(default, tuple):
        return isinstance(value, (list, tuple)) and bool(value) and all(positive(v) for v in value)
    return positive(value)


def settings_problem(raw: dict) -> str:
    """'' = [reliability] is well formed."""
    given = raw.get("reliability", {})
    if not isinstance(given, dict):
        return "[reliability] is not a table"
    bad = [f"{k} = {v!r}" for k, v in given.items() if k not in DEFAULTS or not _usable(k, v)]
    return "[reliability] has wrong setting(s): " + ", ".join(bad) if bad else ""


def flags(cfg) -> dict:
    """[reliability] over the defaults. A value of the wrong type is ignored (the default, with the protection on, is used): a typing mistake never stops management."""
    given = cfg.raw.get("reliability")
    out = dict(DEFAULTS)
    out.update({k: v for k, v in (given.items() if isinstance(given, dict) else []) if k in DEFAULTS and _usable(k, v)})
    if not out["enabled"]:
        out.update({k: False for k in SWITCHES})
    return out


# ------------------------------------------------------------------ small state helpers
def _load(led, key: str) -> dict | None:
    raw = led.get_state(key)
    return json.loads(raw) if raw else None


def _save(led, key: str, value: dict | None) -> None:
    led.set_state(key, json.dumps(value) if value else "")


def _due(led, key: str, now: float) -> bool:
    s = _load(led, key)
    return s is None or now >= s["next"] - 1e-9


def _failed(led, key: str, now: float, f: dict) -> int:
    s = _load(led, key) or dict(n=0, since=now)
    wait = min(f["retry_first_s"] * (2 ** min(s["n"], 20)), f["retry_max_s"])
    _save(led, key, dict(n=s["n"] + 1, since=s["since"], next=now + wait))
    return s["n"] + 1


def look(mt5, ticket: int) -> tuple[bool, object]:
    """(known, position). known = False when the terminal could not answer: that is NOT the same as 'no position'."""
    try:
        res = mt5.positions_get(ticket=ticket)
    except Exception:
        return False, None
    if res is None:
        return False, None
    return True, (res[0] if len(res) else None)


def _account_ok(mt5, cfg) -> tuple[bool, str]:
    from gold_unified.demo.config import verify_account
    try:
        return verify_account(mt5, cfg)
    except Exception as e:
        return False, f"account could not be checked: {type(e).__name__}"


# ------------------------------------------------------------------ closing
def pending_close(led, ticket: int) -> dict | None:
    return _load(led, f"pending_close:{ticket}")


def _closing_side_price(mt5, pos) -> float | None:
    tick = mt5.symbol_info_tick(pos.symbol)
    return None if tick is None else (tick.bid if pos.type == mt5.POSITION_TYPE_BUY else tick.ask)


def recheck(mt5, led, pos, waiting: dict) -> tuple[str, str]:
    """Is a delayed trailing close still wanted? ("execute" | "cancel" | "wait", what was seen). pos: the position just read from the broker. "wait" = it cannot be judged now."""
    if pos is None:
        return "wait", "the broker position could not be read"
    tick = mt5.symbol_info_tick(pos.symbol)
    if tick is None:
        return "wait", "no current price"
    side = 1 if pos.type == mt5.POSITION_TYPE_BUY else -1
    price = tick.bid if side > 0 else tick.ask
    seen = f"bid {tick.bid:.2f} ask {tick.ask:.2f}"
    if waiting["exit_type"] == "trailing_stop":
        level = waiting.get("level")
        if level is None:
            return "wait", seen + "; the trailing level is not recorded"
        return ("execute" if side * (price - level) <= 0 else "cancel"), seen + f"; level {level:.2f}"
    import pandas as pd                                                                  # trend_exit: ask the MA 1m rule again about the newest closed candles
    rates = mt5.copy_rates_from_pos(pos.symbol, mt5.TIMEFRAME_M1, 1, 500)      # noqa: bar-limit (240-candle ATR median and warm-up)
    if rates is None or len(rates) < 22:
        return "wait", seen + "; closed candles are not readable"
    frame = pd.DataFrame(rates).sort_values("time").reset_index(drop=True)
    step = sr.m1_exit_step(frame, side, pos.price_open, float(led.get_state(f"best:{pos.ticket}") or price))
    return ("execute" if step["exit"] else "cancel"), seen + f"; candles now say: {step['why']}"


def close(mt5, cfg, led, pos, reason: str, exit_type: str = "other", now: float | None = None, f: dict | None = None, level: float | None = None) -> bool:
    """Close one of our positions. A close stays pending until the broker CONFIRMS it (closing deals for the whole volume, or an accepted request and the position gone); until then it is retried by
    run_pending, and no second request is sent while one is waiting its turn."""
    from gold_unified.demo import executor as ex
    now = time.time() if now is None else now
    f = f or flags(cfg)
    if not f["retry_safety_close"]:
        return ex.close_position(mt5, cfg, led, pos, reason, exit_type=exit_type)
    ticket = pos.ticket
    waiting = pending_close(led, ticket)
    if waiting and waiting["exit_type"] in CONDITIONAL and exit_type not in CONDITIONAL:
        led.log("WARN", "close", f"ticket {ticket}: a safety close ({reason}) replaces the waiting trailing close; it is mandatory")
        waiting = None
        _save(led, f"close_backoff:{ticket}", None)
    first = waiting is None
    if first:
        waiting = dict(reason=reason, exit_type=exit_type, since=now, alerted=0.0, accepted=False, level=level, trigger_price=_closing_side_price(mt5, pos))
        _save(led, f"pending_close:{ticket}", waiting)
    elif not _due(led, f"close_backoff:{ticket}", now):
        return False
    reason, exit_type = waiting["reason"], waiting["exit_type"]

    why, res = "", None
    known, live = look(mt5, ticket)
    if known and live is None:                                              # not listed. One empty answer proves nothing: only the closing deals do
        if closed_by_deals(mt5, led, ticket, pos.volume):
            return _finish(mt5, led, ticket)
        _failed(led, f"close_backoff:{ticket}", now, f)
        led.log("WARN", "close", f"ticket {ticket}: {reason} -> the position is not listed and no closing deal is visible; kept pending")
        return False
    ok_acct, why_acct = _account_ok(mt5, cfg)
    delayed_trailing = not first and exit_type in CONDITIONAL
    verdict, seen = "execute", ""
    if delayed_trailing:                                                    # judged only on a verified terminal and a position just read: never on stale data
        verdict, seen = recheck(mt5, led, live, waiting) if ok_acct else ("wait", why_acct)
        led.log("INFO", "close_recheck", f"ticket {ticket}: trigger '{reason}' at price {waiting.get('trigger_price')}; recheck {seen}; decision {verdict.upper()}")
    if verdict == "cancel":
        _save(led, f"pending_close:{ticket}", None)
        _save(led, f"close_backoff:{ticket}", None)
        return False
    if verdict == "wait":
        why = seen
    elif not ok_acct:
        why = why_acct
    else:
        try:
            live = live or pos
            tick, sym = mt5.symbol_info_tick(live.symbol), mt5.symbol_info(live.symbol)
            long_ = live.type == mt5.POSITION_TYPE_BUY
            res = mt5.order_send(dict(action=mt5.TRADE_ACTION_DEAL, symbol=live.symbol, volume=live.volume, type=mt5.ORDER_TYPE_SELL if long_ else mt5.ORDER_TYPE_BUY, position=ticket,
                                      price=tick.bid if long_ else tick.ask, deviation=int(cfg.raw.get("execution", {}).get("deviation_points", 30)), magic=live.magic,
                                      comment="close:" + reason[:18], type_time=mt5.ORDER_TIME_GTC, type_filling=ex._filling(mt5, sym.filling_mode)))
            why = f"retcode {getattr(res, 'retcode', None)}"
        except Exception as e:
            why = f"{type(e).__name__}: {e}"
    accepted = res is not None and res.retcode == mt5.TRADE_RETCODE_DONE
    if accepted:                                                            # the reason is saved only once the broker has accepted the close
        led.set_state(f"closing_reason:{ticket}", f"{exit_type}|{reason}")
        _save(led, f"pending_close:{ticket}", dict(waiting, accepted=True))
    known, after = look(mt5, ticket)
    if closed_by_deals(mt5, led, ticket, pos.volume) or (accepted and known and after is None):
        led.log("INFO", "close", f"ticket {ticket}: {reason} -> closed" + ("" if accepted else f" (no usable reply: {why}; confirmed by the closing deal)"))
        return _finish(mt5, led, ticket)
    n = _failed(led, f"close_backoff:{ticket}", now, f)
    led.log("ERROR", "close", f"ticket {ticket}: {reason} -> {'accepted but not yet confirmed' if accepted else 'FAILED (' + why + ')'}, attempt {n}; kept pending")
    return False


def _closing_deals(mt5, ticket: int) -> list:
    try:
        deals = list(mt5.history_deals_get(position=ticket) or [])
    except Exception:
        return []
    return [d for d in deals if getattr(d, "entry", 0) in (1, 3)]


def closed_by_deals(mt5, led, ticket: int, volume: float) -> bool:
    """True only when the broker's history shows closing deals for the whole position."""
    row = next((t for t in led.open_trades() if t["ticket"] == ticket), None)
    need = row["lots"] if row else volume
    outs = _closing_deals(mt5, ticket)
    return bool(outs) and sum(float(d.volume) for d in outs) >= float(need) - 1e-9


def _finish(mt5, led, ticket: int) -> bool:
    """The position is confirmed closed. It is our close when we had it accepted, or the closing deal was sent by an expert (not by the stop or target)."""
    waiting = pending_close(led, ticket)
    outs = _closing_deals(mt5, ticket)
    if waiting and outs:
        ours = getattr(outs[-1], "reason", None) == getattr(mt5, "DEAL_REASON_EXPERT", 3)
        led.set_state(f"closing_reason:{ticket}", f"{waiting['exit_type']}|{waiting['reason']}" if ours else "")
    _save(led, f"pending_close:{ticket}", None)
    _save(led, f"close_backoff:{ticket}", None)
    return True


def run_pending(mt5, cfg, led, now: float | None = None, alert=None, f: dict | None = None) -> int:
    """Retry every pending close, and every open trade the executor marked as unsafe. Returns how many were closed."""
    now = time.time() if now is None else now
    f = f or flags(cfg)
    if not f["retry_safety_close"]:
        return 0
    closed = 0
    for t in led.open_trades():
        ticket = t["ticket"]
        waiting = pending_close(led, ticket)
        if waiting is None:
            if not any(m in (t["entry_reason"] or "") for m in UNSAFE_MARKS):
                continue
            waiting = dict(reason="protection could not be verified after the fill", exit_type="protection_failure", since=now, alerted=0.0, accepted=False)
            _save(led, f"pending_close:{ticket}", waiting)
        elif waiting["exit_type"] in CONDITIONAL and any(m in (t["entry_reason"] or "") for m in UNSAFE_MARKS):
            waiting = dict(waiting, reason="protection could not be verified after the fill", exit_type="protection_failure", accepted=False)
            _save(led, f"pending_close:{ticket}", waiting)
        known, pos = look(mt5, ticket)
        if pos is not None:
            closed += int(close(mt5, cfg, led, pos, waiting["reason"], waiting["exit_type"], now, f))
        elif known and closed_by_deals(mt5, led, ticket, t["lots"]):
            _finish(mt5, led, ticket)
    alert_overdue(led, now, alert, f)
    return closed


def alert_overdue(led, now: float | None = None, alert=None, f: dict | None = None) -> None:
    """Warn about closes that are still waiting too long. Needs no terminal. An alert counts as given only when there was someone to give it to."""
    now = time.time() if now is None else now
    f = f or DEFAULTS
    for t in led.open_trades():
        ticket = t["ticket"]
        waiting = pending_close(led, ticket)
        if not waiting or now - waiting["since"] < f["safety_close_alert_s"]:
            continue
        msg = f"ticket {ticket}: still OPEN {now - waiting['since']:.0f}s after a close was required ({waiting['reason']}). Check MT5."
        if now - waiting.get("logged", 0.0) >= f["alert_repeat_s"]:
            led.log("CRITICAL", "safety_close_overdue", msg)
            waiting = dict(waiting, logged=now)
            _save(led, f"pending_close:{ticket}", waiting)
        if alert and now - waiting["alerted"] >= f["alert_repeat_s"]:
            alert(msg)
            _save(led, f"pending_close:{ticket}", dict(waiting, alerted=now))


# ------------------------------------------------------------------ stop / target changes
def _same(a, b, point: float) -> bool:
    """The same broker price: closer than half a point. 0.01 apart is a DIFFERENT price."""
    return abs((a or 0.0) - (b or 0.0)) < point / 2


def _to_grid(price: float, sym) -> float:
    """A price on the symbol's tick-size grid, at the broker's precision. 0 (no stop / target) stays 0."""
    if not price:
        return 0.0
    step = sym.trade_tick_size or sym.point
    return round(round(price / step) * step, sym.digits)


def modify(mt5, cfg, led, pos, sl: float, tp: float, reason: str, approval_path=None, now: float | None = None, f: dict | None = None) -> bool:
    """Move the stop / target. Never loosens a stop. Needs the approved DEMO account but not a valid approval (it only reduces risk).
    True only when a read of the broker position shows exactly the wanted prices. A request that is waiting for its retry pause returns False without sending anything."""
    from gold_unified.demo import executor as ex
    now = time.time() if now is None else now
    f = f or flags(cfg)
    if not (f["reconcile_replies"] or f["retry_stop_moves"] or f["manage_when_unapproved"]):
        return ex.modify_sltp(mt5, cfg, led, pos, sl, tp, reason, approval_path)
    ticket, long_ = pos.ticket, pos.type == mt5.POSITION_TYPE_BUY
    known, live = look(mt5, ticket)                                     # always start from what the broker holds now
    if not known or live is None:
        return False
    sym = mt5.symbol_info(live.symbol)
    if sym is None or not sym.point:
        return False
    sl, tp = _to_grid(sl, sym), _to_grid(tp, sym)
    if _same(live.sl, sl, sym.point) and _same(live.tp, tp, sym.point):
        _confirmed(led, ticket, live.sl, live.tp, reason + " (already on the broker)")
        return True
    if live.sl and (1 if long_ else -1) * (sl - live.sl) < -sym.point / 2:
        led.log("WARN", "modify_refused", f"ticket {ticket}: {sl} would loosen the stop {live.sl}; not sent")
        return False
    if f["retry_stop_moves"] and not _due(led, f"modify_backoff:{ticket}", now):
        return False
    ok_acct, why = _account_ok(mt5, cfg)
    if not ok_acct:
        led.log("CRITICAL", "modify", why)
        return False
    _remember_request(led, ticket, sl, tp, reason)
    try:
        res = mt5.order_send(dict(action=mt5.TRADE_ACTION_SLTP, position=ticket, symbol=live.symbol, sl=sl, tp=tp, magic=live.magic))
    except Exception as e:
        res = None
        led.log("ERROR", "modify", f"ticket {ticket}: {type(e).__name__}: {e}")
    code = getattr(res, "retcode", None)
    sent_ok = res is not None and code == mt5.TRADE_RETCODE_DONE
    known, after = look(mt5, ticket)
    holds = known and after is not None and _same(after.sl, sl, sym.point) and _same(after.tp, tp, sym.point)
    if holds and (sent_ok or f["reconcile_replies"]):
        _confirmed(led, ticket, after.sl, after.tp, reason + ("" if sent_ok else f" (confirmed on the broker after retcode {code})"), old=live.sl)
        return True
    led.add_modification(ticket, "SL/TP", live.sl, sl, reason + f" [FAILED: retcode {code}]", False)
    _failed(led, f"modify_backoff:{ticket}", now, f)
    return False


def requests(led, ticket: int) -> list:
    """The bot's latest stop / target requests that were not confirmed at once (a late one is still the bot's, not a change by hand)."""
    return _load(led, f"requested:{ticket}") or []


def _remember_request(led, ticket: int, sl: float, tp: float, reason: str) -> None:
    _save(led, f"requested:{ticket}", (requests(led, ticket) + [dict(sl=sl, tp=tp, reason=reason)])[-REQUESTS_KEPT:])


def _confirmed(led, ticket: int, sl: float, tp: float, reason: str, old: float | None = None) -> None:
    """Record what the broker HOLDS (sl, tp read from the position), never what was only asked for."""
    t = next((x for x in led.open_trades() if x["ticket"] == ticket), None)
    if t and (abs((t["sl_current"] or 0) - sl) > 1e-9 or abs((t["tp_current"] or 0) - tp) > 1e-9):
        led.add_modification(ticket, "SL/TP", old if old is not None else t["sl_current"], sl, reason, True)
        led.update_trade(ticket, sl_current=sl, tp_current=tp)
    _save(led, f"modify_backoff:{ticket}", None)
    _save(led, f"requested:{ticket}", [r for r in requests(led, ticket) if not (abs(r["sl"] - sl) < 1e-6 and abs(r["tp"] - tp) < 1e-6)])


def record_late_changes(mt5, led, f: dict) -> None:
    """A request of the bot that reached the broker late is recorded as the bot's own. Run before every comparison of the ledger with the broker."""
    if not f["reconcile_replies"]:
        return
    for t in led.open_trades():
        wanted = requests(led, t["ticket"])
        if not wanted:
            continue
        known, pos = look(mt5, t["ticket"])
        if not known or pos is None:
            continue
        sym = mt5.symbol_info(pos.symbol)
        if _same(pos.sl, t["sl_current"], sym.point) and _same(pos.tp, t["tp_current"], sym.point):
            continue
        for r in reversed(wanted):
            if _same(pos.sl, r["sl"], sym.point) and _same(pos.tp, r["tp"], sym.point):
                _confirmed(led, t["ticket"], pos.sl, pos.tp, r["reason"] + " (reply was lost; confirmed on the broker)")
                break


def reconcile(mt5, cfg, led, f: dict | None = None) -> None:
    """Run before the broker sync: late requests of the bot are recorded as its own; a closing reason left over from a failed close is dropped."""
    f = f or flags(cfg)
    for t in led.open_trades():
        known, pos = look(mt5, t["ticket"])
        if not known or pos is None:
            continue
        if f["retry_safety_close"] and led.get_state(f"closing_reason:{t['ticket']}") and not (pending_close(led, t["ticket"]) or {}).get("accepted"):
            led.set_state(f"closing_reason:{t['ticket']}", "")          # the position is still open: nothing closed it
    record_late_changes(mt5, led, f)


# ------------------------------------------------------------------ orphan positions
def unresolved_orders(led, now_utc: datetime) -> bool:
    """An order of the last day that was claimed or sent and has no trade row, without a clean refusal."""
    rows = led.rows("SELECT o.ts_utc, o.status, o.retcode FROM orders o LEFT JOIN trades t ON t.signal_id = o.signal_id WHERE t.ticket IS NULL")
    for r in rows:
        if r["status"] == "precheck_failed" or (r["status"] == "rejected" and r["retcode"] is not None):
            continue
        if (now_utc - datetime.fromisoformat(r["ts_utc"])).total_seconds() <= 86400:
            return True
    return False


def scan_due(cfg, led, now_utc: datetime, approved: bool, f: dict | None = None) -> bool:
    f = f or flags(cfg)
    if not f["adopt_orphans"]:
        return False
    if unresolved_orders(led, now_utc):
        return True
    last = led.get_state("orphan_scan")
    return approved and (not last or now_utc.timestamp() - float(last) >= f["orphan_scan_s"])


def adopt_orphans(mt5, cfg, led, now_utc: datetime, stops: dict, alert=None, f: dict | None = None) -> list[int]:
    """stops: strategy -> stop distance used when the position has none. Returns the adopted tickets."""
    from gold_unified.demo import executor as ex
    f = f or flags(cfg)
    if not f["adopt_orphans"]:
        return []
    try:
        raw = mt5.positions_get()
    except Exception:
        raw = None
    if raw is None:
        return []
    led.set_state("orphan_scan", now_utc.timestamp())
    names = {s.magic: n for n, s in cfg.strategies.items()}
    known = {r["ticket"]: r["status"] for r in led.rows("SELECT ticket, status FROM trades")}
    out = []
    for p in [p for p in raw if p.magic in names]:
        if known.get(p.ticket) == "OPEN":
            continue
        name = names[p.magic]
        side = 1 if p.type == mt5.POSITION_TYPE_BUY else -1
        try:
            if known.get(p.ticket) is not None:                        # recorded as closed but still at the broker
                led.update_trade(p.ticket, status="OPEN", close_time=None, close_price=None)
            else:
                _adopt(mt5, cfg, led, p, name, side, stops[name], ex)
            out.append(p.ticket)
            msg = f"ticket {p.ticket} ({name}): position at the broker was missing from the ledger; adopted"
        except Exception as e:
            msg = f"ticket {p.ticket} ({name}): could NOT be adopted ({type(e).__name__}: {e})"
            if not p.sl:
                msg += "; it has no stop, closing it"
                close(mt5, cfg, led, p, "unknown position without a stop", "protection_failure", now_utc.timestamp(), dict(f, retry_safety_close=True))
        led.log("CRITICAL", "orphan", msg)
        if alert:
            alert(msg)
    for t in led.open_trades():                                        # an adopted position without a stop: protect it, else close it
        known_, pos = look(mt5, t["ticket"])
        if t["ticket"] not in out or pos is None or pos.sl:
            continue
        side = t["direction"]
        tick = mt5.symbol_info_tick(pos.symbol)
        price = tick.bid if side > 0 else tick.ask
        sl = round(t["sl_initial"], mt5.symbol_info(pos.symbol).digits)
        if side * (price - sl) <= 0 or not modify(mt5, cfg, led, pos, sl, pos.tp, "adopted position: stop set", now=now_utc.timestamp(), f=f):
            close(mt5, cfg, led, pos, "adopted position could not be protected", "protection_failure", now_utc.timestamp(), f)
    return out


def _adopt(mt5, cfg, led, p, name: str, side: int, fallback: float, ex) -> None:
    rows = led.rows("SELECT * FROM orders WHERE position_ticket=? OR (comment=? AND magic=?)", (p.ticket, p.comment, p.magic))
    order = rows[0] if rows else None
    scfg = cfg.strategies[name]
    sym = mt5.symbol_info(p.symbol)
    usd = sym.trade_tick_value / sym.trade_tick_size
    sl_initial = p.sl or (order and order["sl"]) or p.price_open - side * fallback
    from . import VERSIONS
    led.add_trade(ticket=p.ticket, signal_id=order["signal_id"] if order else None, strategy=name, version=VERSIONS[name], market="GOLD", symbol=p.symbol, group_name="GOLD", direction=side,
                  lots=p.volume, timeframe=scfg.timeframe, open_time=ex._utc(p.time), open_price=p.price_open, sl_initial=sl_initial, tp_initial=p.tp, sl_current=p.sl, tp_current=p.tp,
                  protective_tp=0, risk_usd=abs(p.price_open - sl_initial) * usd * p.volume, entry_reason="ADOPTED: found at the broker without a ledger record", spread_open=None, slippage_open=None,
                  status="OPEN", usd_per_price_unit=usd)
    if order:
        led.update_order(order["signal_id"], status="filled", position_ticket=p.ticket)


# ------------------------------------------------------------------ exit classification
def classify_exits(cfg, led, tickets: list, f: dict | None = None) -> None:
    """For trades the broker sync has just closed on a stop. The executor calls any stop-out 'trailing' when the stop differs by a hair; decide with a tolerance instead."""
    f = f or flags(cfg)
    if not f["classify_exits"]:
        return
    tol = f["stop_tolerance"]
    for r in led.rows("SELECT * FROM trades WHERE status='CLOSED'"):
        if r["ticket"] not in tickets or r["exit_type"] not in ("initial_stop", "trailing_stop") or r["sl_initial"] is None or r["sl_current"] is None:
            continue
        if "|" in (led.get_state(f"closing_reason:{r['ticket']}") or ""):
            continue                                                      # closed by the bot's own market order, not by the broker's stop: its label stands
        if abs(r["sl_current"] - r["sl_initial"]) <= tol:
            typ, text = "initial_stop", f"initial stop loss hit at {r['sl_initial']:.6g}"
        else:
            last = led.rows("SELECT reason FROM modifications WHERE ticket=? AND ok=1 AND ABS(new_value - ?) < 0.005 AND (old_value IS NULL OR ABS(old_value - new_value) >= 0.005) ORDER BY id DESC LIMIT 1",
                            (r["ticket"], r["sl_current"]))
            if last and OUTSIDE in (last[0]["reason"] or ""):
                typ, text = "manual_stop", f"stop hit after it was changed by hand to {r['sl_current']:.6g} (first stop {r['sl_initial']:.6g})"
            else:
                typ, text = "trailing_stop", f"trailing stop hit (the stop had been moved from {r['sl_initial']:.6g} to {r['sl_current']:.6g} by the strategy's trailing rule)"
        if typ != r["exit_type"]:
            led.update_trade(r["ticket"], exit_type=typ, exit_reason=text)
