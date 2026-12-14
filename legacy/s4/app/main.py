"""XAUUSD research & paper-trading system - entry point.

  python -m app.main check            environment / MT5 / symbol diagnostics
  python -m app.main research         run the frozen research pipeline summary (reads reports)
  python -m app.main paper            run the real-time paper-trading loop (Telegram alerts)
  python -m app.main paper --once     one scan/processing cycle, then exit
  python -m app.main selftest         send a synthetic test signal + chart to Telegram (no MT5 needed)
"""
from __future__ import annotations

import argparse
import logging
import signal as os_signal
import sys
import time
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

from app.config import load_settings
from app.logging_config import setup_logging
from data.mt5_connector import MT5Connector, MT5Error
from execution.mt5_execution import assert_live_disabled
from execution.paper_trading import PaperTrader
from risk.risk_manager import RiskManager
from signals.signal_storage import SignalStore
from risk.market_guard import MarketGuard
from strategy.news_aware import NewsAwareS4
from strategy.calendar_providers import FairEconomyProvider
from strategy.news_guard import NewsGuard, NewsPolicy
from strategy.signal_engine import SignalEngine
from telegram_alerts import alert_formatter as fmt
from telegram_alerts.bot import TelegramBot
from telegram_alerts.image_sender import send_new_signal

log = logging.getLogger("main")
SELECTED = (NewsAwareS4, dict(N=80, trail_atr=3.0))     # S4N v1.1.0-news: frozen S4 rules + live news/market gates
STATS_LINE = ("EXPERIMENTAL - 2014-2026 backtest (291 trades): +0.13R/trade, PF 1.32, win rate 41%; OOS 2023-26: +0.23R, PF 1.61, "
              "but not statistically significant (p~0.10) and driven by long trades in a bull market.")
_stop = False


def _handle(sig, frm):
    global _stop
    _stop = True


def build(settings):
    store = SignalStore(settings.db_path)
    bot = TelegramBot(settings.telegram.token, settings.telegram.chat_id, store, async_mode=True)
    conn = MT5Connector(settings.mt5)
    risk = RiskManager(settings.risk)
    return store, bot, conn, risk


def cmd_check(settings) -> int:
    conn = MT5Connector(settings.mt5)
    conn.connect()
    print("account:", conn.account_summary())
    print("symbol:", conn.discover_symbol())
    print("spec:", conn.symbol_spec().dict())
    print("tick:", conn.get_tick())
    print("telegram configured:", settings.telegram.enabled, "| mode:", settings.mode)
    conn.shutdown()
    return 0


def cmd_paper(settings, once: bool) -> int:
    assert_live_disabled(settings)
    if settings.mode != "paper":
        print("TRADING_MODE must be 'paper' for this command"); return 2
    store, bot, conn, risk = build(settings)
    conn.connect(); conn.discover_symbol()
    strat = SELECTED[0](**SELECTED[1])
    news = NewsGuard(FairEconomyProvider(), NewsPolicy())
    news.refresh()
    market = MarketGuard()
    engine = SignalEngine(settings, conn, store, strat, risk, STATS_LINE, news=news, market=market)
    trader = PaperTrader(store, bot, risk, settings.cost.slippage)
    bot.send_message(fmt.system("STARTED", f"mode=PAPER  symbol={conn.symbol}  strategy={strat.name} v{strat.version} [EXPERIMENTAL]\n"
                                f"risk/trade={settings.risk.risk_per_trade_pct}%  equity(sim)={risk.equity:.0f} USD", pd.Timestamp.now(tz="UTC")))
    os_signal.signal(os_signal.SIGINT, _handle)
    try:
        os_signal.signal(os_signal.SIGTERM, _handle)
    except Exception:
        pass
    mt5_down = False
    while not _stop:
        try:
            if not conn.ensure_connected():
                if not mt5_down:
                    bot.send_message(fmt.system("MT5_LOST", "reconnect attempts failing", pd.Timestamp.now(tz="UTC")), dedupe_key=f"mt5lost:{int(time.time() // 900)}")
                    mt5_down = True
                time.sleep(15); continue
            if mt5_down:
                bot.send_message(fmt.system("MT5_RESTORED", "", pd.Timestamp.now(tz="UTC"))); mt5_down = False
            tick = conn.get_tick()
            now = tick["time_utc"]
            wall = pd.Timestamp.now(tz="UTC")
            m1 = conn.get_rates("M1", 3000)
            m1 = m1[m1["time"] + pd.Timedelta(minutes=1) <= now]
            # ---- independent market guards (spread / volatility / displacement / feed / MT5)
            rep = market.evaluate(wall, tick, m1, conn.is_connected())
            for cond, state, text in rep.events:
                log.warning("market guard %s %s: %s", cond, state, text)
                bot.send_message(fmt.guard_event(cond, state, text, wall), dedupe_key=f"guard:{cond}:{state}:{wall:%Y%m%d%H%M}")
            # ---- news calendar transitions (upcoming / blackout start / end / unavailable / restored)
            news.refresh()
            for kind, payload, key in news.poll_transitions(wall):
                if kind in ("UPCOMING", "STARTED", "ENDED"):
                    bot.send_message(fmt.news_event(kind, payload), dedupe_key=key)
                elif kind == "UNAVAILABLE":
                    log.error("NEWS DATA UNAVAILABLE: %s", payload.reason)
                    bot.send_message(fmt.news_unavailable(payload, news.policy.block_on_unavailable), dedupe_key=key)
                elif kind == "RESTORED":
                    bot.send_message(fmt.news_unavailable(payload, restored=True), dedupe_key=key)
            # lifecycle of open signals from completed M1 bars
            risk.note_bar(float((m1.high - m1.low).iloc[-1]), float((m1.high - m1.low).tail(60).mean()) or 1.0, now)
            trader.process(m1)
            for sig, blocked in engine.scan(now):
                if blocked:
                    nd = news.check(wall)
                    if nd.blackout is not None:
                        bot.send_message(fmt.news_event("SIGNAL_BLOCKED", nd.blackout, blocked_signal=f"{sig.side} {sig.symbol}"), dedupe_key=f"blk:{sig.signal_id}")
                    elif nd.unavailable:
                        bot.send_message(fmt.news_unavailable(news.status(wall)) + "\nSignal blocked: " + f"{sig.side} {sig.symbol}", dedupe_key=f"blk:{sig.signal_id}")
                    else:
                        bot.send_message(fmt.system("RISK_BLOCK", f"{sig.side} {sig.signal_id}: " + "; ".join(blocked), now), dedupe_key=f"blk:{sig.signal_id}")
                    continue
                trader.register(sig)
                send_new_signal(bot, sig, STATS_LINE)
        except MT5Error as e:
            log.error("MT5 data error: %s", e)
            bot.send_message(fmt.system("DATA_ERROR", str(e), pd.Timestamp.now(tz="UTC")), dedupe_key=f"dataerr:{int(time.time() // 900)}")
        except Exception:
            log.exception("unexpected error in main loop")
        if once:
            break
        time.sleep(20)
    bot.send_message(fmt.system("STOPPED", "graceful shutdown", pd.Timestamp.now(tz="UTC")))
    bot.flush(30)
    conn.shutdown()
    return 0


def cmd_selftest(settings) -> int:
    """Synthetic end-to-end check of formatting + chart + Telegram delivery (no MT5, no real prices implied)."""
    from app.selftest import run_selftest
    return run_selftest(settings)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["check", "paper", "selftest", "research"])
    ap.add_argument("--once", action="store_true")
    a = ap.parse_args(argv)
    settings = load_settings()
    setup_logging(settings.runtime_dir / "logs")
    if a.command == "check":
        return cmd_check(settings)
    if a.command == "paper":
        return cmd_paper(settings, a.once)
    if a.command == "selftest":
        return cmd_selftest(settings)
    print("Run research scripts directly: python research/run_dev.py | run_val.py | run_oos.py (see OPERATIONS.md)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
