"""Central configuration. Secrets come from environment variables only."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

try:
    from dotenv import load_dotenv
except Exception:  # pragma: no cover
    load_dotenv = None

ROOT = Path(__file__).resolve().parents[1]
if load_dotenv:
    load_dotenv(ROOT / ".env")

IST_NAME = "Asia/Kolkata"


def _f(name: str, default: float) -> float:
    v = os.getenv(name)
    return float(v) if v not in (None, "") else default


@dataclass
class RiskConfig:
    """Conservative, configurable defaults. Never auto-increased after losses."""
    account_equity_for_sizing: float = 10_000.0   # paper equity (USD)
    risk_per_trade_pct: float = 0.5               # % of equity risked per trade
    max_daily_loss_pct: float = 2.0
    max_consecutive_losses: int = 4               # pause trading for the day
    max_open_positions: int = 1
    max_total_risk_pct: float = 1.0               # sum of open risk
    max_spread_points: float = 80.0               # points (0.01) => $0.80
    max_spread_atr_frac: float = 0.15             # spread must be < 15% of ATR
    min_rr_tp1: float = 1.0
    min_rr_final: float = 1.5
    abnormal_range_atr_mult: float = 3.0          # pause after bar range > 3x ATR
    pause_minutes_after_abnormal: int = 30
    signal_cooldown_minutes: int = 60


@dataclass
class CostConfig:
    """Backtest cost assumptions (price units, USD per oz)."""
    spread: float = 0.55          # observed live ~55 points; replaced by bar spread when available
    slippage: float = 0.10        # per side
    commission_per_lot_rt: float = 0.0   # XM Standard/Micro: spread-only


@dataclass
class TelegramConfig:
    token: str = field(default_factory=lambda: os.getenv("TELEGRAM_BOT_TOKEN", ""))
    chat_id: str = field(default_factory=lambda: os.getenv("TELEGRAM_CHAT_ID", ""))

    @property
    def enabled(self) -> bool:
        return bool(self.token and self.chat_id)


@dataclass
class MT5Config:
    login: int | None = field(default_factory=lambda: int(os.getenv("MT5_LOGIN")) if os.getenv("MT5_LOGIN") else None)
    password: str = field(default_factory=lambda: os.getenv("MT5_PASSWORD", ""))
    server: str = field(default_factory=lambda: os.getenv("MT5_SERVER", "XMGlobal-MT5 9"))
    path: str = field(default_factory=lambda: os.getenv("MT5_TERMINAL_PATH", ""))
    symbol: str = field(default_factory=lambda: os.getenv("SYMBOL", ""))
    expected_server: str = "XMGlobal-MT5 9"


@dataclass
class Settings:
    mode: str = field(default_factory=lambda: os.getenv("TRADING_MODE", "paper").lower())
    risk: RiskConfig = field(default_factory=RiskConfig)
    cost: CostConfig = field(default_factory=CostConfig)
    telegram: TelegramConfig = field(default_factory=TelegramConfig)
    mt5: MT5Config = field(default_factory=MT5Config)
    data_dir: Path = ROOT / "datastore"
    runtime_dir: Path = ROOT / "runtime"
    db_path: Path = ROOT / "runtime" / "signals.sqlite"
    chart_dir: Path = ROOT / "runtime" / "charts"
    ledger_path: Path = ROOT / "reports" / "experiments" / "ledger.jsonl"
    live_enabled_flag: bool = field(default_factory=lambda: os.getenv("LIVE_TRADING_ENABLED", "false").lower() == "true")
    live_confirm: str = field(default_factory=lambda: os.getenv("LIVE_TRADING_CONFIRM", ""))

    LIVE_CONFIRM_PHRASE = "I-ACCEPT-REAL-MONEY-RISK"

    def live_allowed(self) -> bool:
        """Live orders need mode=live AND flag AND exact confirmation phrase.
        (The execution module is additionally NOT implemented for placing orders
        until the strategy passes paper validation - see execution/mt5_execution.py.)"""
        return self.mode == "live" and self.live_enabled_flag and self.live_confirm == self.LIVE_CONFIRM_PHRASE


def load_settings() -> Settings:
    s = Settings()
    if s.mode not in ("research", "paper", "live"):
        raise ValueError(f"Invalid TRADING_MODE {s.mode!r}")
    return s
