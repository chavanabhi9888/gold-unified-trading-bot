"""Pre-trade gates, loss limits, risk caps and the kill switch for demo execution. Every gate returns (name, ok, detail); the full list is stored with the decision."""
from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from .config import DemoConfig
from .ledger import DemoLedger
from .model import DemoSignal

IST = ZoneInfo("Asia/Kolkata")
ATHENS = ZoneInfo("Europe/Athens")                       # XM server time


def ist_day_key(now_utc: datetime) -> str:
    return now_utc.astimezone(IST).strftime("%Y-%m-%d")


def ist_week_key(now_utc: datetime) -> str:
    d = now_utc.astimezone(IST)
    return (d - timedelta(days=d.weekday())).strftime("%Y-%m-%d")


def kill_status(cfg: DemoConfig, led: DemoLedger) -> tuple[bool, str]:
    if cfg.kill_file.exists():
        return True, f"kill switch file present ({cfg.kill_file.name})"
    k = led.get_state("kill")
    if k:
        return True, f"kill switch tripped: {k}"
    return False, ""


def trip_kill(led: DemoLedger, reason: str) -> None:
    led.set_state("kill", reason)
    led.log("CRITICAL", "kill_switch", reason)


def day_week_start_equity(led: DemoLedger, equity: float, now_utc: datetime) -> tuple[float, float]:
    """Equity at the first look of the IST day / week (stored once)."""
    dk, wk = f"day_start:{ist_day_key(now_utc)}", f"week_start:{ist_week_key(now_utc)}"
    if led.get_state(dk) is None:
        led.set_state(dk, equity)
    if led.get_state(wk) is None:
        led.set_state(wk, equity)
    return float(led.get_state(dk)), float(led.get_state(wk))


def open_risk(led: DemoLedger, real_equity: float) -> tuple[dict, float]:
    """Open risk by group as % of REAL account equity (exposure on the real account)."""
    by_group: dict[str, float] = {}
    for t in led.open_trades():
        by_group[t["group_name"] or "?"] = by_group.get(t["group_name"] or "?", 0.0) + 100.0 * (t["risk_usd"] or 0.0) / real_equity
    return by_group, sum(by_group.values())


def stop_distance_ok(sig: DemoSignal, price: float, sym) -> tuple[bool, str]:
    dist = abs(price - sig.sl)
    min_dist = (getattr(sym, "trade_stops_level", 0) or 0) * sym.point
    wrong_side = (sig.direction > 0 and sig.sl >= price) or (sig.direction < 0 and sig.sl <= price)
    if wrong_side:
        return False, f"stop {sig.sl} is on the wrong side of price {price}"
    if dist < min_dist:
        return False, f"stop distance {dist:.5g} is below the broker minimum {min_dist:.5g}"
    return True, f"stop distance {dist:.5g}"


def _server_epoch(bar_time: str) -> int:
    import calendar
    return calendar.timegm(datetime.fromisoformat(bar_time).timetuple())


def feed_check(mt5, sig: DemoSignal, ref_dist: float, ratio: float) -> tuple[bool, str, float | None]:
    """Standard-versus-Ultra-Low check BEFORE executing: compare the close of the signal bar on the execution feed with the close the frozen strategy saw.
    Fails closed when the execution feed's bar cannot be found."""
    if sig.ref_close is None:
        return True, "no reference bar close available (signal copied from a fill price); relies on the live-price drift check", None
    code = getattr(mt5, "TIMEFRAME_" + sig.timeframe, None)
    bars = mt5.copy_rates_from_pos(sig.symbol, code, 1, 4) if code is not None else None  # noqa: bar-limit (a 4-bar live read for the feed comparison, not a data window)
    want = _server_epoch(sig.bar_time)
    match = [b for b in (bars if bars is not None else []) if int(b["time"]) == want]
    if not match:
        return False, f"the execution feed's {sig.timeframe} bar for {sig.bar_time} is not available to compare: refusing to trade on an unverified price", None
    off = float(match[0]["close"]) - float(sig.ref_close)
    lim = ratio * ref_dist
    return abs(off) <= lim, f"{sig.ref_feed or 'reference'} close {sig.ref_close:.6g} vs execution-feed close {float(match[0]['close']):.6g}: offset {off:+.5g} = {100 * abs(off) / ref_dist:.1f}% of the stop (limit {100 * ratio:.0f}%)", off



def adaptive_ma_stop(entry: float, direction: int, payload: dict, scfg, spread: float = 0.0) -> float:
    """MA_M1 stop DISTANCE from the entry: just beyond the frozen support (BUY) or resistance (SELL; a SELL stops on the Ask, so the spread is added), buffer sr_buffer_atr x ATR.
    At most stop_max_atr x ATR; that cap is also used when there is no level or the level is no longer on the stop side of the entry. stop_max_atr = 0: one ATR (the earlier rule).
    Never nearer than stop_min_usd; when 2.5 x ATR is smaller than that minimum, the minimum is the stop."""
    atr = float(payload.get("atr") or 0.0)
    cap = float(getattr(scfg, "stop_max_atr", 0.0)) * atr
    if cap <= 0:
        return atr
    floor = float(getattr(scfg, "stop_min_usd", 0.0))
    cap = max(cap, floor)
    level = payload.get("support") if direction > 0 else payload.get("resistance")
    if level is None:
        return cap
    buffer = float(scfg.sr_buffer_atr) * atr
    stop = float(level) - buffer if direction > 0 else float(level) + buffer + spread
    dist = direction * (entry - stop)
    return max(dist, floor) if 0 < dist <= cap else cap


def adaptive_ma_target(
    entry: float,
    direction: int,
    stop_dist: float,
    payload: dict,
    scfg,
    min_reward_override: float | None = None,
    ) -> tuple[float | None, float, str]:
    """MA_M1 target from actual/estimated entry and S/R levels frozen at signal time."""
    if stop_dist <= 0:
        return None, 0.0, "ATR stop distance is not positive"
    max_r = float(scfg.max_reward_r)
    min_r = (
    float(scfg.min_reward_r)
    if min_reward_override is None
    else float(min_reward_override)
    )
    buffer = float(scfg.sr_buffer_atr) * float((payload or {}).get("atr") or stop_dist)
    target = entry + direction * max_r * stop_dist
    obstacle = payload.get("resistance") if direction > 0 else payload.get("support")
    if obstacle is not None:
        obstacle = float(obstacle)
        candidate = obstacle - buffer if direction > 0 else obstacle + buffer
        # Only an obstacle ahead of the entry can constrain the target.
        if direction * (obstacle - entry) > 0:
            target = min(target, candidate) if direction > 0 else max(target, candidate)
    # Owner, 3 Dec 2026: every crossover is traded; a level that is too near no longer refuses it, the target stays at the minimum reward.
    nearest_allowed = entry + direction * float(scfg.min_reward_r) * stop_dist
    target = max(target, nearest_allowed) if direction > 0 else min(target, nearest_allowed)
    most = float(getattr(scfg, "take_profit_max_usd", 0.0))               # owner, 3 Dec 2026: exit at 6-7; this overrides the minimum reward when the stop is wide
    if most > 0:
        if direction * (target - entry) > most:
            target = entry + direction * most
        min_r = min(min_r, most / stop_dist)
    rr = direction * (target - entry) / stop_dist
    if rr < min_r - 1e-9:
        return None, rr, f"frozen S/R leaves {rr:.3f}R, below minimum {min_r:.2f}R"
    if rr > max_r + 1e-9:
        return None, rr, f"target exceeds configured maximum {max_r:.2f}R"
    return target, rr, f"adaptive target {rr:.3f}R using frozen S/R and {buffer:.5g} buffer"



def evaluate_gates(mt5, cfg: DemoConfig, led: DemoLedger, sig: DemoSignal, now_utc: datetime) -> tuple[list, dict]:
    """Returns (checks, plan). plan has everything needed to place the order if every check passed."""
    risk, scfg = cfg.risk, cfg.strategies[sig.strategy]
    checks: list = []

    def add(name, ok, detail=""):
        checks.append(dict(check=name, ok=bool(ok), detail=str(detail)))
        return ok

    plan: dict = {}
    add("market approved for this strategy", bool(sig.symbol) and scfg.resolve_symbol(sig.market) == sig.symbol, f"{sig.market} -> {sig.symbol or 'not in the approved list'}")
    killed, why = kill_status(cfg, led)
    add("kill switch off", not killed, why or "off")
    add("strategy enabled for demo execution", scfg.enabled, "enabled" if scfg.enabled else "strategy is not enabled in the approved configuration")
    age_min = (now_utc - datetime.fromisoformat(sig.signal_time_utc).astimezone(timezone.utc)).total_seconds() / 60
    add("signal is fresh", 0 <= age_min <= scfg.max_signal_age_min, f"{age_min:.1f} min old, limit {scfg.max_signal_age_min} min")
    if scfg.no_entry_after_server_minute:
        sv = now_utc.astimezone(ATHENS)
        add("entry allowed at this server time (frozen rule: no new entries in the last 30 minutes before the daily rollover)", sv.hour * 60 + sv.minute < scfg.no_entry_after_server_minute,
            f"server time {sv:%H:%M}, entries stop at {scfg.no_entry_after_server_minute // 60:02d}:{scfg.no_entry_after_server_minute % 60:02d}")
    ok_news = (sig.news_class == scfg.require_news_class or scfg.require_news_class == "ANY"
               or (scfg.require_news_class == "NOT_BLACKOUT" and sig.news_class in ("VALID", "NEWS_PARTIAL", "NEWS_UNVERIFIED")))
    add("news class acceptable", ok_news, f"{sig.news_class} (required {scfg.require_news_class})")
    if scfg.allow_concurrent:
        add("concurrent trades allowed for this strategy (frozen rule has no one-at-a-time limit)", True, "allowed")
    else:
        add("no open trade of this strategy on this symbol", not any(t["symbol"] == sig.symbol for t in led.open_trades(sig.strategy)), sig.symbol)

    sym = mt5.symbol_info(sig.symbol)
    if not add("symbol exists and is tradable", sym is not None and sym.trade_mode == 4, "ok" if sym is not None and sym.trade_mode == 4 else "symbol missing or trading disabled"):
        return checks, plan
    mt5.symbol_select(sig.symbol, True)
    tick = mt5.symbol_info_tick(sig.symbol)
    if not add("live quote available", tick is not None and tick.ask > 0 and tick.bid > 0, "ok" if tick else "no tick"):
        return checks, plan
    acct = mt5.account_info()
    real_equity, balance = float(acct.equity), float(acct.balance)
    price = tick.ask if sig.direction > 0 else tick.bid
    spread = tick.ask - tick.bid
    sl_dist_signal = sig.sl_dist if (scfg.sl_from_fill and sig.sl_dist) else None
    if sl_dist_signal and scfg.adaptive_tp_sr and scfg.stop_max_atr > 0 and (sig.payload or {}).get("atr"):      # MA_M1: S/R stop, capped; the signal's distance stays the reference
        sig = replace(sig, sl=price - sig.direction * adaptive_ma_stop(price, sig.direction, sig.payload, scfg, spread))
    elif sl_dist_signal:                                                      # frozen order (forward_h4pb): stop = fill -/+ the signal's stop distance
        sig = replace(sig, sl=price - sig.direction * sl_dist_signal)
    stop_dist = abs(price - sig.sl)
    sd_ok, sd_msg = stop_distance_ok(sig, price, sym)
    add("stop distance valid", sd_ok, sd_msg)
    if not sd_ok:
        return checks, plan
    ref_dist = sl_dist_signal or abs(sig.entry_ref - sig.sl) or stop_dist
    chg = abs(stop_dist - ref_dist) / ref_dist
    chg_limit = max(risk["max_stop_distance_change_ratio"], scfg.max_entry_drift)     # a strategy with its own frozen drift rule (forward_h4b: 0.5) legitimately changes the live stop distance by up to that fraction
    add("stop distance consistent with the frozen signal (levels not materially shifted)", chg <= chg_limit,
        f"live stop distance {stop_dist:.5g} vs the signal's {ref_dist:.5g}: {100 * chg:.1f}% change (limit {100 * chg_limit:.0f}%)")
    f_ok, f_msg, f_off = feed_check(mt5, sig, ref_dist, risk["max_feed_offset_to_stop_ratio"])
    add("feed price check (Standard vs Ultra Low)", f_ok, f_msg)
    drift = abs(price - sig.entry_ref) / ref_dist
    drift_limit = scfg.max_entry_drift or risk["max_entry_drift_to_stop_ratio"]
    add("price has not drifted from the signal", drift <= drift_limit, f"{drift:.2f} of the stop distance (limit {drift_limit})")
    add("spread acceptable", spread <= risk["max_spread_to_stop_ratio"] * stop_dist, f"spread {spread:.5g} = {100 * spread / stop_dist:.1f}% of the stop (limit {100 * risk['max_spread_to_stop_ratio']:.0f}%)")

    if scfg.cost_ratio_max:
        cr = (spread + scfg.cost_extra) / stop_dist
        add("frozen cost filter", cr <= scfg.cost_ratio_max, f"round-trip cost (spread {spread:.5g} + allowance {scfg.cost_extra:.5g}) = {100 * cr:.1f}% of the stop (limit {100 * scfg.cost_ratio_max:.0f}%)")
    tp = sig.tp
    protective = tp is None and not scfg.tp_rr
    adaptive_rr = None
    if scfg.adaptive_tp_sr:
        tp, adaptive_rr, adaptive_why = adaptive_ma_target(price, sig.direction, stop_dist, sig.payload or {}, scfg)
        add("MA_M1 adaptive target", tp is not None, adaptive_why)
    elif scfg.tp_rr:                                                        # frozen order: target = tp_rr stop distances from the FILL
        tp = price + sig.direction * scfg.tp_rr * stop_dist
    elif protective:
        tp = price + sig.direction * cfg.protection["protective_tp_r"] * stop_dist
    right_side_tp = tp is not None and ((sig.direction > 0 and tp > price) or (sig.direction < 0 and tp < price))
    add("take profit set and on the correct side", right_side_tp, f"TP {tp if tp is not None else 'NOT SET'}" + (" (protective safety net, recorded separately from strategy exits)" if protective else ""))
    if tp is None or not right_side_tp:
        return checks, plan

    # ---- FIXED LOT. The lot is never derived from balance, equity or any virtual equity; the risk of that fixed lot is computed exactly instead.
    lots = cfg.fixed_lot
    step = sym.volume_step or 0.01
    lot_ok = sym.volume_min - 1e-12 <= lots <= sym.volume_max + 1e-12 and abs(round(lots / step) * step - lots) < 1e-9
    add("fixed lot is allowed by the broker's volume rules", lot_ok, f"{lots} lots (broker min {sym.volume_min}, step {sym.volume_step}, max {sym.volume_max})")
    if not lot_ok:
        return checks, plan
    usd_per_unit = sym.trade_tick_value / sym.trade_tick_size                 # USD per 1.0 of price movement per 1 lot (live conversion to the account currency)
    price_risk = stop_dist * usd_per_unit * lots                              # loss if stopped at the stop, measured from the estimated fill (spread already inside)
    slip_risk = spread * risk["exit_slippage_allowance_spreads"] * usd_per_unit * lots
    commission = float(cfg.raw.get("costs", {}).get("commission_per_lot_round_trip_usd", 0.0)) * lots
    all_in = price_risk + slip_risk + commission
    conv_rate = usd_per_unit / sym.trade_contract_size                         # USD per 1 unit of the instrument's quote currency (1.0 for USD-quoted pairs)
    swap_pts = sym.swap_long if sig.direction > 0 else sym.swap_short
    swap_night = swap_pts * sym.point * usd_per_unit * lots if sym.swap_mode in (0, 1) else swap_pts * lots
    real_pct = 100 * all_in / real_equity
    limit_pct = risk["per_trade_risk_limit_pct"]
    enforce = bool(risk.get("enforce_risk_caps", True))

    def cap(name, ok, detail):
        """A loss / exposure cap. When enforce_risk_caps is false (owner's demo-only choice) it is still evaluated and recorded but cannot reject the trade."""
        if enforce:
            add(name, ok, detail)
        else:
            add(name + " [NOT ENFORCED in demo: informational]", True, detail + (" -> would PASS" if ok else " -> would have REJECTED"))

    cap("per-trade risk within the approved limit (the fixed lot is NOT forced when the stop is too wide)", real_pct <= limit_pct + 1e-9,
        f"{lots} lots risk ${all_in:.2f} all-in (stop ${price_risk:.2f} + exit-slippage allowance ${slip_risk:.2f} + commission ${commission:.2f}) = {real_pct:.3f}% of real equity "
        f"${real_equity:,.0f}; limit {limit_pct}% = ${real_equity * limit_pct / 100:.2f}")
    if enforce and real_pct > limit_pct + 1e-9:
        return checks, plan

    d0, w0 = day_week_start_equity(led, real_equity, now_utc)
    day_pct, week_pct = 100 * (real_equity - d0) / d0, 100 * (real_equity - w0) / w0
    cap("daily loss limit not breached", day_pct > -risk["daily_loss_limit_pct"], f"day {day_pct:+.2f}% (limit -{risk['daily_loss_limit_pct']}%)")
    cap("weekly loss limit not breached", week_pct > -risk["weekly_loss_limit_pct"], f"week {week_pct:+.2f}% (limit -{risk['weekly_loss_limit_pct']}%)")
    n_open = len(led.open_trades())
    cap("maximum open positions", n_open < risk["max_open_positions"], f"{n_open} open, limit {risk['max_open_positions']}")
    by_group, total = open_risk(led, real_equity)
    g = sig.group or "?"
    cap("correlation-group open risk cap", by_group.get(g, 0.0) + real_pct <= risk["group_open_risk_cap_pct"] + 1e-9,
        f"group {g}: {by_group.get(g, 0.0):.3f}% open + {real_pct:.3f}% new vs cap {risk['group_open_risk_cap_pct']}% of real equity")
    cap("total open risk cap", total + real_pct <= risk["total_open_risk_cap_pct"] + 1e-9, f"{total:.3f}% open + {real_pct:.3f}% new vs cap {risk['total_open_risk_cap_pct']}%")

    order_type = mt5.ORDER_TYPE_BUY if sig.direction > 0 else mt5.ORDER_TYPE_SELL
    margin = mt5.order_calc_margin(order_type, sig.symbol, lots, price)
    add("margin is sufficient", margin is not None and margin <= 0.5 * float(acct.margin_free), f"needs {margin}, free {acct.margin_free}")
    plan = dict(price=price, sl=sig.sl, spread=spread, tp=tp, protective_tp=protective, lots=lots, risk_usd=all_in, risk_price_usd=price_risk, risk_slippage_usd=slip_risk, risk_commission_usd=commission,
                reward_usd=abs(tp - price) * usd_per_unit * lots, enforce_risk_caps=enforce, usd_per_price_unit=usd_per_unit, conversion_rate=conv_rate, swap_night_usd=swap_night, stop_dist=stop_dist, equity=real_equity, reference_equity=cfg.reference_equity,
                real_risk_pct=real_pct, reference_risk_pct=100 * all_in / cfg.reference_equity, balance=balance, feed_offset=f_off, tick_size=sym.trade_tick_size, point=sym.point,
                digits=sym.digits, filling=sym.filling_mode, order_type=order_type, slippage_signal=(price - sig.entry_ref) * sig.direction)
    return checks, plan
