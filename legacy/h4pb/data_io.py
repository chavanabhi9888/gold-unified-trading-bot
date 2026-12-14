"""Data loading, HTF alignment (no look-ahead) and validation. Read-only on the scanner's raw files."""
import os
import numpy as np
import pandas as pd

RAW = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "gold_edge_scanner", "data", "raw"))
TFMIN = {"M5": 5, "M15": 15, "M30": 30, "H1": 60, "H4": 240, "D1": 1440}


def load(tf):
    d = pd.read_csv(os.path.join(RAW, f"{tf}.csv.gz"), parse_dates=["time"])
    return d.sort_values("time").reset_index(drop=True)


def align_htf(base, htf, htf_tf, base_tf, values):
    """values: dict name->array computed on htf bars. Returns dict name->array on base bars, using only
    HTF bars that are fully CLOSED by the time the base bar closes (merge_asof on close times)."""
    hk = pd.DataFrame({"k": htf["time"] + pd.Timedelta(minutes=TFMIN[htf_tf]), **values}).sort_values("k")
    bk = pd.DataFrame({"k": base["time"] + pd.Timedelta(minutes=TFMIN[base_tf])})
    m = pd.merge_asof(bk, hk, on="k", direction="backward")
    return {n: m[n].to_numpy() for n in values}


def validate(tf):
    d = load(tf)
    r = {"tf": tf, "rows": len(d), "first": str(d.time.iloc[0]), "last": str(d.time.iloc[-1])}
    r["duplicates"] = int(d.time.duplicated().sum())
    r["unsorted"] = int((d.time.diff() < pd.Timedelta(0)).sum())
    bad = (d.high < d[["open", "close", "low"]].max(axis=1)) | (d.low > d[["open", "close", "high"]].min(axis=1))
    r["ohlc_violations"] = int(bad.sum())
    r["nonpositive"] = int((d[["open", "high", "low", "close"]] <= 0).any(axis=1).sum())
    gap = d.time.diff().dropna()
    step = pd.Timedelta(minutes=TFMIN[tf])
    r["gaps_gt_step_within_week"] = int(((gap > step) & (gap < pd.Timedelta(hours=60))).sum())
    r["weekend_gaps"] = int((gap >= pd.Timedelta(hours=60)).sum())
    ret = np.log(d.close).diff().abs()
    r["spikes_gt_8sigma"] = int((ret > 8 * ret.rolling(500, min_periods=50).median().shift(1) * 1.4826 * 1.0 + 1e-12).sum())
    r["max_abs_return_pct"] = float(ret.max() * 100)
    sp = d["spread"] * 0.01
    r["spread_zero_pct"] = float((d["spread"] == 0).mean() * 100)
    by = sp[d.spread > 0].groupby(d.time.dt.year).median()
    r["median_spread_by_year"] = {int(k): round(float(v), 2) for k, v in by.items()}
    r["zero_volume_pct"] = float((d.tick_volume == 0).mean() * 100)
    return r
