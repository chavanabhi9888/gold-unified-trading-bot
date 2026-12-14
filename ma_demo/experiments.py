"""MA_M1 position limit (OFF by default) and entry diagnostics (recorded only). Pure functions.

The trailing and initial-stop experiments of 4 Dec 2026 failed the history replay and were removed from the bot (reports/ma_v2/REPLAY.md; git history keeps them).

[position_limits]  mode = "baseline" | "limited"
All dollar amounts are price units (1.00 = about 1 USD at 0.01 lot)."""
from __future__ import annotations

import pandas as pd

from . import sr

LIMITS = dict(mode="baseline", max_open_positions=1, max_open_risk_usd=7.0, same_side_stacking=False)
TOL = 1e-9


def limit_params(raw: dict) -> dict:
    given = raw.get("position_limits")
    if not isinstance(given, dict) or "mode" not in given:
        raise ValueError("a [position_limits] table with a mode is required")           # a mistyped section name must never mean "no limit"
    out = dict(LIMITS)
    out.update(given)
    unknown = set(out) - set(LIMITS)
    if unknown:
        raise ValueError(f"unknown setting(s): {sorted(unknown)}")
    if out["mode"] not in ("baseline", "limited"):
        raise ValueError(f"mode must be baseline or limited, not {out['mode']!r}")
    count, cap = out["max_open_positions"], out["max_open_risk_usd"]
    if not isinstance(count, int) or isinstance(count, bool) or count < 1:
        raise ValueError(f"max_open_positions must be a whole number of 1 or more, not {count!r}")
    if not isinstance(cap, (int, float)) or isinstance(cap, bool) or not cap > 0:
        raise ValueError(f"max_open_risk_usd must be a number above 0, not {cap!r}")
    if not isinstance(out["same_side_stacking"], bool):
        raise ValueError(f"same_side_stacking must be true or false, not {out['same_side_stacking']!r}")
    return out


def open_risk_usd(trades: list) -> float:
    """Money still at risk to the current stops of the open trades (a stop at or beyond the entry risks nothing)."""
    total = 0.0
    for t in trades:
        stop = t["sl_current"] or t["sl_initial"]
        distance = max(t["direction"] * (t["open_price"] - stop), 0.0)
        total += distance * (t.get("usd_per_price_unit") or 100.0) * t["lots"]
    return total


def limit_reason(p: dict, open_m1: list, direction: int, new_risk_usd: float) -> str:
    """'' = a new MA_M1 trade is allowed. mode "baseline" never refuses here (the earlier rules stay in tick.py)."""
    if p["mode"] == "baseline":
        return ""
    if len(open_m1) >= p["max_open_positions"]:
        return f"{len(open_m1)} MA_M1 position(s) already open (limit {p['max_open_positions']})"
    if not p["same_side_stacking"] and any(t["direction"] == direction for t in open_m1):
        return "same-side stacking is off"
    total = open_risk_usd(open_m1) + new_risk_usd
    if total > p["max_open_risk_usd"] + TOL:
        return f"open risk would be ${total:.2f} (cap ${p['max_open_risk_usd']:.2f})"
    return ""


# ------------------------------------------------------------------ diagnostics (recorded only, never a filter)
def session_name(server_hour: int) -> str:
    """By broker server hour (Europe/Athens): Asia before 10:00, London 10:00-15:59, New York after."""
    return "Asia" if server_hour < 10 else "London" if server_hour < 16 else "New York"


def entry_diagnostics(m1: pd.DataFrame, i: int, m5: pd.DataFrame, side: int) -> dict:
    """Facts at the signal candle i, from candles closed by then."""
    x = m1.iloc[: i + 1].tail(500)
    close = x.close.astype(float)
    last = x.iloc[-1]
    span = float(last.high - last.low)
    closed_at = pd.Timestamp(last.time) + pd.Timedelta(minutes=1)
    five = m5[m5.time + pd.Timedelta(minutes=5) <= closed_at].set_index("time").close.astype(float)
    ema = lambda s, n: float(s.ewm(span=n, adjust=False).mean().iat[-1])

    def higher(minutes):
        c = five.resample(f"{minutes}min").last().dropna()
        return c[c.index + pd.Timedelta(minutes=minutes) <= closed_at]

    q, h = higher(15), higher(60)
    return dict(atr=round(float(sr.m1_atr(x).iat[-1]), 3), ema_distance=round(ema(close, 9) - ema(close, 21), 3), body_range=round(abs(float(last.close - last.open)) / span, 3) if span > 0 else 0.0,
                candle_spread=round(float(last.spread), 3) if "spread" in x else None, direction=int(side), session=session_name(closed_at.hour),
                trend_15m=None if len(q) < 50 else bool(side * (ema(q, 9) - ema(q, 21)) > 0), trend_1h=None if len(h) < 50 else bool(side * (float(h.iat[-1]) - ema(h, 50)) > 0))
