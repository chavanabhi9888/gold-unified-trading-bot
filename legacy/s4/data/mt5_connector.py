"""Thin, testable wrapper over the official MetaTrader5 package."""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass, asdict
from typing import Any

import pandas as pd

from data.timezone import server_to_utc, epoch_to_utc, DEFAULT_RULE

log = logging.getLogger(__name__)

try:  # the package only exists on Windows
    import MetaTrader5 as _mt5
except Exception:  # pragma: no cover
    _mt5 = None

TF_NAMES = ["M1", "M5", "M15", "M30", "H1", "H4", "D1", "W1"]
TF_MINUTES = {"M1": 1, "M5": 5, "M15": 15, "M30": 30, "H1": 60, "H4": 240, "D1": 1440, "W1": 10080}


class MT5Error(RuntimeError):
    pass


@dataclass
class SymbolSpec:
    name: str
    digits: int
    point: float
    tick_size: float
    tick_value: float
    contract_size: float
    volume_min: float
    volume_step: float
    volume_max: float
    stops_level: int
    freeze_level: int
    spread_points: int
    spread_float: bool
    trade_mode: int
    currency_profit: str
    currency_margin: str
    path: str
    swap_long: float
    swap_short: float

    def dict(self) -> dict[str, Any]:
        return asdict(self)

    @property
    def value_per_price_unit_per_lot(self) -> float:
        """USD P/L per 1.00 price move per 1.0 lot (e.g. 100 for XM GOLD)."""
        return self.tick_value / self.tick_size


class MT5Connector:
    def __init__(self, cfg, mt5_module=None, tz_rule: str = DEFAULT_RULE):
        self.cfg = cfg                      # app.config.MT5Config
        self.mt5 = mt5_module or _mt5
        self.tz_rule = tz_rule
        self.symbol: str | None = cfg.symbol or None
        self._connected = False
        if self.mt5 is None:
            raise MT5Error("MetaTrader5 package not available")

    # ---------------------------------------------------------------- connection
    def connect(self, retries: int = 3, delay: float = 2.0) -> None:
        kw: dict[str, Any] = {}
        if self.cfg.path:
            kw["path"] = self.cfg.path
        if self.cfg.login:
            kw.update(login=self.cfg.login, password=self.cfg.password, server=self.cfg.server)
        last = None
        for i in range(retries):
            if self.mt5.initialize(**kw):
                last = None
                break
            last = self.mt5.last_error()
            log.warning("MT5 initialize failed (%s), attempt %d/%d", last, i + 1, retries)
            self.mt5.shutdown()
            time.sleep(delay * (i + 1))
        if last is not None:
            raise MT5Error(f"MT5 initialize failed: {last}")
        self._validate()
        self._connected = True

    def _validate(self) -> None:
        ti = self.mt5.terminal_info()
        if ti is None or not ti.connected:
            raise MT5Error("Terminal not connected to broker")
        acc = self.mt5.account_info()
        if acc is None:
            raise MT5Error("No account logged in on the terminal")
        if self.cfg.expected_server and acc.server != self.cfg.expected_server:
            log.warning("Connected server %r != expected %r", acc.server, self.cfg.expected_server)
        log.info("MT5 connected: server=%s company=%s demo=%s", acc.server, acc.company, acc.trade_mode == 0)

    def is_connected(self) -> bool:
        try:
            ti = self.mt5.terminal_info()
            return bool(ti and ti.connected)
        except Exception:
            return False

    def ensure_connected(self, retries: int = 5, delay: float = 3.0) -> bool:
        """Graceful reconnect. Returns True if connection is healthy."""
        if self.is_connected():
            return True
        log.error("MT5 connection lost - attempting reconnect")
        self._connected = False
        try:
            self.mt5.shutdown()
        except Exception:
            pass
        try:
            self.connect(retries=retries, delay=delay)
            return True
        except MT5Error as e:
            log.error("Reconnect failed: %s", e)
            return False

    def shutdown(self) -> None:
        try:
            self.mt5.shutdown()
        finally:
            self._connected = False

    def account_summary(self) -> dict[str, Any]:
        a = self.mt5.account_info()
        if a is None:
            raise MT5Error("account_info unavailable")
        # login deliberately omitted from logs/summaries
        return dict(server=a.server, company=a.company, currency=a.currency, leverage=a.leverage,
                    balance=a.balance, equity=a.equity, demo=a.trade_mode == 0)

    # ---------------------------------------------------------------- symbols
    def discover_symbol(self) -> str:
        if self.symbol:
            if self.mt5.symbol_info(self.symbol) is None:
                raise MT5Error(f"Configured symbol {self.symbol!r} not found on broker")
            self.mt5.symbol_select(self.symbol, True)
            return self.symbol
        syms = self.mt5.symbols_get() or []
        by_name = {s.name: s for s in syms}
        for cand in ("XAUUSD", "GOLD", "XAUUSD.", "XAUUSDm", "GOLDm"):
            if cand in by_name:
                self.symbol = cand
                break
        else:
            pool = [s for s in syms if "XAU" in s.name.upper() and s.currency_profit == "USD"
                    and "spot metal" in (s.path or "").lower()]
            if not pool:
                raise MT5Error("No XAUUSD-like symbol found")
            self.symbol = sorted(pool, key=lambda s: len(s.name))[0].name
        self.mt5.symbol_select(self.symbol, True)
        log.info("Discovered gold symbol: %s", self.symbol)
        return self.symbol

    def symbol_spec(self, symbol: str | None = None) -> SymbolSpec:
        sym = symbol or self.symbol or self.discover_symbol()
        i = self.mt5.symbol_info(sym)
        if i is None:
            raise MT5Error(f"symbol_info({sym}) failed")
        return SymbolSpec(
            name=i.name, digits=i.digits, point=i.point, tick_size=i.trade_tick_size,
            tick_value=i.trade_tick_value, contract_size=i.trade_contract_size,
            volume_min=i.volume_min, volume_step=i.volume_step, volume_max=i.volume_max,
            stops_level=i.trade_stops_level, freeze_level=i.trade_freeze_level,
            spread_points=i.spread, spread_float=i.spread_float, trade_mode=i.trade_mode,
            currency_profit=i.currency_profit, currency_margin=i.currency_margin, path=i.path,
            swap_long=i.swap_long, swap_short=i.swap_short)

    # ---------------------------------------------------------------- market data
    def _tf(self, name: str) -> int:
        return getattr(self.mt5, f"TIMEFRAME_{name}")

    def get_rates(self, tf: str, count: int, start_pos: int = 0, symbol: str | None = None) -> pd.DataFrame:
        """Most recent `count` bars (start_pos=0 includes the forming bar)."""
        sym = symbol or self.symbol or self.discover_symbol()
        raw = self.mt5.copy_rates_from_pos(sym, self._tf(tf), start_pos, count)
        if raw is None or len(raw) == 0:
            raise MT5Error(f"No rates for {sym} {tf}: {self.mt5.last_error()}")
        return self.rates_to_frame(raw, self.tz_rule)

    @staticmethod
    def rates_to_frame(raw, tz_rule: str = DEFAULT_RULE) -> pd.DataFrame:
        df = pd.DataFrame(raw)
        df["time_server"] = pd.to_datetime(df["time"], unit="s")
        df["time"] = server_to_utc(pd.DatetimeIndex(df["time_server"]), tz_rule)
        df = df.rename(columns={"tick_volume": "volume"})
        keep = ["time", "time_server", "open", "high", "low", "close", "volume", "spread", "real_volume"]
        return df[keep]

    def get_tick(self, symbol: str | None = None) -> dict[str, Any]:
        sym = symbol or self.symbol or self.discover_symbol()
        t = self.mt5.symbol_info_tick(sym)
        if t is None or t.bid <= 0 or t.ask <= 0:
            raise MT5Error(f"No valid tick for {sym}: {self.mt5.last_error()}")
        spec_point = self.mt5.symbol_info(sym).point
        return dict(bid=t.bid, ask=t.ask, spread=t.ask - t.bid, spread_points=(t.ask - t.bid) / spec_point,
                    time_server=pd.Timestamp(t.time, unit="s"), time_utc=epoch_to_utc(t.time, self.tz_rule),
                    time_msc=t.time_msc)

    def server_time_now_utc(self) -> pd.Timestamp:
        """Latest tick time interpreted as UTC (used for staleness checks)."""
        return self.get_tick()["time_utc"]
