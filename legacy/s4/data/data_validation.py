"""OHLC / timestamp / gap validation."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from data.mt5_connector import TF_MINUTES


@dataclass
class ValidationReport:
    tf: str
    n: int
    start: str
    end: str
    duplicates: int
    non_monotonic: int
    ohlc_violations: int
    nonpositive_prices: int
    zero_range_bars: int
    nan_rows: int
    extreme_bars: int            # |close-open| > 8 * rolling median range
    gaps_intraweek: int          # missing bars inside an open trading week (> 1 bar)
    gap_hours_total: float
    largest_gap_hours: float
    median_spread_points: float
    notes: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not (self.duplicates or self.non_monotonic or self.ohlc_violations or self.nonpositive_prices or self.nan_rows)

    def dict(self):
        return self.__dict__.copy()


def validate_ohlc(df: pd.DataFrame, tf: str) -> ValidationReport:
    d = df.copy()
    t = pd.DatetimeIndex(d["time"])
    dup = int(t.duplicated().sum())
    nonmono = int((np.diff(t.asi8) <= 0).sum())
    o, h, l, c = (d[k].to_numpy() for k in ("open", "high", "low", "close"))
    viol = int(((h < np.maximum(o, c) - 1e-9) | (l > np.minimum(o, c) + 1e-9) | (h < l)).sum())
    nonpos = int(((d[["open", "high", "low", "close"]] <= 0).any(axis=1)).sum())
    zero = int(((h - l) == 0).sum())
    nan = int(d[["open", "high", "low", "close"]].isna().any(axis=1).sum())
    rng = pd.Series(h - l)
    med = rng.rolling(500, min_periods=50).median()
    extreme = int((rng > 12 * med).sum())

    step = pd.Timedelta(minutes=TF_MINUTES[tf])
    dt = pd.Series(t[1:] - t[:-1])
    # A weekend gap is >= ~ 40h on gold. Anything between 1 bar and 40h is an intraweek gap
    # (daily maintenance break for XM is typically 1h; holidays make bigger ones).
    gaps = dt[(dt > step) & (dt < pd.Timedelta(hours=40))]
    # Exclude the standard 1-hour daily break for sub-day TFs
    if tf not in ("D1", "W1"):
        gaps_real = gaps[gaps > max(step, pd.Timedelta(hours=1, minutes=1))]
    else:
        gaps_real = gaps[gaps > pd.Timedelta(days=3, hours=1)]
    sp = d["spread"].replace(0, np.nan).median() if "spread" in d else np.nan
    notes = []
    if zero:
        notes.append(f"{zero} zero-range bars (flat/illiquid)")
    return ValidationReport(
        tf=tf, n=len(d), start=str(t[0]), end=str(t[-1]), duplicates=dup, non_monotonic=nonmono,
        ohlc_violations=viol, nonpositive_prices=nonpos, zero_range_bars=zero, nan_rows=nan,
        extreme_bars=extreme, gaps_intraweek=int(len(gaps_real)),
        gap_hours_total=float(gaps_real.sum().total_seconds() / 3600) if len(gaps_real) else 0.0,
        largest_gap_hours=float(gaps_real.max().total_seconds() / 3600) if len(gaps_real) else 0.0,
        median_spread_points=float(sp) if sp == sp else float("nan"), notes=notes)


def clean(df: pd.DataFrame) -> pd.DataFrame:
    """Drop duplicates / non-positive / invalid-OHLC rows, sort chronologically."""
    d = df.drop_duplicates(subset="time").sort_values("time")
    m = (d[["open", "high", "low", "close"]] > 0).all(axis=1)
    m &= d["high"] >= d[["open", "close", "low"]].max(axis=1) - 1e-9
    m &= d["low"] <= d[["open", "close", "high"]].min(axis=1) + 1e-9
    return d[m].reset_index(drop=True)


def verify_server_tz_rule(h1: pd.DataFrame) -> pd.DataFrame:
    """For each week, return the server hour-of-day of the first H1 bar after the weekend.

    Under "server = New York + 7h" the weekly open is 17:00 NY = Mon 00:00 server in *every*
    week (hour 0 on Monday, or Sunday 23:00-24:00 pre-rollover prints). Under EU-DST-style
    rules the open hour shifts to 23:00 in the weeks where US/EU DST dates disagree.
    """
    d = h1.copy()
    gap = d["time"].diff() > pd.Timedelta(hours=40)
    wk = d[gap | (d.index == d.index[0])]
    out = pd.DataFrame({"first_bar_server": wk["time_server"].values})
    out["hour"] = out["first_bar_server"].dt.hour
    out["dow"] = out["first_bar_server"].dt.dayofweek
    return out
