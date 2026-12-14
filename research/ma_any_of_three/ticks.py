"""PLAN.md, data set 2. Reuses research/ma_tick_test/run.py (live exit with quick exit)."""
import importlib.util
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("tick_test", ROOT / "research" / "ma_tick_test" / "run.py")
T = importlib.util.module_from_spec(spec)
spec.loader.exec_module(T)
OUT = ROOT / "reports" / "ma_any_of_three"


def adx(x, n=14):
    up, down = x.high.diff(), -x.low.diff()
    plus = up.where((up > down) & (up > 0), 0.0)
    minus = down.where((down > up) & (down > 0), 0.0)
    tr = pd.concat([x.high - x.low, (x.high - x.close.shift()).abs(), (x.low - x.close.shift()).abs()], axis=1).max(axis=1)
    sm = lambda s: s.ewm(alpha=1 / n, adjust=False).mean()
    a = sm(tr)
    p, m = sm(plus) / a, sm(minus) / a
    return sm((100 * (p - m).abs() / (p + m)).fillna(0.0))


def features(m1):
    d = m1.assign(t=pd.to_datetime(m1.time, unit="s"))
    h = d.set_index("t")[["high", "low", "close"]].resample("15min").agg({"high": "max", "low": "min", "close": "last"}).dropna()
    v = pd.DataFrame({"known": (h.index + pd.Timedelta(minutes=15)).astype("datetime64[ns]"), "adx15": adx(h).to_numpy()})
    f = pd.DataFrame({"known": (d.t + pd.Timedelta(minutes=1)).astype("datetime64[ns]")})
    f = pd.merge_asof(f, v, on="known")
    top, bot = d.high.rolling(20).max().shift(1), d.low.rolling(20).min().shift(1)
    vol = d.tick_volume.astype(float)
    return f.adx15.to_numpy(), d.close.gt(top).to_numpy(), d.close.lt(bot).to_numpy(), (vol / vol.rolling(20).mean().shift(1)).to_numpy()


def main():
    m1 = T.candles()
    MT = m1.time.to_numpy(np.int64)
    cross = np.asarray(T.rules.averages(m1.assign(time=pd.to_datetime(m1.time, unit="s")), 9, 21)[2]).copy()
    cross[:3000] = 0
    A, up, dn, V = features(m1)
    when = pd.to_datetime(MT, unit="s")
    rows = []
    for i in np.flatnonzero(cross):
        ds = next((n for n, (a, b) in T.PERIODS.items() if pd.Timestamp(a) <= when[i] < pd.Timestamp(b)), None)
        if ds is None or i + 3 >= len(MT):
            continue
        s = int(cross[i])
        rows.append(dict(ds=ds, s=s, t0=MT[i] + 60 + T.DELAY, A=A[i] >= 25, B=bool(up[i] if s > 0 else dn[i]), V=V[i] >= 1.5))
    x = pd.DataFrame(rows)
    x["day"] = pd.to_datetime(x["t0"], unit="s").dt.date
    usd = np.full(len(x), np.nan)
    for day in sorted(x.day.unique()):
        a = datetime.combine(day, datetime.min.time(), tzinfo=timezone.utc)
        tk = T.mt5_call(lambda: T.mt5.copy_ticks_range(T.SYM, a, a + timedelta(hours=26), T.mt5.COPY_TICKS_ALL))
        if tk is None or not len(tk):
            continue
        tk = tk[(tk["bid"] > 0) & (tk["ask"] > 0)]
        TMS, BID, ASK = tk["time_msc"].astype(np.int64), tk["bid"].astype(float), tk["ask"].astype(float)
        for q in np.flatnonzero(x.day.to_numpy() == day):
            r = x.iloc[q]
            k0, k1 = int(np.searchsorted(TMS, r.t0 * 1000)), int(np.searchsorted(TMS, (r.t0 + T.HOLD_S + 60) * 1000))
            if k0 >= len(TMS) - 2:
                continue
            e = ASK[k0] if r.s > 0 else BID[k0]
            mv = r.s * ((BID if r.s > 0 else ASK)[k0:k1] - e)
            sec = TMS[k0:k1] / 1000.0
            usd[q] = T.sim(m1, MT, int(r.s), e, sec, mv, sec[0], True)
    x["usd"] = usd
    x.to_csv(OUT / "ticks.csv", index=False)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    main()
