"""Connects to MetaTrader 5 and downloads candles."""
import MetaTrader5 as mt5
import pandas as pd

import config

TIMEFRAMES = {
    "M1": mt5.TIMEFRAME_M1, "M5": mt5.TIMEFRAME_M5, "M15": mt5.TIMEFRAME_M15,
    "M30": mt5.TIMEFRAME_M30, "H1": mt5.TIMEFRAME_H1, "H4": mt5.TIMEFRAME_H4,
    "D1": mt5.TIMEFRAME_D1,
}


def connect():
    kwargs = {}
    if config.MT5_PATH:
        kwargs["path"] = config.MT5_PATH
    if config.MT5_LOGIN:
        kwargs.update(login=int(config.MT5_LOGIN), password=config.MT5_PASSWORD,
                      server=config.MT5_SERVER)
    if not mt5.initialize(**kwargs):
        raise SystemExit(f"MT5 connection failed: {mt5.last_error()}\n"
                         "Open your XM MT5 terminal, log in, then run again.")
    symbol = config.SYMBOL or find_gold_symbol()
    if not mt5.symbol_select(symbol, True):
        raise SystemExit(f"Symbol '{symbol}' not found. Set SYMBOL in config.py "
                         "to the exact name shown in MT5 Market Watch.")
    return symbol


def find_gold_symbol():
    candidates = []
    for pattern in ("*XAUUSD*", "*GOLD*"):
        candidates += [s.name for s in (mt5.symbols_get(pattern) or [])]
    # prefer the plain names first
    for preferred in ("XAUUSD", "GOLD"):
        if preferred in candidates:
            return preferred
    usd = [c for c in candidates if "EUR" not in c and "AUD" not in c]
    if usd:
        return sorted(usd, key=len)[0]
    raise SystemExit("Could not find a gold symbol. Set SYMBOL in config.py.")


def get_spread(symbol):
    info = mt5.symbol_info(symbol)
    if info and info.spread and info.point:
        return info.spread * info.point
    return config.DEFAULT_SPREAD


def get_candles(symbol, timeframe, count):
    rates = mt5.copy_rates_from_pos(symbol, TIMEFRAMES[timeframe], 0, count)
    if rates is None or len(rates) == 0:
        raise SystemExit(f"No data for {symbol} {timeframe}: {mt5.last_error()}")
    df = pd.DataFrame(rates)
    df["time"] = pd.to_datetime(df["time"], unit="s")
    return df[["time", "open", "high", "low", "close", "tick_volume"]]


def load_candles(symbol, entry_bars):
    """CLOSED candles for every timeframe in config.SR_TIMEFRAMES (the forming candle is
    dropped). Higher timeframes get enough bars to cover the same period + LEVEL_MAX_AGE."""
    import strategy
    entry_min = strategy.TF_MINUTES[config.ENTRY_TF]
    tfs = list(dict.fromkeys([config.ENTRY_TF] + list(config.SR_TIMEFRAMES) + [config.TREND_TF, config.HTF_TF]))
    out = {}
    for tf in tfs:
        count = entry_bars * entry_min // strategy.TF_MINUTES[tf] + config.LEVEL_MAX_AGE + 20
        out[tf] = get_candles(symbol, tf, count + 1).iloc[:-1]
    return out


def load_candles_until(symbol, end):
    """Research only: candles that had fully CLOSED at or before `end` (server time).
    A candle is kept only if open time + its length <= end, so no candle that straddles the
    cut-off and nothing later can leak in. The entry timeframe returns all history before
    `end`; the other timeframes get the same look-back rule as load_candles()."""
    import strategy
    end = pd.Timestamp(end)
    tfs = list(dict.fromkeys([config.ENTRY_TF] + list(config.SR_TIMEFRAMES) + [config.TREND_TF, config.HTF_TF]))
    raw = {}
    for tf in tfs:
        d = get_candles(symbol, tf, 200000)
        closed = d["time"] + pd.Timedelta(minutes=strategy.TF_MINUTES[tf]) <= end
        raw[tf] = d[closed].reset_index(drop=True)
    entry_n = len(raw[config.ENTRY_TF])
    entry_min = strategy.TF_MINUTES[config.ENTRY_TF]
    out = {}
    for tf in tfs:
        count = entry_n * entry_min // strategy.TF_MINUTES[tf] + config.LEVEL_MAX_AGE + 20
        out[tf] = raw[tf].iloc[-count:].reset_index(drop=True)
    return out


def shutdown():
    mt5.shutdown()
