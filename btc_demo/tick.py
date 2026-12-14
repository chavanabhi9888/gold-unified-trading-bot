"""BTCUSD demo tick (S4 on H4, h4b on M5), run by the scheduler every minute. A separate flow from the gold demo tick; it re-uses only the generic execution functions of gold_unified.demo with BTC's own
configuration, approval file and ledger. Sleeps (no MT5, no pandas) unless a BTC H4 bar has just closed, an M5 bar has closed inside an h4b breakout window, a BTC demo position is open or the kill switch is set.

  1. not approved (config/BTC_DEMO_APPROVAL.txt does not match config/btc_demo_execution.toml) -> idle, nothing is sent
  2. a new H4 bar closed -> top up the BTC store (Standard terminal, read-only), run the frozen S4 in its own process, convert signals
  3. MT5 lock, demo terminal, verified demo account, kill switch, sync fills and exits, trailing stop, 40-day time stop, then decide and place orders, Telegram, record everything
"""
from __future__ import annotations

import json
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from gold_unified import atomic

from . import APPROVAL, CONFIG, HEARTBEAT, LEDGER, MARKET, ROOT, STORE, STRATEGY, VERSION, killswitch

RETRY_S, GIVE_UP_S = 60, 1200            # a failed collection is retried after 60 s and abandoned (loudly) 20 minutes after the bar closed
LOOKBACK_BARS = 2
H4B, H4B_VERSION = "H4B_BTC", "H4b-BTC-v1.0"
M5_GIVE_UP_S = 240                       # an h4b signal older than this is useless: the M5 bar is abandoned loudly


def _heartbeat(state: str, extra: dict | None = None) -> None:
    HEARTBEAT.parent.mkdir(parents=True, exist_ok=True)
    atomic.write_text(HEARTBEAT, json.dumps({"utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "state": state, **(extra or {})}))


def due(now_utc: datetime, last_processed: str | None) -> tuple[bool, datetime]:
    """(is the latest H4 bar closed for at least 60 s and not yet processed, close time in server time). BTCUSD trades 24/7, so there is no market-closed rule."""
    from gold_unified.demo.schedule import last_close
    close = last_close(now_utc, "H4")
    return (now_utc >= close + timedelta(seconds=60) and last_processed != close.isoformat()), close


def due_m5(now_utc: datetime, last_processed: str | None, cfg) -> tuple[bool, datetime]:
    """(an M5 bar closed inside an h4b breakout window and is not yet processed, its close in server time). Weekdays only, the same windows as the gold h4b."""
    from gold_unified.demo.schedule import in_m5_window, last_close
    close = last_close(now_utc, "M5")
    s = cfg.strategies.get(H4B)
    if not (s and s.enabled) or now_utc.astimezone(timezone.utc).weekday() >= 5 or not in_m5_window(now_utc, s.session_hours == "long"):
        return False, close
    return (now_utc >= close + timedelta(seconds=4) and last_processed != close.isoformat()), close


def to_h4b_signals(cands: list[dict], cfg, cal) -> list:
    """h4b breakout candidates (h4b_btc_adapter JSON) -> DemoSignal for the BTC demo. Stop distance from the signal, applied to the fill; target 3 x the stop."""
    import pandas as pd
    from gold_unified.demo.model import DemoSignal
    from gold_unified.demo.signals import news_class
    from gold_unified.store import signal_id
    from gold_unified.shadow_engine import to_utc
    scfg = cfg.strategies[H4B]
    out = []
    for c in cands:
        d, dist, bar, close_srv = int(c["side"]), float(c["sl_dist"]), pd.Timestamp(c["bar_time"]), pd.Timestamp(c["bar_close"])
        why = (f"{c.get('session')} session range breakout {'up' if d > 0 else 'down'}: the M5 candle {bar} closed beyond the {c.get('range_low')} - {c.get('range_high')} range (no other filter). "
               f"Stop {dist:.2f} (2 x ATR) from the fill; after +1R the stop follows 1R behind and the target keeps moving ahead (same rules as gold h4b; lost in the BTC history test).")
        out.append(DemoSignal(signal_id=signal_id(H4B, H4B_VERSION, MARKET, str(bar), d), strategy=H4B, version=H4B_VERSION, market=MARKET, symbol=scfg.resolve_symbol(MARKET) or "", direction=d,
                              bar_time=str(bar), timeframe="M5", signal_time_utc=pd.Timestamp(to_utc(close_srv)).tz_localize("UTC").isoformat(), entry_ref=float(c["close"]), sl=float(c["close"]) - d * dist,
                              tp=None, news_class=news_class(cal, close_srv), group="CRYPTO", reason=why, source="h4b rules on BTCUSD M5", payload=dict(candidate=c), ref_close=float(c["close"]),
                              ref_feed="standard", sl_dist=dist))
    return out


def collect_m5(cfg, now_utc: datetime) -> list:
    """The h4b signals of the last closed M5 bars of BTCUSD (Standard terminal, read-only, own process, under the MT5 lock)."""
    from gold_unified.lock import FileLock, run_child
    from gold_unified.newscal import NewsCalendar
    with tempfile.TemporaryDirectory(dir=str(ROOT / "work")) as td:
        out = Path(td) / "s.json"
        with FileLock(ROOT / "work" / "mt5.lock", wait_s=180, ttl_s=1200):
            r = run_child([sys.executable, "-I", str(ROOT / "btc_demo" / "h4b_btc_adapter.py"), "signals", "--lookback", str(LOOKBACK_BARS), "--out", str(out)], timeout=180)
        if r.returncode != 0 or not out.exists():
            raise RuntimeError(f"h4b_btc_adapter failed (exit {r.returncode}): {(r.stderr or r.stdout)[-300:].strip()}")
        res = json.loads(out.read_text(encoding="utf-8"))
    return to_h4b_signals(res["candidates"], cfg, NewsCalendar(ROOT / "data" / "calendar"))


def to_demo_signals(cands: list[dict], cfg) -> list:
    """Frozen S4 candidates (adapter JSON) -> DemoSignal for the BTC demo."""
    from gold_unified.demo.model import DemoSignal
    from gold_unified.store import signal_id
    scfg = cfg.strategies[STRATEGY]
    out = []
    for c in cands:
        s = c["sig"]
        d = int(s["dir"])
        out.append(DemoSignal(signal_id=signal_id(STRATEGY, VERSION, MARKET, str(c["bar_open_server"]), d), strategy=STRATEGY, version=VERSION, market=MARKET, symbol=scfg.resolve_symbol(MARKET) or "",
                              direction=d, bar_time=str(c["bar_open_server"]), timeframe="H4", signal_time_utc=c["signal_time_utc"], entry_ref=float(s["entry_price"]), sl=float(s["sl"]), tp=None,
                              news_class="VALID", group="CRYPTO", reason=f"{s.get('setup')}; {s.get('confirmation')}; Donchian level {float(s.get('level_price')):.2f}; initial stop {2.5} ATR ({float(s['atr']):.2f}); " + ("SIMPLE demo version (not only the first close): after +1R the stop trails 1R behind, target moves ahead" if scfg.variant == "simple_breakout" else "chandelier trail 3.0 ATR"),
                              source="frozen S4 (legacy/s4) on BTCUSD H4", payload=dict(sig=s), ref_close=c.get("bar_close"), ref_feed="standard"))
    return out


def collect(cfg, now_utc: datetime) -> list:
    """Top up the BTC H4 store from the Standard terminal (read-only, under the MT5 lock), run the frozen S4 in its own process, return DemoSignals."""
    import MetaTrader5 as mt5
    from gold_unified.guard import load_env_file
    from gold_unified.lock import FileLock, run_child
    from . import store
    env = load_env_file(ROOT / ".env")
    std = dict(x.split("=", 1) for x in env.get("GOLD_WATCH_TERMINALS", "").split(";") if "=" in x).get("standard_622", "C:/Program Files/XMTrading MT5/terminal64.exe")
    with FileLock(ROOT / "work" / "mt5.lock", wait_s=180, ttl_s=1200):
        if not mt5.initialize(path=std, timeout=30000):
            raise RuntimeError(f"Standard terminal not reachable: {mt5.last_error()}")
        try:
            info = store.update_from_terminal(mt5)
        finally:
            mt5.shutdown()
    with tempfile.TemporaryDirectory(dir=str(ROOT / "work")) as td:
        out = Path(td) / "s.json"
        r = run_child([sys.executable, "-I", str(ROOT / "btc_demo" / "s4_btc_adapter.py"), "signals", "--store", str(STORE), "--lookback", str(LOOKBACK_BARS), "--out", str(out), *(["--simple"] if cfg.strategies[STRATEGY].variant == "simple_breakout" else [])], timeout=900)
        if r.returncode != 0 or not out.exists():
            raise RuntimeError(f"s4_btc_adapter failed (exit {r.returncode}): {(r.stderr or r.stdout)[-300:].strip()}")
        res = json.loads(out.read_text(encoding="utf-8"))
    return to_demo_signals(res["candidates"], cfg), info


class BtcData:
    """What the shared trailing / chart code needs from the market: the extreme since entry (M5 candles of the demo symbol) and the recent H4 frame."""

    def __init__(self, mt5):
        self.mt5 = mt5

    def peak_since(self, trade: dict):
        import numpy as np
        start = datetime.fromisoformat(trade["open_time"]).astimezone(timezone.utc) - timedelta(minutes=10)
        rates = self.mt5.copy_rates_range(trade["symbol"], self.mt5.TIMEFRAME_M5, start, datetime.now(timezone.utc))
        if rates is None or len(rates) == 0:
            return None
        return float(np.max(rates["high"])) if trade["direction"] > 0 else float(np.min(rates["low"]))

    def chart_frame(self, strategy: str, market: str):
        import pandas as pd
        if strategy == H4B:
            rates = self.mt5.copy_rates_from_pos("BTCUSD#", self.mt5.TIMEFRAME_M5, 0, 90)        # noqa: bar-limit (chart display window)
            if rates is None or len(rates) == 0:
                return None
            d = pd.DataFrame(rates)
            return d.assign(time=pd.to_datetime(d["time"], unit="s"))[["time", "open", "high", "low", "close"]]
        d = pd.read_parquet(STORE).iloc[-90:]            # noqa: bar-limit (chart display window)
        return d.assign(time=d["time_server"])[["time", "open", "high", "low", "close"]]


def run_tick(now_utc: datetime | None = None, force: bool = False, config_path=None, approval_path=None, ledger_path=None, collect_fn=None, collect_m5_fn=None) -> dict:
    t0 = time.time()
    now = now_utc or datetime.now(timezone.utc)
    from gold_unified.demo.config import check_approval, load_config
    from gold_unified.demo.ledger import DemoLedger
    cfg = load_config(config_path or CONFIG)
    led = DemoLedger(ledger_path or LEDGER)
    ok, why = check_approval(cfg, approval_path or APPROVAL)
    if not ok:
        _heartbeat("idle_not_approved", {"why": why.replace("config/DEMO_APPROVAL.txt", "config/BTC_DEMO_APPROVAL.txt")})
        return {"state": "idle", "reason": why.replace("config/DEMO_APPROVAL.txt", "config/BTC_DEMO_APPROVAL.txt")}
    last = led.get_state("last_processed_h4")
    is_due, close = due(now, last)
    if not force:
        v = led.get_state("retry_after")
        if v and now < datetime.fromisoformat(v):
            is_due = False
    killed = cfg.kill_file.exists() or bool(led.get_state("kill"))
    m5_due, m5_close = due_m5(now, led.get_state("last_processed_m5"), cfg)
    if not (is_due or m5_due or force) and not led.open_trades() and not killed:
        _heartbeat("sleeping")
        return {"state": "sleeping", "seconds": round(time.time() - t0, 3)}
    import MetaTrader5 as mt5
    from gold_unified.demo import executor as ex
    from gold_unified.demo.telegram_trade import IST, Notifier, candle_chart, entry_messages, exit_chart, exit_messages, ist_now, send_once_per_chat
    from gold_unified.guard import load_env_file
    from gold_unified.lock import FileLock
    notifier = Notifier(load_env_file(ROOT / ".env"))
    summary = {"state": "awake", "due": is_due, "orders": [], "rejections": 0}
    signals, collected, m5_done = [], False, False
    if m5_due:                                                      # first: an h4b signal goes stale quickly
        try:
            got = (collect_m5_fn or collect_m5)(cfg, now)
            signals += got
            m5_done = True
            led.log("INFO", "collect_M5", f"{len(got)} h4b signal(s) on BTCUSD")
        except Exception as e:
            m5_done = (now - m5_close).total_seconds() > M5_GIVE_UP_S
            led.log("ERROR", "collect_M5", f"{type(e).__name__}: {e}" + (" (GAVE UP on this M5 bar)" if m5_done else " (bar NOT marked processed; retry next minute)"))
    if is_due or force:
        try:
            got, info = (collect_fn or collect)(cfg, now)
            signals += got
            collected = True
            led.set_state("retry_after", "")
            led.log("WARN" if info.get("gap") else "INFO", "collect_H4", f"{len(got)} signal(s) from the frozen S4 on BTCUSD; store +{info.get('added')} bars" + ("; GAP in the H4 data" if info.get("gap") else ""))
        except Exception as e:
            age_s = (now - close).total_seconds()
            if age_s > GIVE_UP_S:
                collected = True                                    # abandon this bar LOUDLY so the next bar is not blocked
                led.log("ERROR", "collect_H4", f"GAVE UP on the H4 bar closed at {close.isoformat()} after {age_s / 60:.0f} min: {type(e).__name__}: {e}")
            else:
                led.set_state("retry_after", (now + timedelta(seconds=RETRY_S)).isoformat())
                led.log("ERROR", "collect_H4", f"{type(e).__name__}: {e} (bar NOT marked processed; retry in {RETRY_S} s)")
    with FileLock(ROOT / "work" / "mt5.lock", wait_s=180, ttl_s=1200):
        if not mt5.initialize(path=cfg.terminal_path):
            led.log("ERROR", "mt5", f"initialize failed {mt5.last_error()}")
            _heartbeat("mt5_error")
            return {**summary, "state": "mt5_error"}
        try:
            ap = approval_path or APPROVAL
            ex.guard(mt5, cfg, led, ap)
            kill = killswitch.enforce_kill(mt5, cfg, led)                  # BTC's own loss, not the whole account's equity (which also moves with the gold demo)
            sync = ex.sync_trades(mt5, cfg, led)
            data = BtcData(mt5)
            moved = ex.manage_trailing(mt5, cfg, led, data, ap) if not kill["killed"] else 0
            stopped = ex.enforce_time_stops(mt5, cfg, led, now) if not kill["killed"] else 0
            native = ex.manage_native_exits(mt5, cfg, led, now) if not kill["killed"] else 0          # h4b: flat before server midnight, 96-candle limit
            summary.update(sync=sync, trailing_moves=moved, time_stops=stopped, native_rule_exits=native, kill=kill)
            acct3 = str(mt5.account_info().login)[-3:]

            def notify(sig, out):
                plan = out["plan"]
                df = data.chart_frame(sig.strategy, sig.market)
                png = candle_chart(df, out["fill"], out["sl"], out["tp"], f"{sig.strategy} {sig.symbol} {sig.timeframe}", sig.direction, signal_time=sig.bar_time, tp_label="TP (protective)" if plan["protective_tp"] else "TP") if df is not None else None
                row = led.rows("SELECT checks FROM decisions WHERE signal_id=? ORDER BY id DESC LIMIT 1", (sig.signal_id,))
                sig_ist = datetime.fromisoformat(sig.signal_time_utc).astimezone(IST).strftime("%Y-%m-%d %H:%M")
                cap, det = entry_messages(strategy=sig.strategy, version=sig.version, symbol=sig.symbol, timeframe=sig.timeframe, direction=sig.direction, reason=sig.reason, signal_bar=sig.bar_time,
                                          signal_closed_ist=sig_ist, fill=out["fill"], sl=out["sl"], tp=out["tp"], protective_tp=plan["protective_tp"], lots=out["lots"], risk_usd=plan["risk_usd"],
                                          risk_price_usd=plan["risk_price_usd"], risk_costs_usd=plan["risk_slippage_usd"] + plan["risk_commission_usd"], conversion_rate=plan["conversion_rate"],
                                          reference_equity=plan["reference_equity"], real_equity=plan["equity"], spread=plan["spread"], slippage=(out["fill"] - plan["price"]) * sig.direction,
                                          account_last3=acct3, checks_passed=len(json.loads(row[0]["checks"])) if row else 0, experimental=True, now_ist=ist_now(), feed_offset=plan.get("feed_offset"))
                notifier.send("₿ BTC DEMO\n" + cap, png, details=det)

            if not kill["killed"]:
                for s in sorted(signals, key=lambda x: x.signal_time_utc):
                    try:
                        r = ex.process_signal(mt5, cfg, led, s, now_utc=now, approval_path=ap, notify=notify)
                        if r.get("order_ok"):
                            summary["orders"].append(f"{s.strategy} {s.symbol}")
                        elif r["decision"] == "REJECT":
                            summary["rejections"] += 1
                    except (ex.NotApproved, ex.AccountBlocked) as e:
                        led.log("CRITICAL", "guard", str(e))
                        break
            ex.sync_trades(mt5, cfg, led)
            for t in led.closed_trades():
                if led.get_state(f"exit_notified:{t['ticket']}") is None and notifier.configured:
                    cap, det = exit_messages(t, acct3)
                    try:                                                          # the chart screenshot of the finished trade; a missing chart never changes the message
                        df = data.chart_frame(t["strategy"], t["market"])
                        png = exit_chart(df, t, f"{t['strategy']} {t['symbol']} {t['timeframe']}") if df is not None else None
                    except Exception:
                        png = None
                    if send_once_per_chat(notifier, led, f"exit_notified:{t['ticket']}", "₿ BTC DEMO\n" + cap, png, det):
                        led.set_state(f"exit_notified:{t['ticket']}", "1")
        finally:
            mt5.shutdown()
    if collected:
        led.set_state("last_processed_h4", close.isoformat())
    if m5_done:
        led.set_state("last_processed_m5", m5_close.isoformat())
    led.log("INFO", "tick", json.dumps({k: v for k, v in summary.items() if k != "state"}, default=str)[:900])
    _heartbeat("awake_done", {"seconds": round(time.time() - t0, 1)})
    return {**summary, "seconds": round(time.time() - t0, 1)}
