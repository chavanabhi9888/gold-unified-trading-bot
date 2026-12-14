"""Candle validation + cleaning. Reports every defect; cleaning is explicit and counted (nothing is silently fixed)."""
import numpy as np
import pandas as pd

TFMIN = {"M1": 1, "M5": 5, "M15": 15, "M30": 30, "H1": 60, "H4": 240, "D1": 1440}
COLS = ["time", "open", "high", "low", "close", "tick_volume", "spread"]


def validate(df: pd.DataFrame, tf: str, server_tz: str = "Europe/Athens") -> dict:
    r: dict = {"tf": tf, "rows": int(len(df)), "first": str(df.time.iloc[0]), "last": str(df.time.iloc[-1])}
    r["duplicate_timestamps"] = int(df.time.duplicated().sum())
    r["unsorted"] = int((df.time.diff() < pd.Timedelta(0)).sum())
    bad = (df.high < df[["open", "close", "low"]].max(axis=1)) | (df.low > df[["open", "close", "high"]].min(axis=1))
    r["ohlc_violations"] = int(bad.sum())
    r["non_positive_prices"] = int((df[["open", "high", "low", "close"]] <= 0).any(axis=1).sum())
    step = pd.Timedelta(minutes=TFMIN[tf])
    gap = df.time.diff().dropna()
    brk = pd.Timedelta(hours=4)                         # > 4h = daily break / weekend / holiday, not "missing candles"
    inweek = (gap > step) & (gap <= brk)
    r["missing_candles_inside_trading_week"] = int(((gap[inweek] / step) - 1).sum())
    r["gaps_inside_trading_week"] = int(inweek.sum())
    r["missing_pct_of_expected"] = round(100 * r["missing_candles_inside_trading_week"] / max(1, r["rows"] + r["missing_candles_inside_trading_week"]), 2)
    r["breaks_over_4h"] = int((gap > brk).sum())
    r["largest_gap_hours"] = float(gap.max() / pd.Timedelta(hours=1))
    if "spread" in df:
        sp = df["spread"] * 0.01
        r["spread_zero_pct"] = round(float((df["spread"] == 0).mean() * 100), 2)
        r["median_spread_usd"] = round(float(sp[df["spread"] > 0].median()), 3) if (df["spread"] > 0).any() else None
    r["zero_tick_volume_pct"] = round(float((df.tick_volume == 0).mean() * 100), 3)
    ret = np.log(df.close).diff().abs()
    r["max_abs_return_pct"] = round(float(ret.max() * 100), 2)
    # timezone sanity: the weekday daily maintenance break should sit at the same server hour every day
    hrs = df.time.dt.hour.value_counts(normalize=True).sort_index()
    r["least_active_server_hour"] = int(hrs.idxmin())
    r["server_tz_declared"] = server_tz
    return r


def clean(df: pd.DataFrame):
    """Returns (clean_df, counts_removed)."""
    n0 = len(df)
    d = df.sort_values("time").drop_duplicates("time", keep="last")
    n_dup = n0 - len(d)
    bad = (d.high < d[["open", "close", "low"]].max(axis=1)) | (d.low > d[["open", "close", "high"]].min(axis=1)) | (d[["open", "high", "low", "close"]] <= 0).any(axis=1)
    d = d[~bad]
    return d.reset_index(drop=True), {"duplicates_removed": int(n_dup), "ohlc_or_price_defects_removed": int(bad.sum())}
