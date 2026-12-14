"""Sends ONE clearly labelled SAMPLE (no order exists) in the real alert format: a headline with a current chart (strategy timeframe, entry/SL/TP), then the aligned details table.
Goes to the FIRST configured chat only unless 'all' is given. Usage: python demo_telegram_test.py [first|all] [exit]"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(r"C:\GOLD_UNIFIED")
sys.path.insert(0, str(ROOT))
from gold_unified.demo.telegram_trade import Notifier, candle_chart, entry_messages, exit_message, ist_now  # noqa: E402
from gold_unified.guard import load_env_file  # noqa: E402

env = load_env_file(ROOT / ".env")
n = Notifier(env)
if not n.configured:
    print("Telegram is not configured (token and chat ids required in .env); nothing sent.")
    sys.exit(2)
first = not (len(sys.argv) > 1 and sys.argv[1] == "all")
m15 = pd.read_parquet(ROOT / "data" / "gold" / "M15.parquet")
d = m15.iloc[-90:].reset_index(drop=True)
price = float(d["close"].iloc[-1])
pc = d["close"].shift()
atr = float(pd.concat([d["high"] - d["low"], (d["high"] - pc).abs(), (d["low"] - pc).abs()], axis=1).max(axis=1).rolling(14).mean().iloc[-1])
sl = round(price - 1.5 * atr, 2)
risk = price - sl
tp = round(price + 2.0 * risk, 2)
lots = int((50.0 / (risk * 100)) / 0.01) * 0.01
cap, det = entry_messages(strategy="P6", version="legacy (frozen)", symbol="GOLD.i#", timeframe="M15", direction=1,
                          reason="SAMPLE TEXT. A real alert states the exact rule that fired, for example: HAMMER candle at an H4 support level 3,591.2 (touched 4 times), volume 1.6x its 20-bar "
                                 "average, H1 EMA200 trend up, daily trend agrees; target = the next resistance (capped at 3R). Values below are ILLUSTRATIVE on the current chart, not a signal.",
                          signal_bar=str(d["time"].iloc[-1]), signal_closed_ist=ist_now(), fill=price, sl=sl, tp=tp, protective_tp=False, lots=round(lots, 2), risk_usd=round(lots * risk * 100, 2),
                          risk_price_usd=14.0, risk_costs_usd=0.28, conversion_rate=1.0, reference_equity=10000.0, real_equity=9982.34, spread=0.27, slippage=0.05, account_last3="325", checks_passed=17, test=True, now_ist=ist_now(), feed_offset=0.04)
png = candle_chart(d, price, sl, tp, "SAMPLE: GOLD.i# M15 (current market), illustrative entry / SL / TP", 1, signal_time=d["time"].iloc[-1])
c1 = n.send(cap, png, only_first=first, details=det)
print("entry sample sent to", c1, "chat(s); caption", len(cap), "characters, details", len(det), "characters")
if "exit" in sys.argv:
    t = dict(direction=1, net_pnl=-52.4, strategy="P6", version="legacy", symbol="GOLD.i#", lots=0.05, open_price=price, open_time="SAMPLE", close_price=sl, close_time="SAMPLE",
             profit=-50.0, commission=-2.0, swap=-0.4, net_r=-1.05, exit_type="initial_stop", exit_reason="SAMPLE: initial stop loss hit at %.2f" % sl)
    c2 = n.send("\U0001F9EA <b>TEST MESSAGE: SAMPLE ONLY</b>\n\n" + exit_message(t, "325"), None, only_first=first)
    print("exit sample sent to", c2, "chat(s)")
