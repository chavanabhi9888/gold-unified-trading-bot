"""Demo execution: the ONLY module (besides the tier-gated shadow gateway) that may send orders. DEMO accounts only.

Order of every action: approval -> hard account verification (demo flag, approved number, approved server) -> gates -> claim in the ledger -> pre-check -> send with SL and TP
-> read the position back and VERIFY the protection (modify once, otherwise close at once) -> record everything. Live trading is not a supported mode.
"""
from __future__ import annotations

import time
from datetime import datetime, timezone

from .config import DemoConfig, check_approval, verify_account
from .ledger import DemoLedger
from .model import DemoSignal
from .safety import adaptive_ma_stop, adaptive_ma_target, evaluate_gates, kill_status, trip_kill

DEAL_ENTRY_IN, DEAL_ENTRY_OUT, DEAL_ENTRY_OUT_BY = 0, 1, 3


class NotApproved(RuntimeError):
    pass


class AccountBlocked(RuntimeError):
    pass


def _utc(epoch: int) -> str:
    """Broker timestamps are server wall-clock encoded as epoch; convert to real UTC (EU daylight-saving rule)."""
    import pandas as pd
    from ..timezone import server_to_utc
    return str(server_to_utc(pd.DatetimeIndex([pd.Timestamp(epoch, unit="s")]))[0])


def guard(mt5, cfg: DemoConfig, led: DemoLedger, approval_path=None) -> None:
    """Raise unless demo execution is approved AND the connected account is the approved DEMO account. Called before every order."""
    ok, why = check_approval(cfg, approval_path) if approval_path else check_approval(cfg)
    if not ok:
        raise NotApproved(why)
    ok, why = verify_account(mt5, cfg)
    if not ok:
        led.log("CRITICAL", "account_guard", why)
        raise AccountBlocked(why)


def _filling(mt5, filling_mode: int):
    if filling_mode & 2:
        return mt5.ORDER_FILLING_IOC
    if filling_mode & 1:
        return mt5.ORDER_FILLING_FOK
    return mt5.ORDER_FILLING_RETURN


def _near(a, b, tol) -> bool:
    return a is not None and b is not None and abs(a - b) <= tol


def _positions(mt5, cfg: DemoConfig, symbol: str | None = None) -> list:
    magics = {s.magic for s in cfg.strategies.values()}
    pos = mt5.positions_get(symbol=symbol) if symbol else mt5.positions_get()
    return [p for p in (pos or []) if p.magic in magics]


def modify_sltp(mt5, cfg, led: DemoLedger, pos, sl, tp, reason: str, approval_path=None) -> bool:
    guard(mt5, cfg, led, approval_path)
    req = dict(action=mt5.TRADE_ACTION_SLTP, position=pos.ticket, symbol=pos.symbol, sl=sl, tp=tp, magic=pos.magic)
    res = mt5.order_send(req)
    ok = res is not None and res.retcode == mt5.TRADE_RETCODE_DONE
    if ok:
        p2 = [p for p in (mt5.positions_get(ticket=pos.ticket) or [])]
        sym = mt5.symbol_info(pos.symbol)
        tol = 2 * sym.point
        ok = bool(p2) and _near(p2[0].sl, sl, tol) and _near(p2[0].tp, tp, tol)
    led.add_modification(pos.ticket, "SL/TP", pos.sl, sl, reason + ("" if ok else f" [FAILED: retcode {getattr(res, 'retcode', None)}]"), ok)
    if ok:
        led.update_trade(pos.ticket, sl_current=sl, tp_current=tp)
    return ok


def close_position(mt5, cfg, led: DemoLedger, pos, reason: str, approval_path=None, exit_type: str = "other") -> bool:
    """Close one of OUR positions (always allowed to reduce risk, but still only on the verified demo account)."""
    ok_acct, why = verify_account(mt5, cfg)
    if not ok_acct:
        led.log("CRITICAL", "close", why)
        raise AccountBlocked(why)
    tick = mt5.symbol_info_tick(pos.symbol)
    sym = mt5.symbol_info(pos.symbol)
    is_long = pos.type == mt5.POSITION_TYPE_BUY
    led.set_state(f"closing_reason:{pos.ticket}", f"{exit_type}|{reason}")
    req = dict(action=mt5.TRADE_ACTION_DEAL, symbol=pos.symbol, volume=pos.volume, type=mt5.ORDER_TYPE_SELL if is_long else mt5.ORDER_TYPE_BUY, position=pos.ticket,
               price=tick.bid if is_long else tick.ask, deviation=int(cfg.raw.get("execution", {}).get("deviation_points", 30)), magic=pos.magic,
               comment="close:" + reason[:18], type_time=mt5.ORDER_TIME_GTC, type_filling=_filling(mt5, sym.filling_mode))
    res = mt5.order_send(req)
    ok = res is not None and res.retcode == mt5.TRADE_RETCODE_DONE
    led.log("INFO" if ok else "ERROR", "close", f"ticket {pos.ticket}: {reason} -> {'closed' if ok else 'FAILED retcode ' + str(getattr(res, 'retcode', None))}")
    return ok


def mirror_bot_exit(mt5, cfg, led: DemoLedger, signal_id: str | None, bot_ticket: str, bot_reason: str, strategy: str) -> bool | None:
    """The frozen bot closed its own trade by one of its rules (time stop, max hold, rollover flat). Close our copy the same way. Returns True/False if a close was attempted, None if
    there was nothing to close (copy already closed, or never opened)."""
    t = next((x for x in led.open_trades() if x["signal_id"] == signal_id), None) if signal_id else None
    if t is None:
        return None
    pos = (mt5.positions_get(ticket=t["ticket"]) or [None])[0]
    if pos is None:
        return None
    return close_position(mt5, cfg, led, pos, f"frozen {strategy} bot closed its own trade (ticket {bot_ticket}) by its rule '{bot_reason}'; this copy is closed to match", exit_type="time_stop")


def manage_native_exits(mt5, cfg: DemoConfig, led: DemoLedger, now_utc: datetime | None = None) -> int:
    """forward_h4b rules that cannot be held as a broker stop or target: flat before the daily rollover (ROLLOVER), maximum holding time in closed candles (MAXHOLD) and the time stop (TIME: N closed
    candles without the favourable excursion reaching +1R). Same order of precedence and the same candle counting as the frozen bot: closed candles since the entry candle. Recorded as exit_type
    'time_stop' (a strategy exit) with the rule that fired."""
    from zoneinfo import ZoneInfo
    now = now_utc or datetime.now(timezone.utc)
    sv = now.astimezone(ZoneInfo("Europe/Athens"))
    minute = sv.hour * 60 + sv.minute
    n = 0
    for t in led.open_trades():
        sc = cfg.strategies.get(t["strategy"])
        if sc is None or not sc.bar_minutes or not (sc.flatten_server_minute or sc.time_stop_bars or sc.max_hold_bars):
            continue
        pos = (mt5.positions_get(ticket=t["ticket"]) or [None])[0]
        if pos is None:
            continue
        step = sc.bar_minutes * 60
        entry_bar = int(pos.time) // step * step
        bars = mt5.copy_rates_from_pos(t["symbol"], getattr(mt5, f"TIMEFRAME_M{sc.bar_minutes}"), 1, 140)  # noqa: bar-limit (closed candles since entry for the frozen holding rules, at most 140)
        seen = sorted((b for b in (bars if bars is not None else []) if int(b["time"]) >= entry_bar), key=lambda b: int(b["time"]))
        held = len(seen)
        risk = abs(t["open_price"] - t["sl_initial"])
        if seen and risk:
            best = max(float(b["high"]) for b in seen) - t["open_price"] if t["direction"] > 0 else t["open_price"] - min(float(b["low"]) for b in seen)
            mfe = best / risk
        else:
            mfe = 0.0
        why = None
        if sc.flatten_server_minute and minute >= sc.flatten_server_minute:
            why = f"ROLLOVER: flat before the daily rollover (server time {sv:%H:%M}, rule from {sc.flatten_server_minute // 60:02d}:{sc.flatten_server_minute % 60:02d})"
        elif sc.max_hold_bars and held >= sc.max_hold_bars:
            why = f"MAXHOLD: held {held} closed candles (limit {sc.max_hold_bars})"
        elif sc.time_stop_bars and held >= sc.time_stop_bars and mfe < sc.time_stop_min_mfe_r:
            why = f"TIME: held {held} closed candles (limit {sc.time_stop_bars}) without reaching +{sc.time_stop_min_mfe_r:g}R (best excursion {mfe:.2f}R)"
        if why:
            n += int(close_position(mt5, cfg, led, pos, f"frozen {t['strategy']} exit rule {why}", exit_type="time_stop"))
    return n


def flatten_all(mt5, cfg, led: DemoLedger, reason: str, exit_type: str = "kill_switch") -> int:
    n = 0
    for p in _positions(mt5, cfg):
        n += int(close_position(mt5, cfg, led, p, reason, exit_type=exit_type))
    return n


def _entry_reason(sig: DemoSignal, plan: dict, checks: list, fill: float) -> str:
    side = "BUY" if sig.direction > 0 else "SELL"
    tp_txt = (f"PROTECTIVE TP {plan['tp']:.6g} ({plan['protective_tp_r']}R: a safety net recorded separately, NOT a strategy exit; the frozen strategy exits by its stop/trailing rule)"
              if plan["protective_tp"] else f"strategy TP {plan['tp']:.6g}")
    off = plan.get("feed_offset")
    feed = f" Feed check: {'offset ' + format(off, '+.5g') if off is not None else 'copied price, drift check only'}."
    return (f"{sig.strategy} {sig.version} {side} {sig.symbol} ({sig.timeframe}). Why now: {sig.reason or 'frozen strategy rule fired'} "
            f"Signal bar {sig.bar_time} (closed {sig.signal_time_utc} UTC, news class {sig.news_class}). All {len(checks)} pre-trade checks passed. Filled at {fill:.6g}; strategy stop {plan.get('sl', sig.sl):.6g}; {tp_txt}. "
            f"FIXED {plan['lots']} lot (never resized). Exact risk ${plan['risk_usd']:.2f} = stop ${plan['risk_price_usd']:.2f} + exit-slippage allowance ${plan['risk_slippage_usd']:.2f} + commission "
            f"${plan['risk_commission_usd']:.2f} (${plan['usd_per_price_unit']:,.2f} per 1.0 price move per lot, quote-currency conversion rate {plan['conversion_rate']:.6g}) = "
            f"{plan['real_risk_pct']:.3f}% of real equity ${plan['equity']:,.0f} = {plan['reference_risk_pct']:.3f}% of the ${plan['reference_equity']:,.0f} reporting reference; spread {plan['spread']:.5g}.{feed}")


def owner_level_near_check(sig: DemoSignal, price: float, now_utc: datetime, near_r: float, strong_atr: float) -> dict:
    """h4b (owner, 11 Dec 2026): skip a breakout when one of the owner's dashboard levels lies within near_r x the stop distance ahead of the entry (BUY: above, SELL: below),
    unless the breakout candle is strong (body >= strong_atr x ATR in the trade's direction). No levels saved: passes. NOT BETTER in the backtest (reports/h4b_room_retest/STRONG_CANDLE.md)."""
    from ma_demo import sr
    c = (sig.payload or {}).get("candidate", {})
    dist = float(sig.sl_dist or abs(price - sig.sl))
    mine = sr.manual_levels(now_utc, price)
    if not mine:
        return {"check": "owner_levels_ahead", "ok": True, "detail": "no saved levels: not applied"}
    ahead = sorted((v for v in mine if 0 < sig.direction * (v - price) <= near_r * dist), key=lambda v: sig.direction * (v - price))
    if not ahead:
        return {"check": "owner_levels_ahead", "ok": True, "detail": f"no level of yours within {near_r:g} x stop ({near_r * dist:.2f}) ahead"}
    word = "resistance" if sig.direction > 0 else "support"
    atr, o, cl = float(c.get("atr") or 0), c.get("open"), float(c.get("close") or price)
    body = sig.direction * (cl - float(o)) / atr if (o is not None and atr > 0) else None
    if strong_atr > 0 and body is not None and body >= strong_atr:
        return {"check": "owner_levels_ahead", "ok": True, "detail": f"your {word} {ahead[0]:.2f} is {abs(ahead[0] - price):.2f} ahead, but the breakout candle is strong ({body:.1f} x ATR): taken"}
    btxt = f"{body:.1f}" if body is not None else "unknown"
    return {"check": "owner_levels_ahead", "ok": False,
            "detail": f"your {word} {ahead[0]:.2f} is only {abs(ahead[0] - price):.2f} ahead (limit {near_r:g} x stop = {near_r * dist:.2f}) and the breakout candle is not strong ({btxt} x ATR, needs {strong_atr:g})"}


def owner_level_check(sig: DemoSignal, price: float, now_utc: datetime) -> dict:
    """Owner, 8 Dec 2026: no BUY less than 4.00 under, and no SELL less than 4.00 above, one of the levels typed on the dashboard (valid 24 h). No fresh levels: passes."""
    from ma_demo import sr
    support, resistance, mine = sr.block_levels(now_utc, price, None, None)
    why = sr.near_level(sig.direction, price, support, resistance) if mine else None
    return {"check": "owner_levels", "ok": why is None, "detail": f"{why} (your own level)" if why else ("your levels: the way is clear" if mine else "no fresh levels typed: not applied")}


def process_signal(mt5, cfg: DemoConfig, led: DemoLedger, sig: DemoSignal, now_utc: datetime | None = None, approval_path=None, notify=None) -> dict:
    """Full decision and (if accepted) order for one signal. Returns {'decision','reasons','ticket'?}. Never sends twice for the same signal id."""
    now_utc = now_utc or datetime.now(timezone.utc)
    if sig.strategy not in cfg.strategies:
        raise KeyError(f"strategy {sig.strategy} is not in the demo configuration")
    new = led.add_signal(signal_id=sig.signal_id, strategy=sig.strategy, version=sig.version, market=sig.market, symbol=sig.symbol, direction=sig.direction, bar_time=sig.bar_time,
                         timeframe=sig.timeframe, entry_ref=sig.entry_ref, sl=sig.sl, tp=sig.tp, news_class=sig.news_class, source=sig.source, payload=sig.payload)
    if not new and led.decided(sig.signal_id):
        return {"decision": "DUPLICATE", "reasons": ["signal id already processed"]}
    guard(mt5, cfg, led, approval_path)                                 # raises NotApproved / AccountBlocked: nothing is recorded as a decision, nothing is sent
    checks, plan = evaluate_gates(mt5, cfg, led, sig, now_utc)
    if cfg.strategies[sig.strategy].owner_levels_block:
        checks = checks + [owner_level_check(sig, float((plan or {}).get("price") or sig.entry_ref), now_utc)]
    if cfg.strategies[sig.strategy].owner_levels_near_r > 0:
        sc = cfg.strategies[sig.strategy]
        checks = checks + [owner_level_near_check(sig, float((plan or {}).get("price") or sig.entry_ref), now_utc, sc.owner_levels_near_r, sc.strong_candle_atr)]
    failed = [c for c in checks if not c["ok"]]
    if failed or not plan:
        reasons = [f"{c['check']}: {c['detail']}" for c in failed] or ["gates incomplete"]
        led.add_decision(sig.signal_id, sig.strategy, "REJECT", reasons, checks)
        return {"decision": "REJECT", "reasons": reasons}
    scfg = cfg.strategies[sig.strategy]
    plan["protective_tp_r"] = cfg.protection["protective_tp_r"]
    sl, tp = plan.get("sl", sig.sl), plan["tp"]
    digits = plan["digits"]
    req = dict(action=mt5.TRADE_ACTION_DEAL, symbol=sig.symbol, volume=plan["lots"], type=plan["order_type"], price=plan["price"], sl=round(sl, digits), tp=round(tp, digits),
               deviation=int(cfg.raw.get("execution", {}).get("deviation_points", 30)), magic=scfg.magic, comment=sig.signal_id[:24], type_time=mt5.ORDER_TIME_GTC,
               type_filling=_filling(mt5, plan["filling"]))
    if not led.claim_order(dict(order_key=f"{scfg.magic}:{sig.signal_id}", signal_id=sig.signal_id, strategy=sig.strategy, symbol=sig.symbol, direction=sig.direction, lots=plan["lots"],
                                req_price=plan["price"], sl=req["sl"], tp=req["tp"], magic=scfg.magic, comment=req["comment"], spread_at_request=plan["spread"])):
        led.add_decision(sig.signal_id, sig.strategy, "REJECT", ["duplicate: an order was already claimed for this signal"], checks)
        return {"decision": "REJECT", "reasons": ["duplicate order prevented"]}
    chk = mt5.order_check(req)
    if chk is None or chk.retcode not in (0, mt5.TRADE_RETCODE_DONE):
        why = f"broker pre-check failed: retcode {getattr(chk, 'retcode', None)} {getattr(chk, 'comment', '')}"
        led.update_order(sig.signal_id, status="precheck_failed", retcode=getattr(chk, "retcode", None), retmsg=why)
        led.add_decision(sig.signal_id, sig.strategy, "REJECT", [why], checks)
        return {"decision": "REJECT", "reasons": [why]}
    led.add_decision(sig.signal_id, sig.strategy, "ACCEPT", ["all pre-trade checks passed"], checks)
    res = mt5.order_send(req)
    if res is None or res.retcode != mt5.TRADE_RETCODE_DONE:
        why = f"broker rejected the order: retcode {getattr(res, 'retcode', None)} {getattr(res, 'comment', '')}"
        led.update_order(sig.signal_id, status="rejected", retcode=getattr(res, "retcode", None), retmsg=why)
        led.log("ERROR", "order", why)
        return {"decision": "ACCEPT", "reasons": [why], "ticket": None, "order_ok": False}
    pos = None
    for _ in range(12):                                                 # the position appears a moment after the deal
        for p in _positions(mt5, cfg, sig.symbol):
            if p.comment.startswith(sig.signal_id[:24]) and p.magic == scfg.magic:
                pos = p
        if pos:
            break
        time.sleep(0.25)
    led.update_order(sig.signal_id, status="filled", retcode=res.retcode, order_ticket=getattr(res, "order", None), position_ticket=getattr(pos, "ticket", None))
    if pos is None:
        led.log("CRITICAL", "order", f"order filled but no position found for {sig.signal_id}: CHECK MT5 MANUALLY")
        return {"decision": "ACCEPT", "reasons": ["filled but position not found"], "ticket": None, "order_ok": False}
    # ---- verify the protection that is actually on the position
    tol = 2 * plan["point"]
    protected = _near(pos.sl, req["sl"], tol) and _near(pos.tp, req["tp"], tol) and pos.sl > 0 and pos.tp > 0
    note = "SL and TP verified on the position"
    if not protected:
        led.log("WARN", "protection", f"ticket {pos.ticket}: SL/TP missing or different (sl {pos.sl}, tp {pos.tp}); trying to set them")
        modify_sltp(mt5, cfg, led, pos, req["sl"], req["tp"], "set missing protection right after fill", approval_path)
        pos2 = (mt5.positions_get(ticket=pos.ticket) or [pos])[0]
        protected = _near(pos2.sl, req["sl"], tol) and _near(pos2.tp, req["tp"], tol) and pos2.sl > 0 and pos2.tp > 0
        note = "SL/TP set by a follow-up modification and verified" if protected else "PROTECTION COULD NOT BE VERIFIED"
    fill = float(pos.price_open)
    slip = (fill - plan["price"]) * sig.direction

    # MA_M1 final protection is anchored to the actual broker fill, not the
    # signal close or pre-trade quote. S/R comes only from the frozen payload.
    adaptive_invalid = None
    if scfg.adaptive_tp_sr:
        post_fill_rr_tolerance = 0.05
        post_fill_min_rr = max(
            0.0,
            float(scfg.min_reward_r) - post_fill_rr_tolerance
        )
        stop_dist = float(sig.sl_dist or (sig.payload or {}).get("atr") or 0.0)
        if scfg.stop_max_atr > 0 and (sig.payload or {}).get("atr"):          # S/R stop measured from the actual fill, at most stop_max_atr x ATR
            stop_dist = adaptive_ma_stop(fill, sig.direction, sig.payload, scfg, plan["spread"])
        final_sl = fill - sig.direction * stop_dist
        # final_tp, final_rr, final_why = adaptive_ma_target(fill, sig.direction, stop_dist, sig.payload or {}, scfg)
        final_tp, final_rr, final_why = adaptive_ma_target(
            fill,
            sig.direction,
            stop_dist,
            sig.payload or {},
            scfg,
            min_reward_override=post_fill_min_rr,
        )
        sym = mt5.symbol_info(sig.symbol)
        tick = mt5.symbol_info_tick(sig.symbol)
        min_gap = (getattr(sym, "trade_stops_level", 0) or 0) * sym.point
        exit_quote = tick.bid if sig.direction > 0 else tick.ask
        final_sl = round(final_sl / sym.trade_tick_size) * sym.trade_tick_size if sym.trade_tick_size else round(final_sl, sym.digits)
        if final_tp is not None:
            final_tp = round(final_tp / sym.trade_tick_size) * sym.trade_tick_size if sym.trade_tick_size else round(final_tp, sym.digits)
            final_rr = sig.direction * (final_tp - fill) / stop_dist if stop_dist > 0 else 0.0
            step = sym.trade_tick_size or sym.point                         # rounding to a price step must never push the target outside the allowed range
            low_r, post_low_r = float(scfg.min_reward_r), post_fill_min_rr
            if scfg.take_profit_max_usd > 0 and stop_dist > 0:              # a capped target may be under the usual minimum reward: allow it (and one price step of rounding)
                capped_r = (scfg.take_profit_max_usd - step) / stop_dist
                low_r, post_low_r = min(low_r, capped_r), min(post_low_r, capped_r)
            if final_rr > scfg.max_reward_r + 1e-9 or final_rr < low_r - 1e-9:
                inward = -1 if final_rr > scfg.max_reward_r else 1
                final_tp = round(final_tp + inward * sig.direction * step, sym.digits)
                final_rr = sig.direction * (final_tp - fill) / stop_dist
            if final_rr < post_low_r - 1e-9 or final_rr > scfg.max_reward_r + 1e-9:
                final_tp = None
                final_why = (
                    f"tick-size rounding leaves {final_rr:.3f}R "
                    f"outside [{post_fill_min_rr:.2f}R, "
                    f"{scfg.max_reward_r:.2f}R]"
                )
        sl_valid = (sig.direction > 0 and final_sl < exit_quote and exit_quote - final_sl >= min_gap) or (sig.direction < 0 and final_sl > exit_quote and final_sl - exit_quote >= min_gap)
        tp_valid = final_tp is not None and ((sig.direction > 0 and final_tp > exit_quote and final_tp - exit_quote >= min_gap) or (sig.direction < 0 and final_tp < exit_quote and exit_quote - final_tp >= min_gap))
        if not sl_valid:
            adaptive_invalid = "actual-fill ATR stop violates broker minimum distance or is on the wrong side"
        elif not tp_valid:
            adaptive_invalid = final_why if final_tp is None else "actual-fill adaptive target violates broker minimum distance or is on the wrong side"
        else:
            req["sl"], req["tp"] = round(final_sl, sym.digits), round(final_tp, sym.digits)
            pos_now = (mt5.positions_get(ticket=pos.ticket) or [pos])[0]
            if not (_near(pos_now.sl, req["sl"], tol) and _near(pos_now.tp, req["tp"], tol)):
                changed = modify_sltp(mt5, cfg, led, pos_now, req["sl"], req["tp"],
                                      f"MA_M1 actual-fill protection; {final_why}", approval_path)
                pos_now = (mt5.positions_get(ticket=pos.ticket) or [pos_now])[0]
                if not changed or not (_near(pos_now.sl, req["sl"], tol) and _near(pos_now.tp, req["tp"], tol)):
                    adaptive_invalid = "actual-fill SL/TP modification could not be verified"
            if adaptive_invalid is None:
                pos = pos_now
                note = f"actual-fill adaptive SL/TP verified ({final_rr:.3f}R)"
                plan["sl"], plan["tp"] = req["sl"], req["tp"]
                plan["adaptive_rr"] = final_rr
                plan["reward_usd"] = abs(req["tp"] - fill) * plan["usd_per_price_unit"] * pos.volume
                # Reconcile fixed-lot stop risk to the actual fill/slippage.
                actual_price_risk = abs(fill - req["sl"]) * plan["usd_per_price_unit"] * pos.volume
                actual_all_in = actual_price_risk + plan["risk_slippage_usd"] + plan["risk_commission_usd"]
                actual_pct = 100.0 * actual_all_in / plan["equity"]
                plan["risk_price_usd"] = actual_price_risk
                plan["risk_usd"] = actual_all_in
                plan["real_risk_pct"] = actual_pct
                plan["reference_risk_pct"] = 100.0 * actual_all_in / plan["reference_equity"]
                if plan["enforce_risk_caps"] and actual_pct > cfg.risk["per_trade_risk_limit_pct"] + 1e-9:
                    adaptive_invalid = (f"actual-fill fixed-lot risk {actual_pct:.3f}% exceeds enforced "
                                        f"per-trade cap {cfg.risk['per_trade_risk_limit_pct']:.3f}%")
    if adaptive_invalid:
        protected = False
        note = "ADAPTIVE EXIT INVALID: " + adaptive_invalid
    reason = _entry_reason(sig, plan, checks, fill)
    led.add_trade(ticket=pos.ticket, signal_id=sig.signal_id, strategy=sig.strategy, version=sig.version, market=sig.market, symbol=sig.symbol, group_name=sig.group, direction=sig.direction,
                  lots=pos.volume, timeframe=sig.timeframe, open_time=_utc(pos.time), open_price=fill, sl_initial=req["sl"], tp_initial=req["tp"], sl_current=pos.sl, tp_current=pos.tp,
                  protective_tp=int(plan["protective_tp"]), risk_usd=plan["risk_usd"], entry_reason=reason + f" Protection check: {note}.", spread_open=plan["spread"],
                  slippage_open=slip, status="OPEN", balance_before=plan["balance"], equity_before=plan["equity"], real_risk_pct=plan["real_risk_pct"], reference_risk_pct=plan["reference_risk_pct"], reference_equity=plan["reference_equity"], feed_offset=plan["feed_offset"],
                  hold_hours_limit=scfg.max_hold_hours or None, risk_price_usd=plan["risk_price_usd"], reward_usd=plan["reward_usd"], risk_costs_usd=plan["risk_slippage_usd"] + plan["risk_commission_usd"],
                  usd_per_price_unit=plan["usd_per_price_unit"], conversion_rate=plan["conversion_rate"], swap_night_usd=plan["swap_night_usd"])
    if not protected:
        led.log("CRITICAL", "protection", f"ticket {pos.ticket}: protection could not be verified: closing the position immediately")
        close_why = adaptive_invalid or "protection (SL/TP) could not be verified after the fill"
        close_position(mt5, cfg, led, (mt5.positions_get(ticket=pos.ticket) or [pos])[0], close_why, approval_path, exit_type="protection_failure")
        return {"decision": "ACCEPT", "reasons": ["closed immediately: " + close_why], "ticket": pos.ticket, "order_ok": False}
    out = {"decision": "ACCEPT", "reasons": [note], "ticket": pos.ticket, "order_ok": True, "fill": fill, "sl": req["sl"], "tp": req["tp"], "lots": pos.volume, "plan": plan, "entry_reason": reason}
    if notify:
        try:
            notify(sig, out)
        except Exception as e:                                          # a failed notification never affects trading
            led.log("WARN", "notify", f"telegram notification failed: {type(e).__name__}")
    return out


# ------------------------------------------------------------------------------------------------ synchronisation (fills, exits, costs)
def _exit_reason(mt5, trade: dict, reason_code: int, led: DemoLedger) -> tuple[str, str]:
    """(text, exit_type). exit_type is one of: initial_stop, trailing_stop, strategy_target, protective_tp, manual, kill_switch, protection_failure, time_stop, stop_out, other.
    A protective_tp exit is NOT a strategy exit and is reported separately."""
    R = {k: getattr(mt5, f"DEAL_REASON_{k}", v) for k, v in dict(CLIENT=0, MOBILE=1, WEB=2, EXPERT=3, SL=4, TP=5, SO=6).items()}
    stored = led.get_state(f"closing_reason:{trade['ticket']}")
    if stored and "|" in stored:
        typ, text = stored.split("|", 1)
        return text, typ
    if reason_code == R["SL"]:
        moved = trade["sl_current"] is not None and trade["sl_initial"] is not None and abs(trade["sl_current"] - trade["sl_initial"]) > 1e-9
        if moved:
            return f"trailing stop hit (the stop had been moved from {trade['sl_initial']:.6g} to {trade['sl_current']:.6g} by the strategy's trailing rule)", "trailing_stop"
        return f"initial stop loss hit at {trade['sl_initial']:.6g}", "initial_stop"
    if reason_code == R["TP"]:
        if trade["protective_tp"]:
            return "PROTECTIVE take-profit hit (far safety-net target at 10R, NOT a strategy exit: the frozen strategy would have kept trailing)", "protective_tp"
        return f"strategy take profit hit at {trade['tp_current']:.6g}", "strategy_target"
    if reason_code in (R["CLIENT"], R["MOBILE"], R["WEB"]):
        return "closed manually by the user in the terminal", "manual"
    if reason_code == R["SO"]:
        return "margin stop-out by the broker", "stop_out"
    return f"closed by the broker/expert (deal reason code {reason_code})", "other"


def sync_trades(mt5, cfg: DemoConfig, led: DemoLedger) -> dict:
    """Reconcile the ledger with the terminal: update open trades, close finished ones with the broker's real prices, commission, swap and profit."""
    out = {"open": 0, "closed_now": 0}
    live = {p.ticket: p for p in _positions(mt5, cfg)}
    for t in led.open_trades():
        p = live.get(t["ticket"])
        if p is not None:
            out["open"] += 1
            if abs((p.sl or 0) - (t["sl_current"] or 0)) > 1e-9 or abs((p.tp or 0) - (t["tp_current"] or 0)) > 1e-9:
                led.add_modification(t["ticket"], "SL/TP", t["sl_current"], p.sl, "change made outside the bot (for example by hand in the terminal)", True)
                led.update_trade(t["ticket"], sl_current=p.sl, tp_current=p.tp)
            continue
        deals = list(mt5.history_deals_get(position=t["ticket"]) or [])
        outs = [d for d in deals if d.entry in (DEAL_ENTRY_OUT, DEAL_ENTRY_OUT_BY)]
        if not outs:
            continue                                                    # closing deal not visible yet: try again next tick
        for d in deals:
            led.add_deal(deal_ticket=d.ticket, position_ticket=t["ticket"], ts_utc=_utc(d.time), symbol=d.symbol, type=d.type, entry=d.entry, volume=d.volume, price=d.price,
                         commission=d.commission, swap=d.swap, profit=d.profit, fee=getattr(d, "fee", 0.0), reason_code=getattr(d, "reason", -1), comment=d.comment)
        vol = sum(d.volume for d in outs)
        close_price = sum(d.price * d.volume for d in outs) / vol
        comm, swap, profit, fee = (sum(getattr(d, k, 0.0) for d in deals) for k in ("commission", "swap", "profit", "fee"))
        net = profit + comm + swap + fee
        last = max(outs, key=lambda d: d.time)
        reason_txt, reason_typ = _exit_reason(mt5, t, getattr(last, "reason", -1), led)
        led.update_trade(t["ticket"], status="CLOSED", close_time=_utc(last.time), close_price=close_price, exit_reason=reason_txt, exit_type=reason_typ,
                         commission=comm, swap=swap, profit=profit, fee=fee, net_pnl=net, net_r=(net / t["risk_usd"]) if t["risk_usd"] else None)
        out["closed_now"] += 1
    a = mt5.account_info()
    if a is not None:
        led.snapshot(float(a.balance), float(a.equity), float(a.margin_free), len(live))
    return out


# ------------------------------------------------------------------------------------------------ trailing stops
def manage_trailing(mt5, cfg: DemoConfig, led: DemoLedger, data, approval_path=None) -> int:
    from .freeze import frozen
    """Move stops of open trades by each strategy's trailing rule. `data` supplies the extreme: data.peak_since(trade). Stops only tighten."""
    moved = 0
    for t in led.open_trades():
        scfg = cfg.strategies.get(t["strategy"])
        if scfg is None or scfg.trailing == "none":
            continue
        if frozen(t["strategy"]):                                        # owner 11 Dec 2026: trailing paused (config/TRAILING_FREEZE.txt), first stop and target stay
            continue
        pos = (mt5.positions_get(ticket=t["ticket"]) or [None])[0]
        if pos is None:
            continue
        d = t["direction"]
        if scfg.trailing == "step_sr":
            moved += step_sr_trail(mt5, cfg, led, scfg, t, pos, approval_path)
            continue
        if scfg.trailing == "h4_after_r":
            moved += h4_after_r(mt5, cfg, led, scfg, t, pos, approval_path)
            continue
        if scfg.trailing == "breakout_trail":
            moved += breakout_trail(mt5, cfg, led, scfg, t, pos, approval_path)
            continue
        if scfg.trailing == "peak_trail_r":
            peak = data.peak_since(t)
            if peak is None:
                continue
            risk = abs(t["open_price"] - t["sl_initial"])
            new_sl, why = peak - d * scfg.trail_value * risk, f"peak {peak:.6g} -/+ {scfg.trail_value} R ({scfg.trail_value * risk:.6g})"
        else:
            continue
        sym = mt5.symbol_info(t["symbol"])
        tick = mt5.symbol_info_tick(t["symbol"])
        new_sl = round(new_sl, sym.digits)
        tighter = (new_sl > pos.sl) if d > 0 else (new_sl < pos.sl)
        min_gap = (getattr(sym, "trade_stops_level", 0) or 0) * sym.point
        price = tick.bid if d > 0 else tick.ask
        if not tighter or abs(price - new_sl) <= min_gap or (d > 0 and new_sl >= price) or (d < 0 and new_sl <= price):
            continue
        if modify_sltp(mt5, cfg, led, pos, new_sl, pos.tp, f"trailing stop: {why}", approval_path):
            moved += 1
    return moved


def breakout_trail(mt5, cfg, led: DemoLedger, scfg, t: dict, pos, approval_path=None) -> int:
    """h4b trailing breakout. R = the first stop distance. From CLOSED M5 candles since the entry candle: once the best price is +1R, the stop follows trail_value x R behind it (never back),
    and the target is kept at least 2R ahead of the best price (never nearer than before)."""
    d, entry = t["direction"], t["open_price"]
    risk = abs(entry - t["sl_initial"])
    bars = mt5.copy_rates_from_pos(t["symbol"], mt5.TIMEFRAME_M5, 1, 140)      # noqa: bar-limit (closed candles since the entry, at most the holding limit of 96)
    entry_bar = int(pos.time) // 300 * 300
    seen = [b for b in (bars if bars is not None else []) if int(b["time"]) >= entry_bar]
    if not seen or risk <= 0:
        return 0
    sym, tick = mt5.symbol_info(t["symbol"]), mt5.symbol_info_tick(t["symbol"])
    spread = tick.ask - tick.bid
    best = max(float(b["high"]) for b in seen) if d > 0 else min(float(b["low"]) for b in seen) + spread       # a SELL closes at the Ask
    if d * (best - entry) < risk - 1e-9:
        return 0
    new_sl = round(best - d * scfg.trail_value * risk, sym.digits)
    sl = new_sl if d * (new_sl - pos.sl) > sym.point / 2 else pos.sl
    ahead = round(best + d * 2.0 * risk, sym.digits)
    tp = ahead if d * (ahead - pos.tp) > sym.point / 2 else pos.tp
    if sl == pos.sl and tp == pos.tp:
        return 0
    price = tick.bid if d > 0 else tick.ask
    if sl != pos.sl and d * (price - sl) <= 0:                                  # the price is already back through the new stop: the rule's exit, at the market
        return int(close_position(mt5, cfg, led, pos, f"trailing breakout: price already back at {sl:.2f}", approval_path, exit_type="trailing_stop"))
    if d * (price - sl) <= (getattr(sym, "trade_stops_level", 0) or 0) * sym.point:
        return 0
    return int(modify_sltp(mt5, cfg, led, pos, sl, tp, f"trailing breakout: best {best:.2f}, stop {sl:.2f}, target {tp:.2f}", approval_path))


def h4_after_r(mt5, cfg, led: DemoLedger, scfg, t: dict, pos, approval_path=None) -> int:
    """Simple S4 trailing. R = the first stop distance. From CLOSED H4 candles since the entry candle: once the best price is +1R, the stop follows trail_value x R behind it (never back) and the
    target is kept at least 2R ahead of the best price (never nearer than before)."""
    d, entry = t["direction"], t["open_price"]
    risk = abs(entry - t["sl_initial"])
    bars = mt5.copy_rates_from_pos(t["symbol"], mt5.TIMEFRAME_H4, 1, 260)      # noqa: bar-limit (closed H4 candles since the entry; the holding limit is 40 days = 240)
    entry_bar = int(pos.time) // 14400 * 14400
    seen = [b for b in (bars if bars is not None else []) if int(b["time"]) >= entry_bar]
    if not seen or risk <= 0:
        return 0
    sym, tick = mt5.symbol_info(t["symbol"]), mt5.symbol_info_tick(t["symbol"])
    best = max(float(b["high"]) for b in seen) if d > 0 else min(float(b["low"]) for b in seen) + (tick.ask - tick.bid)
    if d * (best - entry) < risk - 1e-9:
        return 0
    new_sl = round(best - d * scfg.trail_value * risk, sym.digits)
    sl = new_sl if d * (new_sl - pos.sl) > sym.point / 2 else pos.sl
    ahead = round(best + d * 2.0 * risk, sym.digits)
    tp = ahead if d * (ahead - pos.tp) > sym.point / 2 else pos.tp
    if sl == pos.sl and tp == pos.tp:
        return 0
    price = tick.bid if d > 0 else tick.ask
    if sl != pos.sl and d * (price - sl) <= 0:                                  # the price is already back through the new stop: the rule's exit, at the market
        return int(close_position(mt5, cfg, led, pos, f"simple S4 trailing: price already back at {sl:.2f}", approval_path, exit_type="trailing_stop"))
    if d * (price - sl) <= (getattr(sym, "trade_stops_level", 0) or 0) * sym.point:
        return 0
    return int(modify_sltp(mt5, cfg, led, pos, sl, tp, f"simple S4 trailing: best {best:.2f}, stop {sl:.2f}, target {tp:.2f}", approval_path))


def step_sr_levels(rates) -> tuple[list, list]:
    """(turning lows, turning highs): not beaten by the 3 candles on each side; the newest 3 candles are never used (not confirmed yet)."""
    rows = sorted(rates, key=lambda b: int(b["time"]))
    lows, highs = [], []
    for i in range(3, len(rows) - 3):
        window = rows[i - 3:i + 4]
        if float(rows[i]["low"]) == min(float(b["low"]) for b in window):
            lows.append(float(rows[i]["low"]))
        if float(rows[i]["high"]) == max(float(b["high"]) for b in window):
            highs.append(float(rows[i]["high"]))
    return lows, highs


def step_sr_plan(d: int, entry: float, risk: float, step_r: float, best: float, price: float, sl: float, tp: float, lows: list, highs: list) -> tuple[float, float]:
    """New (stop, target) of the step trailing; nothing ever moves back. R = the first stop distance, step = step_r x R.
    Stop: once the best price is one step in profit, the entry; every further step, one step behind. After the first step it may also sit 0.1R beyond a support (BUY) or resistance (SELL)
    that the price has left at least 0.5R behind. Target: only once the stop is at least at the entry and the price is within 0.25R of the target: the next level beyond it, else +1R."""
    step = step_r * risk
    n = int(d * (best - entry) / step + 1e-9) if step > 0 else 0
    new_sl, new_tp = sl, tp
    if n >= 1:
        candidate = entry + d * (n - 1) * step
        behind = [v for v in (lows if d > 0 else highs) if d * (price - v) > 0.5 * risk]
        if behind:
            level = (max(behind) if d > 0 else min(behind)) - d * 0.1 * risk
            candidate = max(candidate, level) if d > 0 else min(candidate, level)
        if d * (candidate - sl) > 0:
            new_sl = candidate
    if d * (new_sl - entry) >= -1e-9 and 0 <= d * (tp - price) <= 0.25 * risk:
        ahead = [v for v in (highs if d > 0 else lows) if d * (v - tp) > 0.35 * risk]
        new_tp = (min(ahead) if d > 0 else max(ahead)) - d * 0.1 * risk if ahead else tp + d * risk
    return new_sl, new_tp


def step_sr_trail(mt5, cfg, led: DemoLedger, scfg, t: dict, pos, approval_path=None) -> int:
    d, entry = t["direction"], t["open_price"]
    risk = abs(entry - t["sl_initial"])
    tick, sym = mt5.symbol_info_tick(t["symbol"]), mt5.symbol_info(t["symbol"])
    if tick is None or sym is None or risk <= 0:
        return 0
    price = tick.bid if d > 0 else tick.ask
    saved = led.get_state(f"best:{t['ticket']}")
    best = price if saved is None else (max if d > 0 else min)(float(saved), price)
    led.set_state(f"best:{t['ticket']}", best)
    if d * (best - entry) < scfg.trail_value * risk - 1e-9:                   # before the first step nothing moves: the broker stop and target stay
        return 0
    frame = getattr(mt5, f"TIMEFRAME_{scfg.timeframe}")
    rates = mt5.copy_rates_from_pos(t["symbol"], frame, 1, 300)               # noqa: bar-limit (support and resistance of the recent closed candles)
    lows, highs = step_sr_levels(rates if rates is not None else [])
    sl, tp = step_sr_plan(d, entry, risk, scfg.trail_value, best, price, pos.sl, pos.tp, lows, highs)
    sl, tp = round(sl, sym.digits), round(tp, sym.digits)
    sl = sl if d * (sl - pos.sl) > sym.point / 2 else pos.sl
    tp = tp if d * (tp - pos.tp) > sym.point / 2 else pos.tp
    if sl == pos.sl and tp == pos.tp:
        return 0
    if sl != pos.sl and d * (price - sl) <= 0:                                # the price is already back through the new stop: the rule's exit, at the market
        return int(close_position(mt5, cfg, led, pos, f"step trailing: price already back at {sl:.2f}", approval_path, exit_type="trailing_stop"))
    if d * (price - sl) <= (getattr(sym, "trade_stops_level", 0) or 0) * sym.point:
        return 0
    return int(modify_sltp(mt5, cfg, led, pos, sl, tp, f"step trailing: best {best:.2f}, stop {sl:.2f}, target {tp:.2f}", approval_path))


def enforce_kill(mt5, cfg: DemoConfig, led: DemoLedger) -> dict:
    """Call every tick: honour the kill switch (file or tripped state) and the drawdown limit by flattening and blocking new entries."""
    a = mt5.account_info()
    start = led.get_state("start_balance")
    if start is None and a is not None:
        led.set_state("start_balance", a.balance)
        start = a.balance
    if a is not None and start:
        dd = 100 * (float(a.equity) - float(start)) / float(start)
        if dd <= -cfg.risk["kill_on_drawdown_pct"] and not led.get_state("kill"):
            trip_kill(led, f"drawdown {dd:.1f}% from the starting balance reached the limit -{cfg.risk['kill_on_drawdown_pct']}%")
    killed, why = kill_status(cfg, led)
    closed = flatten_all(mt5, cfg, led, f"emergency kill switch: {why}") if killed else 0
    return {"killed": killed, "reason": why, "flattened": closed}


def enforce_time_stops(mt5, cfg: DemoConfig, led: DemoLedger, now_utc: datetime | None = None) -> int:
    """Frozen time exits: S4/S4N flatten after their maximum holding time (40 days). Recorded as exit_type 'time_stop', a strategy exit."""
    import pandas as pd
    now = pd.Timestamp(now_utc or datetime.now(timezone.utc))
    n = 0
    for t in led.open_trades():
        limit = cfg.strategies.get(t["strategy"]).max_hold_hours if t["strategy"] in cfg.strategies else 0.0
        if not limit:
            continue
        held = (now - pd.Timestamp(t["open_time"])).total_seconds() / 3600
        if held >= limit:
            pos = (mt5.positions_get(ticket=t["ticket"]) or [None])[0]
            if pos is not None:
                n += int(close_position(mt5, cfg, led, pos, f"frozen strategy time stop: maximum holding time {limit / 24:.0f} days reached (held {held / 24:.1f} days)", exit_type="time_stop"))
    return n
