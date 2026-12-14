"""Telegram trade cards: the entry caption (<= 1000 characters), the exit card, and the chart screenshots (entry and finished trade). Presentation only."""
import pandas as pd

from gold_unified.demo.telegram_trade import _held, candle_chart, entry_messages, exit_chart, exit_message, exit_messages


def frame(n=120):
    t = pd.date_range("2026-11-10", periods=n, freq="4h")
    c = 3600 + pd.Series(range(n)).mul(0.5) + pd.Series([(-1) ** i * 6 for i in range(n)])
    return pd.DataFrame(dict(time=t, open=c.shift(1).fillna(c.iloc[0]), close=c, high=c + 5, low=c - 5))


def trade(**kw):
    t = dict(direction=-1, net_pnl=25.5, net_r=1.8, strategy="S4", version="v1.0", symbol="GOLD.i#", lots=0.01, open_price=3640.0, open_time="2026-11-13 08:00:00+00:00", close_price=3590.0,
             close_time="2026-11-15 14:00:00+00:00", profit=26.0, commission=-0.3, swap=-0.2, exit_type="trailing_stop", exit_reason="trailing stop hit at 3590.00", sl_initial=3690.0, tp_initial=3200.0, protective_tp=1)
    t.update(kw)
    return t


def test_entry_caption_is_a_compact_card_under_the_photo_limit():
    cap, det = entry_messages(strategy="S4", version="v1.0", symbol="GOLD.i#", timeframe="H4", direction=-1, reason="H4 close beyond 80-bar low", signal_bar="2026-11-13 04:00:00", signal_closed_ist="2026-11-13 11:30",
                              fill=3640.0, sl=3690.0, tp=3140.0, protective_tp=True, lots=0.01, risk_usd=50.27, risk_price_usd=50.0, risk_costs_usd=0.27, conversion_rate=1.0, reference_equity=10000.0, real_equity=9990.0,
                              spread=0.27, slippage=-0.06, account_last3="325", checks_passed=22, now_ist="2026-11-13 11:36")
    assert len(cap) <= 1000 and cap.splitlines()[0].startswith("\U0001F534 <b>SELL</b>") and "DEMO ORDER OPENED" in cap and "Entry" in cap and "Stop" in cap and "Target" in cap and "trailing exit" in cap
    assert cap.count("\n") <= 8 and "WHY THIS TRADE" in det and "TRADE DETAILS" in det


def test_exit_card_shows_result_held_time_and_keeps_the_full_text_version():
    cap, det = exit_messages(trade(), "325")
    assert cap.startswith("\u2705 <b>WIN</b>  <b>+25.50 USD</b>  ·  <b>+1.80R</b>") and "held 2.2 days" in cap and "Entry  <code>3640</code>" in cap and "Exit   <code>3590</code>" in cap and "trailing_stop" in cap
    assert "<pre>" in det and "Net P&amp;L" in det and "ACCOUNT" in det and len(cap) <= 1000
    loss, _ = exit_messages(trade(net_pnl=-10.0, net_r=-1.0, close_time="2026-11-13 08:40:00+00:00"), "325")
    assert loss.startswith("\U0001F534 <b>LOSS</b>") and "held 40 min" in loss
    full = exit_message(trade(exit_type="protective_tp"), "325")
    assert "WHY IT EXITED" in full and "Protective exit" in full and "<pre>" in full
    assert _held(dict(open_time="x", close_time="y")) == ""                                   # unreadable times never break the card


def test_chart_screenshots_are_png():
    d = frame()
    assert candle_chart(d, 3640.0, 3690.0, 3140.0, "S4 GOLD.i# H4", -1, signal_time=d["time"].iloc[100])[:8] == b"\x89PNG\r\n\x1a\n"
    for t in (trade(), trade(protective_tp=0, direction=1, open_price=3600.0, close_price=3660.0, sl_initial=3550.0, tp_initial=3700.0, open_time="2026-11-20 12:00:00+00:00", close_time="2026-11-22 12:00:00+00:00"),
              trade(net_pnl=-12.0, net_r=-1.0)):
        png = exit_chart(frame(), t, "S4 GOLD.i# H4")
        assert png[:8] == b"\x89PNG\r\n\x1a\n" and len(png) > 9000
