"""DEMO EXECUTION configuration, approval gate and hard account block.

* Live trading is not a supported mode anywhere in this package. The account must be a DEMO account (broker flag), have the approved number
  and be on an approved server; any other account or server is blocked at startup and before every order.
* Nothing can be ordered until the owner has approved THIS exact configuration: config/DEMO_APPROVAL.txt must contain the SHA-256 of the
  configuration file and the account number. Editing the configuration invalidates the approval.
"""
from __future__ import annotations

import hashlib
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = ROOT / "config" / "demo_execution.toml"
DEFAULT_APPROVAL = ROOT / "config" / "DEMO_APPROVAL.txt"
LIVE_MODES_FORBIDDEN = ("LIVE", "REAL", "PRODUCTION")


class DemoConfigError(ValueError):
    pass


@dataclass(frozen=True)
class StrategyCfg:
    name: str
    enabled: bool
    symbol_map: dict            # strategy market -> broker symbol
    timeframe: str
    experimental: bool
    magic: int
    has_native_tp: bool
    trailing: str               # "none" | "peak_trail_r"
    trail_value: float          # peak_trail_r: trailing distance in R (1.2)
    max_signal_age_min: int
    note: str = ""
    require_news_class: str = "VALID"
    allowed_markets: tuple = ()  # markets approved for this strategy (empty = every market in symbol_map)
    symbol_suffix: str = ""      # broker suffix for markets not in symbol_map (module B: '#')
    allow_concurrent: bool = False   # True: several simultaneous trades on one symbol (frozen forward_h4b allows it); False: one at a time like the frozen backtests
    max_hold_hours: float = 0.0      # frozen time stop (S4/S4N: 40 days = 960 h); 0 = none
    source: str = "frozen_strategy"  # "frozen_strategy" | "forward_h4b_ledger" (copies the frozen bot's own order) | "native_h4b" / "native_h4pb" (vendored frozen code, no dependence on the old bots)
    tp_rr: float = 0.0               # > 0: take profit = this many stop distances from the FILL (frozen forward_h4b / forward_h4pb: 3.0)
    sl_from_fill: bool = False       # True: the stop is the signal's stop DISTANCE applied to the fill (frozen forward_h4pb), not an absolute price
    cost_ratio_max: float = 0.0      # > 0: frozen cost filter, (spread + cost_extra) / stop distance must not exceed this (forward_h4b: 0.15)
    cost_extra: float = 0.0          # entry + stop slippage allowance of the frozen cost filter in price units (forward_h4b: 0.10 + 0.10)
    max_entry_drift: float = 0.0     # > 0: per-strategy override of the price-drift limit, as a fraction of the stop distance (forward_h4b: 0.5)
    no_entry_after_server_minute: int = 0   # > 0: no new entries from this minute of the server day (forward_h4b: 1410 = 23:30)
    flatten_server_minute: int = 0   # > 0: close the position from this minute of the server day (forward_h4b: 1435 = 23:55, flat before the daily rollover)
    time_stop_bars: int = 0          # > 0: close when this many closed candles have passed without the favourable excursion reaching time_stop_min_mfe_r (forward_h4b: 12 M5 candles)
    time_stop_min_mfe_r: float = 1.0
    max_hold_bars: int = 0           # > 0: close after this many closed candles (forward_h4b: 96 M5 candles)
    bar_minutes: int = 0             # candle length for the bar rules above
    variant: str = "standard"         # forward_h4b_native: "standard" or "trailing_breakout"; P6 / P9b: "standard" or "no_min_atr_stop"
    level_in_way_block: bool = False  # P6 demo: no entry when a recent support / resistance lies between the entry and the target
    weak_volume_bounce: bool = False  # P6 demo: the support bounce (BUY) needs weak volume, like the resistance rejection
    owner_levels_block: bool = False  # no BUY just under / SELL just above one of the owner's own dashboard levels (ma_demo.sr.manual_levels)
    owner_levels_near_r: float = 0.0  # > 0 (h4b, owner 11 Dec 2026): skip when one of the owner's levels lies within this many stop distances ahead of the entry ...
    strong_candle_atr: float = 0.0    # ... unless the signal candle's body is at least this many ATR in the trade's direction (0: no exception)
    session_hours: str = "standard"  # forward_h4b_native: "standard" (frozen 3-hour breakout windows) or "long"
    adaptive_tp_sr: bool = False     # MA_M1: cap 2R target at frozen S/R
    sr_buffer_atr: float = 0.10       # obstacle clearance as a fraction of frozen ATR
    min_reward_r: float = 1.50        # reject if S/R leaves less than this R
    max_reward_r: float = 2.00        # maximum target distance in R
    stop_max_atr: float = 0.0         # MA_M1: > 0: stop beyond the frozen S/R level, at most this many ATR from the entry
    take_profit_max_usd: float = 0.0  # MA_M1: > 0: the target is never farther than this many price units from the entry
    stop_min_usd: float = 0.0         # MA_M1: the stop is never nearer than this many price units (0 = no minimum)

    def resolve_symbol(self, market: str) -> str | None:
        """Broker symbol for an APPROVED market, else None (the signal is then rejected as 'market not approved')."""
        if market in self.symbol_map:
            return self.symbol_map[market]
        if market in self.allowed_markets:
            return market + self.symbol_suffix
        return None


@dataclass(frozen=True)
class DemoConfig:
    raw: dict
    path: Path
    account_number: int
    account_server: str
    allowed_servers: tuple
    terminal_path: str
    risk: dict
    protection: dict
    strategies: dict = field(default_factory=dict)
    sizing: dict = field(default_factory=dict)

    @property
    def fixed_lot(self) -> float:
        return float(self.sizing["fixed_lot"])

    @property
    def reference_equity(self) -> float:
        """Used for REPORTING only (percent-of-reference figures). Never used for position sizing."""
        return float(self.sizing["reporting_reference_equity"])

    @property
    def kill_file(self) -> Path:
        return Path(self.risk["kill_switch_file"])


def config_hash(path: str | Path = DEFAULT_CONFIG) -> str:
    return hashlib.sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def load_config(path: str | Path = DEFAULT_CONFIG) -> DemoConfig:
    p = Path(path)
    raw = tomllib.loads(p.read_text(encoding="utf-8"))
    mode = str(raw.get("meta", {}).get("mode", "")).upper()
    if mode != "DEMO_ONLY" or any(x in mode for x in LIVE_MODES_FORBIDDEN):
        raise DemoConfigError("meta.mode must be exactly DEMO_ONLY; live trading is not supported")
    acct = raw.get("account", {})
    for k in ("number", "server", "terminal_path"):
        if not acct.get(k):
            raise DemoConfigError(f"account.{k} is required")
    if str(acct.get("required_trade_mode", "")).upper() != "DEMO":
        raise DemoConfigError("account.required_trade_mode must be DEMO")
    servers = tuple(acct.get("allowed_servers") or [acct["server"]])
    if acct["server"] not in servers:
        raise DemoConfigError("account.server must be in account.allowed_servers")
    risk, prot = raw.get("risk", {}), raw.get("protection", {})
    need = ("per_trade_risk_limit_pct", "exit_slippage_allowance_spreads", "daily_loss_limit_pct", "weekly_loss_limit_pct", "max_open_positions", "group_open_risk_cap_pct",
            "total_open_risk_cap_pct", "max_spread_to_stop_ratio", "max_entry_drift_to_stop_ratio", "kill_switch_file", "kill_on_drawdown_pct",
            "max_feed_offset_to_stop_ratio", "max_stop_distance_change_ratio")
    miss = [k for k in need if k not in risk]
    if miss:
        raise DemoConfigError(f"risk section missing: {miss}")
    if not (0 < risk["per_trade_risk_limit_pct"] <= 1.0):
        raise DemoConfigError("risk.per_trade_risk_limit_pct is a REJECTION limit on the all-in risk of the fixed-lot trade and may not exceed 1.0% of real equity")
    sizing = raw.get("sizing", {})
    if str(sizing.get("equity_basis", "")) != "fixed_lot":
        raise DemoConfigError("[sizing].equity_basis must be exactly 'fixed_lot': lot size is never derived from balance, equity or virtual equity")
    if abs(float(sizing.get("fixed_lot", 0)) - 0.01) > 1e-12 or float(sizing.get("reporting_reference_equity", 0)) <= 0:
        raise DemoConfigError("[sizing] needs fixed_lot = 0.01 exactly (the approved demo lot) and a positive reporting_reference_equity (reporting only)")
    if not (prot.get("require_sl") is True and prot.get("require_tp") is True):
        raise DemoConfigError("protection.require_sl and protection.require_tp must both be true")
    strategies = {}
    for name, s in (raw.get("strategies") or {}).items():
        strategies[name] = StrategyCfg(name=name, enabled=bool(s.get("enabled", False)), symbol_map=dict(s.get("symbol_map") or {}), timeframe=str(s["timeframe"]),
                                       experimental=bool(s.get("experimental", False)), magic=int(s["magic"]), has_native_tp=bool(s.get("has_native_tp", False)),
                                       trailing=str(s.get("trailing", "none")), trail_value=float(s.get("trail_value", 0.0)), max_signal_age_min=int(s.get("max_signal_age_min", 10)), note=str(s.get("note", "")),
                                       require_news_class=str(s.get("require_news_class", raw.get("news", {}).get("require_class", "VALID"))), allowed_markets=tuple(s.get("allowed_markets") or ()), symbol_suffix=str(s.get("symbol_suffix", "")),
                                       allow_concurrent=bool(s.get("allow_concurrent", False)),
                                       max_hold_hours=float(s.get("max_hold_hours", 0.0)), source=str(s.get("source", "frozen_strategy")),
                                       tp_rr=float(s.get("tp_rr", 0.0)), sl_from_fill=bool(s.get("sl_from_fill", False)), cost_ratio_max=float(s.get("cost_ratio_max", 0.0)), cost_extra=float(s.get("cost_extra", 0.0)),
                                       max_entry_drift=float(s.get("max_entry_drift", 0.0)), no_entry_after_server_minute=int(s.get("no_entry_after_server_minute", 0)),
                                       flatten_server_minute=int(s.get("flatten_server_minute", 0)), time_stop_bars=int(s.get("time_stop_bars", 0)), time_stop_min_mfe_r=float(s.get("time_stop_min_mfe_r", 1.0)),
                                       max_hold_bars=int(s.get("max_hold_bars", 0)), bar_minutes=int(s.get("bar_minutes", 0)), session_hours=str(s.get("session_hours", "standard")), variant=str(s.get("variant", "standard")),
                                       level_in_way_block=bool(s.get("level_in_way_block", False)), owner_levels_block=bool(s.get("owner_levels_block", False)),
                                       owner_levels_near_r=float(s.get("owner_levels_near_r", 0.0)), strong_candle_atr=float(s.get("strong_candle_atr", 0.0)), weak_volume_bounce=bool(s.get("weak_volume_bounce", False)),
                                       adaptive_tp_sr=bool(s.get("adaptive_tp_sr", False)), sr_buffer_atr=float(s.get("sr_buffer_atr", 0.10)),
                                       min_reward_r=float(s.get("min_reward_r", 1.50)), max_reward_r=float(s.get("max_reward_r", 2.00)),
                                       stop_max_atr=float(s.get("stop_max_atr", 0.0)),
                                       stop_min_usd=float(s.get("stop_min_usd", 0.0)),
                                       take_profit_max_usd=float(s.get("take_profit_max_usd", 0.0)))
        if strategies[name].variant not in ("standard", "trailing_breakout", "no_min_atr_stop", "simple_breakout", "no_small_checks", "no_min_atr_stop_no_min_rr"):
            raise DemoConfigError(f"strategy {name}: variant must be standard, trailing_breakout, no_min_atr_stop, simple_breakout, no_small_checks or no_min_atr_stop_no_min_rr")
        if strategies[name].session_hours not in ("standard", "long"):
            raise DemoConfigError(f"strategy {name}: session_hours must be standard or long")
        if strategies[name].require_news_class not in ("VALID", "NOT_BLACKOUT", "ANY"):
            raise DemoConfigError(f"strategy {name}: require_news_class must be VALID, NOT_BLACKOUT or ANY")
        for banned in ("virtual_equity", "max_real_risk_pct", "explicit_risk_exception", "lots", "lot"):
            if banned in s:
                raise DemoConfigError(f"strategy {name}: '{banned}' is not allowed; every demo order uses the single fixed lot in [sizing]")
    if len({s.magic for s in strategies.values()}) != len(strategies):
        raise DemoConfigError("each strategy needs a unique magic number")
    return DemoConfig(raw=raw, path=p, account_number=int(acct["number"]), account_server=str(acct["server"]), allowed_servers=servers, terminal_path=str(acct["terminal_path"]),
                      risk=risk, protection=prot, strategies=strategies, sizing=sizing)


def check_approval(cfg: DemoConfig, approval_path: str | Path = DEFAULT_APPROVAL) -> tuple[bool, str]:
    """(ok, reason). The approval file is written by the owner by hand; this code never creates it."""
    f = Path(approval_path)
    if not f.exists():
        return False, "no written approval: config/DEMO_APPROVAL.txt does not exist"
    text = f.read_text(encoding="utf-8", errors="ignore")
    h = config_hash(cfg.path)
    need = [f"CONFIG SHA256: {h}", f"ACCOUNT: {cfg.account_number}", "I APPROVE DEMO ORDER TRADING", "NO LIVE TRADING"]
    missing = [n for n in need if n.upper() not in text.upper()]
    if missing:
        return False, "approval file does not match the current configuration (missing: " + "; ".join(m.split(":")[0] for m in missing) + "); editing the config invalidates the approval"
    return True, "approved"


def verify_account(mt5, cfg: DemoConfig) -> tuple[bool, str]:
    """Hard block: only the approved DEMO account on an approved server. Called at startup and before EVERY order."""
    a = mt5.account_info()
    if a is None:
        return False, "no account information from the terminal"
    if a.trade_mode != mt5.ACCOUNT_TRADE_MODE_DEMO:
        return False, f"BLOCKED: account ...{str(a.login)[-3:]} is NOT a demo account (trade_mode={a.trade_mode})"
    if int(a.login) != cfg.account_number:
        return False, f"BLOCKED: logged in to account ...{str(a.login)[-3:]}, approved demo account is ...{str(cfg.account_number)[-3:]}"
    if a.server not in cfg.allowed_servers:
        return False, f"BLOCKED: server '{a.server}' is not an approved demo server"
    ti = mt5.terminal_info()
    if ti is None or not ti.connected:
        return False, "terminal is not connected to the broker"
    if not ti.trade_allowed:
        return False, "algo trading is OFF in the terminal"
    return True, "demo account verified"
