"""Typed configuration (Pydantic) loaded from YAML. No magic numbers elsewhere."""
import os
from typing import Dict, List, Optional
import yaml
from pydantic import BaseModel

ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", ".."))        # project root (scalping project)


class Instrument(BaseModel):
    symbol: str; broker_symbol: str; point: float; contract_size: float; min_lot: float; lot_step: float; server_tz: str


class Data(BaseModel):
    raw_dir: str; store_dir: str; db_url: str; entry_tf: str; htf_tf: str; intrabar_tf: Optional[str] = None


class Session(BaseModel):
    tz: str; start: str; end: str


class Costs(BaseModel):
    spread_mode: str = "bar"                 # bar = recorded per-candle spread (zeros forward-filled, causal) | floor = max(recorded, spread_floor)
    spread_floor: float = 0.0
    slippage_entry: float; slippage_sl: float
    commission_per_lot_round_turn: float = 0.0
    swap_per_lot_night: float = 0.0          # not modelled: positions are forced flat before rollover
    slippage_bp: float = 0.0                 # extra slippage as basis points of price, charged at entry AND at the stop (indices)
    commission_bp_round_turn: float = 0.0    # commission as basis points of price, round turn (stress test for indices)


class Rollover(BaseModel):
    enabled: bool = True
    flatten_buffer_minutes: int = 5          # force-close at the close of the candle ending this many minutes before the break
    block_entries_minutes: int = 30          # no new entries in the last N minutes before the break
    break_gap_minutes: int = 55              # a gap this long between candles (daily break, weekend) also counts as a break
    server_time: str = "00:00"               # daily rollover on the broker server clock


class StrategyCfg(BaseModel):
    name: str; atr_period: int; swing_k: int; rolling_liquidity_bars: int; levels: List[str]; mss_window: int
    entry_model: str; fvg_min_atr: float; fvg_expiry_bars: int; sl_buffer_atr: float; min_sl_atr: float; max_sl_atr: float
    htf_bias: str; vol_ma: int; vol_spike: float


class Mode(BaseModel):
    targets: List[List[float]] = []            # [[R multiple, fraction of position], ...]
    mid_band: bool = False                     # single target at the signal's own price target (e.g. Bollinger middle band)
    breakeven_after_tp1: bool = False
    trail_after_tp1: bool = False


class TradeMgmt(BaseModel):
    time_stop_bars: int; max_hold_bars: int; trail_atr: float; modes: Dict[str, Mode]


class Risk(BaseModel):
    risk_pct: float; initial_equity: float; compound: bool; max_open_positions: int


class Backtest(BaseModel):
    start: str; end: Optional[str] = None; oos_start: str; intrabar_resolution: bool; monte_carlo_runs: int; out_dir: str
    lockbox_start: Optional[str] = None      # candles at/after this time are NEVER returned by the dev loaders


class Settings(BaseModel):
    instrument: Instrument; data: Data; sessions: Dict[str, Session]; trade_windows: List[str]; costs: Costs; rollover: Rollover = Rollover()
    strategy: StrategyCfg; trade_mgmt: TradeMgmt; risk: Risk; backtest: Backtest


def _merge(base: dict, over: dict) -> dict:
    out = dict(base)
    for k, v in over.items():
        out[k] = _merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def load_settings(path: Optional[str] = None) -> Settings:
    """Loads default.yaml, or the file in `path` / env SCALP_CONFIG. A file may say `extends: default.yaml` and override only some keys."""
    default = os.path.join(os.path.dirname(__file__), "default.yaml")
    path = path or os.environ.get("SCALP_CONFIG") or default
    if not os.path.isabs(path) and not os.path.exists(path):
        path = os.path.join(ROOT, path)
    with open(path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    parent = cfg.pop("extends", None)
    if parent:
        base_path = parent if os.path.isabs(parent) else os.path.join(os.path.dirname(path), parent)
        with open(base_path, encoding="utf-8") as f:
            cfg = _merge(yaml.safe_load(f), cfg)
    return Settings(**cfg)


def abspath(p: str) -> str:
    return p if os.path.isabs(p) else os.path.normpath(os.path.join(ROOT, p))
