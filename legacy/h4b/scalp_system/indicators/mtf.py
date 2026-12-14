"""Multi-timeframe alignment without look-ahead: a higher-TF value becomes visible only once that HTF candle has CLOSED."""
import numpy as np
import pandas as pd
from scalp_system.data.validate import TFMIN
from scalp_system.indicators import library as ind


def align_htf(base_times, htf: pd.DataFrame, htf_tf: str, base_tf: str, values: dict) -> dict:
    """values: name -> array computed on htf rows. Returns name -> array on base bars, using only HTF candles closed by the
    time each base candle closes."""
    hk = pd.DataFrame({"k": htf["time"] + pd.Timedelta(minutes=TFMIN[htf_tf]), **values}).sort_values("k")
    bk = pd.DataFrame({"k": pd.DatetimeIndex(base_times) + pd.Timedelta(minutes=TFMIN[base_tf])})
    m = pd.merge_asof(bk, hk, on="k", direction="backward")
    return {n: m[n].to_numpy() for n in values}


def trend_bias(htf: pd.DataFrame, fast=50, slow=200) -> np.ndarray:
    """+1 up (EMA fast>slow and close>slow), -1 down, 0 mixed - computed on each HTF candle."""
    c = htf["close"].to_numpy(float); ef, es = ind.ema(c, fast), ind.ema(c, slow)
    return np.where((ef > es) & (c > es), 1.0, np.where((ef < es) & (c < es), -1.0, 0.0))
