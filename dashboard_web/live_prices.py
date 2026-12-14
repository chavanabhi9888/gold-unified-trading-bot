"""Live bid/ask for the dashboard's open trades, every minute. Lightweight (standard library + MetaTrader5, no pandas / matplotlib). READ-ONLY: it reads the ledgers through server.py's loaders and the Standard terminal's
symbol_info_tick, under mt5.lock with a short wait, and writes ONLY reports/trade_charts/live.json. With no open trade it never touches the terminal.
When run as a script it also refreshes the ForexFactory calendar (ff_calendar.py, at most hourly) and then runs the record-only news test (research\news_surprise) and the record-only H1 breakout test (research/h1_momentum).
Usage: python live_prices.py"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))
from gold_unified import atomic  # noqa: E402
import server as S  # noqa: E402

STD_TERMINAL = "C:/Program Files/XMTrading MT5/terminal64.exe"
SYMBOL = {"GOLD": "GOLD", "BTCUSD": "BTCUSD"}


def open_markets() -> set:
    return {t["market"] for t in S.demo_trades("ALL") + S.demo_trades("CRYPTO") if t["status"] == "open" and t["market"] in SYMBOL}


def main() -> dict:
    markets = open_markets()
    if not markets:
        return {"open_markets": []}
    import MetaTrader5 as mt5
    from gold_unified.lock import FileLock
    got = {}
    with FileLock(ROOT / "work" / "mt5.lock", wait_s=10, ttl_s=120):
        if mt5.initialize(path=STD_TERMINAL, timeout=15000):
            try:
                for m in markets:
                    mt5.symbol_select(SYMBOL[m], True)
                    t = mt5.symbol_info_tick(SYMBOL[m])
                    if t is not None and t.bid > 0:
                        got[m] = dict(bid=float(t.bid), ask=float(t.ask), time=datetime.now(timezone.utc).isoformat(timespec="seconds"), source="terminal")
            finally:
                mt5.shutdown()
    if got:
        f = S.IMAGE_ROOT / "live.json"
        try:
            old = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            old = {}
        prices = {**old.get("prices", {}), **got}
        f.parent.mkdir(parents=True, exist_ok=True)
        atomic.write_text(f, json.dumps(dict(updated=datetime.now(timezone.utc).isoformat(timespec="seconds"), prices=prices, candles=old.get("candles", {}), excursions=old.get("excursions", {}), watch=old.get("watch", {}), news_panel=old.get("news_panel", {}))))
    return {"open_markets": sorted(markets), "updated": sorted(got)}


if __name__ == "__main__":
    try:
        import ff_calendar                       # hourly ForexFactory calendar for the news panel; never allowed to disturb the prices
        ff_calendar.refresh()
    except Exception as e:
        print(f"calendar step skipped: {type(e).__name__}")
    print(main())
    try:                                          # spike alerts and headlines (alerts only, no order and no stop change)
        import news_watch
        print(news_watch.run())
    except Exception as e:
        print(f"alert step skipped: {type(e).__name__}: {e}")
    try:                                          # Telegram when a spike happens while a demo trade is open (alert only)
        import spike_alert
        print(spike_alert.run())
    except Exception as e:
        print(f"spike message step skipped: {type(e).__name__}")
    try:                                          # record-only news test (research/news_surprise/SPEC.md); no orders; runs after the prices so it can never delay them
        sys.path.insert(0, str(ROOT / "research" / "news_surprise"))
        import recorder
        print(recorder.run())
    except Exception as e:
        print(f"news record step skipped: {type(e).__name__}: {e}")
    try:                                          # record-only H1 breakout BUY test (research/h1_momentum/FORWARD_RULES.md); no orders
        sys.path.insert(0, str(ROOT / "research" / "h1_momentum"))
        import momentum_record
        print(momentum_record.run())
    except Exception as e:
        print(f"h1 breakout record step skipped: {type(e).__name__}: {e}")
