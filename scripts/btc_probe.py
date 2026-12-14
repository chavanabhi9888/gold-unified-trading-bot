"""READ-ONLY probe of BTCUSD on the Standard terminal: symbol specification, current spread and how much history exists per timeframe. Places no order; changes no setting except adding the symbol to Market Watch.
Holds mt5.lock only while talking to the terminal. Usage: python btc_probe.py"""
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(r"C:\GOLD_UNIFIED")
sys.path.insert(0, str(ROOT))
import MetaTrader5 as mt5  # noqa: E402

from gold_unified.guard import load_env_file  # noqa: E402
from gold_unified.lock import FileLock  # noqa: E402

SYM = "BTCUSD"
env = load_env_file(ROOT / ".env")
path = dict(x.split("=", 1) for x in env.get("GOLD_WATCH_TERMINALS", "").split(";") if "=" in x).get("standard_622", "C:/Program Files/XMTrading MT5/terminal64.exe")
with FileLock(ROOT / "work" / "mt5.lock", wait_s=180, ttl_s=1200):
    if not mt5.initialize(path=path):
        raise SystemExit(f"initialize failed {mt5.last_error()}")
    try:
        print("terminal:", mt5.terminal_info().name, "| max bars in chart setting:", getattr(mt5.terminal_info(), "maxbars", "n/a"))
        names = [s.name for s in (mt5.symbols_get("*BTC*") or [])]
        print("BTC-like symbols:", names)
        mt5.symbol_select(SYM, True)
        i = mt5.symbol_info(SYM)
        if i is None:
            raise SystemExit(f"{SYM} not available: {mt5.last_error()}")
        for k in ("name", "path", "description", "digits", "point", "trade_contract_size", "trade_tick_size", "trade_tick_value", "volume_min", "volume_step", "volume_max", "trade_mode", "spread", "spread_float",
                  "trade_stops_level", "trade_freeze_level", "swap_mode", "swap_long", "swap_short", "currency_base", "currency_profit", "margin_initial", "session_deals"):
            print(f"  {k}: {getattr(i, k, 'n/a')}")
        t = mt5.symbol_info_tick(SYM)
        print("  last tick:", datetime.fromtimestamp(t.time, tz=timezone.utc) if t else None, "bid/ask:", (t.bid, t.ask) if t else None)
        now = datetime.now(timezone.utc)
        for tf in ("D1", "H4", "H1", "M15", "M5", "M1"):
            code = getattr(mt5, f"TIMEFRAME_{tf}")
            if tf in ("M1", "M5"):
                r = mt5.copy_rates_from_pos(SYM, code, 0, 600_000)
            else:
                r = mt5.copy_rates_range(SYM, code, datetime(2009, 1, 1, tzinfo=timezone.utc), now)
            if r is None or len(r) == 0:
                print(f"  {tf}: no data ({mt5.last_error()})")
                continue
            print(f"  {tf}: {len(r)} bars, first {datetime.fromtimestamp(int(r['time'][0]), tz=timezone.utc):%Y-%m-%d %H:%M}, last {datetime.fromtimestamp(int(r['time'][-1]), tz=timezone.utc):%Y-%m-%d %H:%M}, "
                  f"median recorded spread {float(sorted(r['spread'])[len(r) // 2]):.0f} points")
    finally:
        mt5.shutdown()
