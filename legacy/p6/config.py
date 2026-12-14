"""
All settings for the XAUUSD liquidity-sweep bot.
Edit this file only - the other files read from here.
"""

import os


def _load_dotenv():
    """KEY=VALUE lines from a local .env or the main project's .env (sibling folder, git-ignored); real environment variables win."""
    here = os.path.dirname(os.path.abspath(__file__))
    for path in (os.path.join(here, ".env"), os.path.join(here, "..", "scalping project", ".env")):
        try:
            for line in open(path, encoding="utf-8"):
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip())
        except OSError:
            pass


_load_dotenv()


def _env(name, default=None):
    v = os.environ.get(name, "")
    return v if v != "" else default


# ---------------- MT5 ----------------
# Leave SYMBOL = None to auto-detect XM's gold symbol (e.g. "GOLD", "XAUUSD", "GOLDm#").
# If auto-detect picks the wrong one, put the exact name from your MT5 Market Watch here.
SYMBOL = None

# Optional: only needed if the MT5 terminal is NOT already open and logged in.
MT5_LOGIN = None          # e.g. 12345678
MT5_PASSWORD = None       # keep this file private if you fill it in
MT5_SERVER = None         # e.g. "XMGlobal-MT5 5"
MT5_PATH = None           # e.g. r"C:\Program Files\XM Global MT5\terminal64.exe"

# ---------------- Timeframes ----------------
ENTRY_TF = "M15"          # candle on which the confirmation / entry is taken
# Support/resistance is searched on these, lowest first. If no setup is found on the
# first one, the next is checked, and so on.
SR_TIMEFRAMES = ["M15", "H1", "H4", "D1"]

# ---------------- Support / Resistance ----------------
SWING_BARS = 2            # a swing high/low needs 2 lower/higher candles on each side
MIN_TOUCHES = 2           # a level counts only after price has reacted at it this many times
LEVEL_MAX_AGE = 300       # ignore levels older than this many candles of their own timeframe
ZONE_ATR = 0.3            # zone half-width = this x ATR of the level's timeframe ...
ZONE_MIN = 0.3            # ... but never smaller than this ($)
ZONE_MAX = 3.0            # ... and never bigger than this ($)
IMPULSE_ATR = 2.0         # a candle this many x ATR big is an "impulse" candle: its low (red)
                          # or high (green) becomes a level straight away
BLOCK_ENTRY_TFS = []   # SIGNALS-ONLY VARIANT 2026-11-23: rule removed (was ["H1"]); H1 levels may now signal
                                  # for take-profit targets and everything else. [] = allow every timeframe (version P4).
ROLE_BY_BREAK = True      # a level keeps its role (support/resistance) until a CONFIRMED break; then it flips
BREAK_CLOSES = 2          # confirmed break = this many consecutive M15 closes beyond the zone
SIGNAL_COOLDOWN = 12     # candles to wait before the same level can signal again

# ---------------- Volume confirmation ----------------
VOL_WINDOW = 20           # average tick volume of the last 20 candles
VOL_MULT = 1.2            # STRONG / HIGH volume = at least this x the average
                          # (needed for a support bounce, and on the candle that breaks a level)
VOL_WEAK = 1.0            # WEAK volume = below this x the average (needed to sell at resistance)

# ---------------- Chart patterns (patterns.py) ----------------
# Implemented chart patterns: triple bottom, head & shoulders (+ inverse), ascending and symmetrical triangle, rectangle, flags.
# Rules follow the Fidelity "Identifying Chart Patterns" guide (formation + measured-move targets).
# The guide gives no numeric thresholds, so the numbers below are FIXED defaults chosen up front
# (NOT tuned on the backtest). Sizes are in ATR(14) of the entry timeframe so they scale with volatility.
PATTERNS_ENABLED = True          # chart patterns (see the list above and PATTERNS_ACTIVE)
CANDLE_PATTERNS_ENABLED = True   # engulfing, hammer / shooting star, morning star AT a support / resistance
# Which patterns may trade ("ALL" = every implemented pattern; used by the research versions P1-P3).
# Removed on request: falling wedge, rising wedge, descending triangle, triple top, evening star, double top (M), double bottom (W).
PATTERNS_ACTIVE = ["BULL_FLAG", "BEAR_FLAG", "TRIPLE_BOTTOM"]
CANDLE_ACTIVE = ["HAMMER"]
PATTERN_SWING_BARS = 3           # pattern swings: a high/low with 3 lower/higher candles each side
PATTERN_TOL_ATR = 0.5            # "roughly equal" highs/lows and line touches: within 0.5 ATR
PATTERN_BREAK_ATR = 0.75         # a breakout close must be 0.75 ATR beyond the line (more than the touch tolerance)
PATTERN_NECK_STOP_ATR = 1.5      # W / M stops: 1.5 ATR beyond the broken neckline (the flipped level), never beyond the extreme
PATTERN_MIN_H_ATR = 1.5          # a pattern must be at least 1.5 ATR tall
PATTERN_MAX_BARS = 100           # a pattern must form within 100 candles
PATTERN_WAIT = 30                # the breakout must come within 30 candles after the pattern completes
PATTERN_COOLDOWN = 20            # candles before the same pattern + direction can signal again
PATTERN_HEAD_ATR = 0.75          # head must stand out from the shoulders by 0.75 ATR
PATTERN_SHOULDER_ATR = 1.0       # shoulders within 1 ATR of each other
PATTERN_FLAT_ATR = 0.75          # a trend line moving less than 0.75 ATR over the pattern counts as flat
PATTERN_POLE_ATR = 3.0           # flag pole at least 3 ATR
PATTERN_POLE_BARS = 20           # ... made within 20 candles
PATTERN_MAX_SL_ATR = 6.0         # pattern stops can be wider than $15, but never more than 6 ATR
PATTERN_CAP_TARGET = True        # also cap pattern targets at MAX_TARGET_R (same as the S/R setups)
CANDLE_SMALL_BODY = 0.35         # "small body" = body <= 35% of the candle range
CANDLE_LONG_WICK = 0.55          # "long wick" = wick >= 55% of the candle range

# ---------------- Higher-timeframe (daily) trend agreement - version P6 ----------------
# Research result: trading only WITH the daily trend improved net R and profit factor in both test periods.
HTF_FILTER = True         # every trade must agree with the last CLOSED daily candle vs its EMA: BUY above, SELL below
HTF_TF = "D1"
HTF_EMA = 200

# ---------------- Strong-close confirmation - used by version P9b (P6 = 0 = off) ----------------
MIN_CLOSE_POS = 0        # signal candle must close in the favourable half of its range (BUY: upper, SELL: lower); 0 = off

# ---------------- H1 trend filter ----------------
# Version B = True (default), version A = False (see versions.py).
TREND_FILTER = True       # False = trade both directions
TREND_TF = "H1"           # last CLOSED candle of this timeframe vs its EMA
TREND_EMA = 200           # above EMA -> BUY setups only, below EMA -> SELL setups only

# ---------------- Risk ----------------
# TP = the NEXT opposite support/resistance level (not a fixed ratio).
MIN_RR = 1.5              # skip the trade if that level is closer than 1.5 x the stop distance
RISK_REWARD = 2.0         # fallback TP ratio if no next level exists (also used by test_trade.py)
SL_BUFFER = 0.5           # $ added beyond the support/resistance zone (or signal candle) for the SL
MIN_SL = 1.5              # skip signals whose SL distance is smaller than this ($)
MAX_SL = 15.0             # skip signals whose SL distance is bigger than this ($)
# Research-derived rules (see versions.py: B2 = ATR stop filter, B3 = B2 + target cap). 0 = off.
ATR_PERIOD = 14
MIN_SL_ATR = 0   # SIGNALS-ONLY VARIANT 2026-11-23: rule removed (was 1.5; 0 = off)
MAX_TARGET_R = 3.0        # DEFAULT = version B3. cap TP at this many R when the next level is further away (0 = no cap)
DEFAULT_SPREAD = 0.30     # $ - used only if MT5 can't report the spread

# ---------------- Backtest ----------------
BACKTEST_BARS = 8000      # number of ENTRY_TF candles to test (~3 months on M15)

# ---------------- Telegram ----------------
TELEGRAM_BOT_TOKEN = _env("TELEGRAM_BOT_TOKEN", "PUT_YOUR_BOT_TOKEN_HERE")   # from .env
TELEGRAM_CHAT_ID = _env("TELEGRAM_CHAT_ID", "PUT_YOUR_CHAT_ID_HERE")   # from .env

# ---------------- Live loop ----------------
CHECK_EVERY_SECONDS = 20

# ---------------- Auto trading (auto_trader.py) ----------------
AUTO_TRADE = False   # SIGNALS-ONLY VARIANT 2026-11-23: NO orders are placed; Telegram messages only
DEMO_ONLY = True          # True = refuses to trade unless MT5 is logged in to a DEMO account.
RISK_PERCENT = 1.0        # % of balance lost if SL is hit (lot size is calculated from this)
MAX_OPEN_TRADES = 999   # SIGNALS-ONLY VARIANT 2026-11-23: one-trade-at-a-time removed (was 1)
MAX_TRADES_PER_DAY = 999   # SIGNALS-ONLY VARIANT 2026-11-23: 3-per-day cap removed (was 3)
MAX_DAILY_LOSS_PERCENT = 3.0   # stop opening new trades today after losing this % of balance
MAX_SLIPPAGE = 2.0        # $ - skip the trade if price moved more than this from the signal
MAGIC_NUMBER = 240601     # tag so the bot only manages its own trades
