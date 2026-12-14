"""GB4 rule C demo tick, run by the scheduler every minute. Re-uses the generic execution functions of gold_unified.demo (account block, gates, order, protection check, sync) with its own
configuration, approval file and ledger. Sleeps (no MT5) unless an H1 candle has just closed, a GB4 trade is open or the kill switch is set.

  1. not approved, or a locked rule file changed -> idle, nothing is sent
  2. a new H1 candle closed -> read GOLD candles from the Standard terminal (read-only), apply the rule (the SAME functions as the backtest)
  3. demo terminal, verified demo account, kill switch, sync, rule C stop move and 48-candle limit, then decide and place the order, Telegram, record everything
"""
from __future__ import annotations

import json
import sys
import time
from dataclasses import replace
from datetime import datetime, timedelta, timezone

from gold_unified import atomic

from . import APPROVAL, CONFIG, HEARTBEAT, LEDGER, LOCKED_FILES, MARKET, ROOT, STRATEGY, VERSION

STD_TERMINAL = "C:/Program Files/XMTrading MT5/terminal64.exe"
WAIT_S, RETRY_S, GIVE_UP_S = 20, 55, 1200     # look 20 s after the hour; retry each minute; give up on that candle after 20 minutes
HOLD_BARS = 48


def _heartbeat(state: str, extra: dict | None = None) -> None:
    HEARTBEAT.parent.mkdir(parents=True, exist_ok=True)
    atomic.write_text(HEARTBEAT, json.dumps({"utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "state": state, **(extra or {})}))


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
        return False, why.replace("config/DEMO_APPROVAL.txt", "config/GB4_DEMO_APPROVAL.txt")
    return check_lock(cfg)


def due(now_utc: datetime, last_processed: str | None) -> tuple[bool, datetime]:
    """(has an H1 candle closed that is not processed yet, its close time in UTC). XM server time is a whole number of hours from UTC."""
    from gold_unified.demo.schedule import market_open
    close = now_utc.astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0)
    ready = now_utc >= close + timedelta(seconds=WAIT_S) and last_processed != close.isoformat() and market_open(close - timedelta(minutes=1))
    return ready, close


def signals_from(done, h4, d1, symbol: str) -> list:
    """DemoSignal for the LAST finished H1 candle if it passes the rule (done / h4 / d1: Standard GOLD candles, server time). The target (4R strong market, else 3R) travels in the payload."""
    sys.path.insert(0, str(ROOT / "research" / "h1_momentum"))
    import backtest as b
    import backtest_owner_rule as o
    import backtest_volume10 as v
    import momentum_record as m
    from gold_unified.demo.model import DemoSignal
    from gold_unified.store import signal_id
    i = len(done) - 1
    if not v.signals(done, "V1")[0][i]:
        return []
    atr, close = float(b.atr_before(done).iat[i]), float(done.close.iat[i])
    dist = b.STOP_ATR * atr
    rr = 4.0 if bool(o.strong_market(done, h4, d1)[i]) else 3.0
    bar = done.time.iat[i].to_pydatetime()
    high24 = float(done.high.iloc[i - 24:i].max())
    reason = (f"H1 close {close:.2f} above the 24-candle high {high24:.2f}; green body {close - float(done.open.iat[i]):.2f} (ATR {atr:.2f}); volume {done.tick_volume.iat[i]:.0f} above the 10-candle average "
              f"{done.tick_volume.iloc[i - 10:i].mean():.0f}; market {'strong: target 1:4' if rr == 4 else 'not strong: target 1:3'}; rule C: after an H1 close above +1R the stop moves to +1R")
    return [DemoSignal(signal_id=signal_id(STRATEGY, VERSION, MARKET, str(bar), 1), strategy=STRATEGY, version=VERSION, market=MARKET, symbol=symbol, direction=1, bar_time=str(bar), timeframe="H1",
                       signal_time_utc=m.to_utc(bar + timedelta(hours=1)).isoformat(), entry_ref=close, sl=close - dist, tp=None, news_class="VALID", group="GOLD", reason=reason,
                       source="GB4 rule C (research/h1_momentum) on Standard GOLD H1", payload=dict(rr=rr, atr=atr, high24=high24), ref_close=close, ref_feed="standard", sl_dist=dist)]


def collect(cfg, now_utc: datetime, mt5, close: datetime) -> tuple[list, bool]:
    """(signals, is the expected candle there). Reads the Standard terminal; the caller holds the MT5 lock."""
    sys.path.insert(0, str(ROOT / "research" / "h1_momentum"))
    import pandas as pd
    import momentum_record as m
    if not mt5.initialize(path=STD_TERMINAL, timeout=30000):
        raise RuntimeError(f"Standard terminal not reachable: {mt5.last_error()}")
    try:
        h1, _, _ = m.fetch(mt5)
        h4, d1 = m.fetch_trend(mt5)
    finally:
        mt5.shutdown()
    done = m.closed_h1(h1, pd.Timestamp(m.to_server(now_utc)))
    if done.time.iloc[-1] < pd.Timestamp(m.to_server(close - timedelta(hours=1))):
        return [], False                                                     # the candle that just ended is not there yet (or there was none: daily break)
    return signals_from(done, h4, d1, cfg.strategies[STRATEGY].resolve_symbol(MARKET)), True


def manage_rule_c(mt5, cfg, led, approval_path=None) -> dict:
    """Rule C and the 48-candle limit for the open trade. Closed H1 candles of the demo symbol since the entry candle:
    - 48 or more -> close at the market;
    - any close above +1R (from the actual fill and the first stop) -> move the stop to +1R once. If the price is already back at or below +1R, close at the market (the backtest exits there);
      if the price is too near the level for the broker, try again at the next tick."""
    from gold_unified.demo import executor as ex
    out = dict(moved=0, closed=0)
    for t in led.open_trades():
        pos = (mt5.positions_get(ticket=t["ticket"]) or [None])[0]
        if pos is None:
            continue
        rates = mt5.copy_rates_from_pos(t["symbol"], mt5.TIMEFRAME_H1, 1, 120)       # noqa: bar-limit (closed candles since entry, at most 48 are needed)
        entry_bar = int(pos.time) // 3600 * 3600
        seen = [b for b in (rates if rates is not None else []) if int(b["time"]) >= entry_bar]
        if len(seen) >= HOLD_BARS:
            out["closed"] += int(ex.close_position(mt5, cfg, led, pos, f"rule C time limit: {len(seen)} H1 candles", exit_type="time_stop"))
            continue
        from gold_unified.demo.freeze import frozen
        if frozen(t["strategy"]):                                        # owner 11 Dec 2026: rule C stop move paused (config/TRAILING_FREEZE.txt); the 48-candle limit above still applies
            continue
        level = t["open_price"] + (t["open_price"] - t["sl_initial"])
        if any(float(b["close"]) > level for b in seen):
            led.set_state(f"armed:{t['ticket']}", "1")
        if not led.get_state(f"armed:{t['ticket']}"):
            continue
        sym = mt5.symbol_info(t["symbol"])
        level = round(level, sym.digits)
        if pos.sl >= level - sym.point / 2:
            continue
        bid = mt5.symbol_info_tick(t["symbol"]).bid
        min_gap = (getattr(sym, "trade_stops_level", 0) or 0) * sym.point
        if bid <= level:
            out["closed"] += int(ex.close_position(mt5, cfg, led, pos, "rule C: price already back at the +1R level", exit_type="trailing_stop"))
        elif bid - level > min_gap:
            out["moved"] += int(ex.modify_sltp(mt5, cfg, led, pos, level, pos.tp, f"rule C: an H1 candle closed above +1R; stop to {level}", approval_path))
    return out


def fall_r(led) -> float:
    """Largest-to-now fall of the closed trades' total R from its highest point."""
    total = peak = 0.0
    for t in led.closed_trades():
        total += float(t["net_r"] or 0.0)
        peak = max(peak, total)
    return peak - total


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
            trip_kill(led, f"GB4 demo loss {pct:.1f}% of the starting balance reached the limit -{cfg.risk['kill_on_drawdown_pct']}%")
    killed, why = kill_status(cfg, led)
    closed = ex.flatten_all(mt5, cfg, led, f"emergency kill switch: {why}") if killed else 0
    return dict(killed=killed, reason=why, flattened=closed)


def with_target(cfg, sig):
    """The same approved configuration, with this signal's target (3R or 4R, both fixed by the locked rule) as the strategy's target."""
    rr = float(sig.payload["rr"])
    if rr not in (3.0, 4.0):
        raise ValueError(f"unexpected target {rr}")
    return replace(cfg, strategies={**cfg.strategies, STRATEGY: replace(cfg.strategies[STRATEGY], tp_rr=rr)})


def run_tick(now_utc: datetime | None = None, force: bool = False, config_path=None, approval_path=None, ledger_path=None, collect_fn=None) -> dict:
    t0 = time.time()
    now = now_utc or datetime.now(timezone.utc)
    from gold_unified.demo.config import load_config
    from gold_unified.demo.ledger import DemoLedger
    cfg = load_config(config_path or CONFIG)
    led = DemoLedger(ledger_path or LEDGER)
    ok, why = approval_state(cfg, approval_path)
    if not ok:
        _heartbeat("idle_not_approved", {"why": why})
        return {"state": "idle", "reason": why}
    is_due, close = due(now, led.get_state("last_processed_h1"))
    retry = led.get_state("retry_after")
    if retry and now < datetime.fromisoformat(retry):
        is_due = False
    killed = cfg.kill_file.exists() or bool(led.get_state("kill"))
    if not (is_due or force) and not led.open_trades() and not killed:
        _heartbeat("sleeping")
        return {"state": "sleeping", "seconds": round(time.time() - t0, 3)}
    import MetaTrader5 as mt5
    from gold_unified.demo import executor as ex
    from gold_unified.demo.telegram_trade import IST, Notifier, candle_chart, entry_messages, exit_chart, exit_messages, ist_now, send_once_per_chat
    from gold_unified.guard import load_env_file
    from gold_unified.lock import FileLock
    notifier = Notifier(load_env_file(ROOT / ".env"))
    ap = approval_path or APPROVAL
    summary = {"state": "awake", "due": is_due, "orders": [], "rejections": 0}
    signals, pending = [], None      # pending: a candle WITH a signal is marked as handled only after the order step, so a passing fault is retried while the signal is fresh

    def chart_frame(symbol):
        import pandas as pd
        r = mt5.copy_rates_from_pos(symbol, mt5.TIMEFRAME_H1, 0, 90)              # noqa: bar-limit (chart display window)
        if r is None or len(r) == 0:
            return None
        d = pd.DataFrame(r)
        d["time"] = pd.to_datetime(d["time"], unit="s")
        return d[["time", "open", "high", "low", "close"]]

    with FileLock(ROOT / "work" / "mt5.lock", wait_s=180, ttl_s=1200):
        if is_due or force:
            try:
                signals, there = (collect_fn or collect)(cfg, now, mt5, close)
                if there or (now - close).total_seconds() > GIVE_UP_S:
                    if signals:
                        pending = close.isoformat()
                    else:
                        led.set_state("last_processed_h1", close.isoformat())
                    led.set_state("retry_after", "")
                    led.log("INFO", "collect_H1", f"{len(signals)} signal(s)" if there else "no H1 candle for this hour (market break)")
                else:
                    led.set_state("retry_after", (now + timedelta(seconds=RETRY_S)).isoformat())
            except Exception as e:
                if (now - close).total_seconds() > GIVE_UP_S:
                    led.set_state("last_processed_h1", close.isoformat())
                    led.log("ERROR", "collect_H1", f"GAVE UP on the candle closed at {close.isoformat()}: {type(e).__name__}: {e}")
                else:
                    led.set_state("retry_after", (now + timedelta(seconds=RETRY_S)).isoformat())
                    led.log("ERROR", "collect_H1", f"{type(e).__name__}: {e} (retry in {RETRY_S} s)")
        if not signals and not led.open_trades() and not killed:
            _heartbeat("awake_done", {"seconds": round(time.time() - t0, 1)})
            return summary
        if not mt5.initialize(path=cfg.terminal_path):
            led.log("ERROR", "mt5", f"initialize failed {mt5.last_error()}" + ("; a signal is waiting and is retried next minute" if signals else ""))
            _heartbeat("mt5_error")
            return {**summary, "state": "mt5_error"}
        try:
            try:
                ex.guard(mt5, cfg, led, ap)
            except (ex.NotApproved, ex.AccountBlocked) as e:
                led.log("CRITICAL", "guard", str(e))
                _heartbeat("blocked", {"why": str(e)})
                return {**summary, "state": "blocked", "reason": str(e)}
            kill = enforce_kill(mt5, cfg, led)
            sync = ex.sync_trades(mt5, cfg, led)
            rule_c = manage_rule_c(mt5, cfg, led, ap) if not kill["killed"] else dict(moved=0, closed=0)
            ex.sync_trades(mt5, cfg, led)
            summary.update(kill=kill, sync=sync, rule_c=rule_c)
            acct3 = str(mt5.account_info().login)[-3:]

            def notify(sig, out):
                plan = out["plan"]
                df = chart_frame(sig.symbol)
                png = candle_chart(df, out["fill"], out["sl"], out["tp"], f"GB4-C {sig.symbol} H1", sig.direction, signal_time=sig.bar_time) if df is not None else None
                row = led.rows("SELECT checks FROM decisions WHERE signal_id=? ORDER BY id DESC LIMIT 1", (sig.signal_id,))
                cap, det = entry_messages(strategy=sig.strategy, version=sig.version, symbol=sig.symbol, timeframe=sig.timeframe, direction=sig.direction, reason=sig.reason, signal_bar=sig.bar_time,
                                          signal_closed_ist=datetime.fromisoformat(sig.signal_time_utc).astimezone(IST).strftime("%Y-%m-%d %H:%M"), fill=out["fill"], sl=out["sl"], tp=out["tp"],
                                          protective_tp=False, lots=out["lots"], risk_usd=plan["risk_usd"], risk_price_usd=plan["risk_price_usd"],
                                          risk_costs_usd=plan["risk_slippage_usd"] + plan["risk_commission_usd"], conversion_rate=plan["conversion_rate"], reference_equity=plan["reference_equity"],
                                          real_equity=plan["equity"], spread=plan["spread"], slippage=(out["fill"] - plan["price"]) * sig.direction, account_last3=acct3,
                                          checks_passed=len(json.loads(row[0]["checks"])) if row else 0, experimental=False, now_ist=ist_now(), feed_offset=plan.get("feed_offset"))
                notifier.send("GB4-C DEMO\n" + cap, png, details=det)

            if not kill["killed"]:
                for s in signals:
                    limit = float(cfg.raw["rule"]["stop_new_entries_at_fall_r"])
                    if fall_r(led) >= limit:
                        led.log("CRITICAL", "rule_stop", f"closed trades fell {fall_r(led):.1f}R from their highest total (limit {limit:g}R): no new entries; signal {s.signal_id} skipped")
                        break
                    try:
                        r = ex.process_signal(mt5, with_target(cfg, s), led, s, now_utc=now, approval_path=ap, notify=notify)
                        if r.get("order_ok"):
                            summary["orders"].append(f"{s.strategy} {s.symbol}")
                        elif r["decision"] == "REJECT":
                            summary["rejections"] += 1
                            led.log("WARN", "reject", "; ".join(r["reasons"]))
                    except (ex.NotApproved, ex.AccountBlocked) as e:
                        led.log("CRITICAL", "guard", str(e))
                        pending = None
                        break
            if pending:
                led.set_state("last_processed_h1", pending)
            ex.sync_trades(mt5, cfg, led)
            for t in led.closed_trades():
                if led.get_state(f"exit_notified:{t['ticket']}") is None and notifier.configured:
                    cap, det = exit_messages(t, acct3)
                    try:                                                          # a missing chart never changes the message
                        df = chart_frame(t["symbol"])
                        png = exit_chart(df, t, f"GB4-C {t['symbol']} H1") if df is not None else None
                    except Exception:
                        png = None
                    if send_once_per_chat(notifier, led, f"exit_notified:{t['ticket']}", "GB4-C DEMO\n" + cap, png, det):
                        led.set_state(f"exit_notified:{t['ticket']}", "1")
        finally:
            mt5.shutdown()
    if signals or summary.get("rule_c", {}).get("moved") or summary.get("rule_c", {}).get("closed"):
        led.log("INFO", "tick", json.dumps({k: v for k, v in summary.items() if k != "state"}, default=str)[:900])
    _heartbeat("awake_done", {"seconds": round(time.time() - t0, 1)})
    return {**summary, "seconds": round(time.time() - t0, 1)}
