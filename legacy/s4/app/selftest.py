"""End-to-end formatting/chart/Telegram self-test using REAL stored bars but a clearly labelled TEST signal."""
from __future__ import annotations

import pandas as pd

from charts.chart_annotations import overlays_for
from charts.chart_generator import render_signal_chart
from data.market_data import load
from risk.sl_tp_engine import build_levels
from research.backtest import ExitSpec
from signals.signal_models import Signal
from signals.signal_storage import SignalStore
from telegram_alerts.bot import TelegramBot
from telegram_alerts.image_sender import send_new_signal


def make_test_signal(settings, params=dict(N=80, trail_atr=3.0)):
    h4 = load("H4").reset_index(drop=True)
    last = h4.iloc[-1]
    T = last.time + pd.Timedelta(minutes=240)
    atr = float((h4.high - h4.low).tail(14).mean())
    entry = float(last.close)
    sl = entry + 2.5 * atr                     # SELL-direction demo
    lv = build_levels(-1, entry, sl, ExitSpec(tp_r=(1.0, 2.0, 3.0)), sl_reason="TEST: 2.5 x ATR(H4) (illustrative)")
    s = Signal(signal_id=f"TEST-{T:%Y%m%d-%H%M}", symbol="GOLD", direction=-1, strategy="SELF-TEST (not a trade signal)", mode="research",
               created_utc=str(T), created_ist="", server_time=str(last.time_server), session="OFF", entry_type="market",
               entry=lv.entry, sl=lv.sl, tps=lv.tps, risk_points=lv.risk, rr=[round(x, 2) for x in lv.rr], atr=atr, spread=0.5,
               lots=0.0, risk_usd=0.0, risk_pct=0.0, expiry_utc=str(T + pd.Timedelta(minutes=30)), h4_bias="Bearish",
               htf_summary={"H4 setup": "TEST message - formatting check only"}, setup="Self-test of alert + chart pipeline",
               confirmation="n/a", reasons=["This is a pipeline test, NOT a trading signal."], failure_risks=["n/a"],
               invalidation="n/a", sl_reason="illustrative", tp_reasons=["illustrative markers"])
    tf_bars = h4
    ov = overlays_for("S4_TSMOM_H4", tf_bars, s, params)
    return s, tf_bars, ov


def run_selftest(settings) -> int:
    s, bars, ov = make_test_signal(settings)
    path = settings.chart_dir / f"{s.signal_id}.png"
    render_signal_chart(s, bars, path, tf_minutes=240, tf_label="H4", levels=ov["levels"], emas=ov["emas"])
    s.chart_path = str(path)
    bot = TelegramBot(settings.telegram.token, settings.telegram.chat_id, SignalStore(":memory:"))
    ok = send_new_signal(bot, s)
    print("telegram enabled:", bot.enabled, "| chart:", path)
    print("DELIVERY:", "OK - message sent" if (ok and bot.enabled) else "FAILED or disabled - see runtime/logs/xauusd.log")
    for m in bot.outbox:
        print(m.get("text") or m.get("caption"))
    return 0 if (ok or not bot.enabled) else 1
