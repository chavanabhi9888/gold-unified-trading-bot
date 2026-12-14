"""
(b) Session breakout. Ranges in UTC: London 07:00-08:00, New York 13:30-14:30 (converted per date, DST aware through the server timezone).
Breakout = M5 close beyond the range high/low with tick volume > 1.5 x its 20-candle mean, within 3 h after the range ends.
One trade per session per direction. Stop: opposite side of the range or 1.5 x ATR(14, entry TF), whichever is smaller.
Skip if range height > 2 x ATR(14) of the last CLOSED H1 candle. No HTF bias.
"""
import numpy as np
import pandas as pd
from scalp_system.data import sessions
from scalp_system.indicators import library as ind, mtf
from scalp_system.strategies.base import MarketData, Signal, Strategy

RANGES_UTC = {"london": (7 * 60, 8 * 60), "new_york": (13 * 60 + 30, 14 * 60 + 30)}
BREAKOUT_HOURS, VOL_MULT, STOP_ATR, MAX_RANGE_H1_ATR = 3, 1.5, 1.5, 2.0


class SessionBreakout(Strategy):
    name = "session_breakout"

    def generate(self, d: MarketData):
        n = d.n
        utc = sessions.to_local(d.t, self.s.instrument.server_tz, "UTC")
        mins = np.asarray(utc.hour * 60 + utc.minute, dtype=float)
        date = pd.Series(utc.tz_localize(None).normalize().to_numpy())
        vma = ind.sma(d.v, 20)
        atr_h1 = np.full(n, np.nan)
        if d.htf is not None:
            a1 = ind.atr(d.htf["high"].to_numpy(float), d.htf["low"].to_numpy(float), d.htf["close"].to_numpy(float), 14)
            atr_h1 = mtf.align_htf(d.t, d.htf, self.s.data.htf_tf, self.s.data.entry_tf, {"a": a1})["a"]
        out = []
        for sess, (a, b) in RANGES_UTC.items():
            inr = (mins >= a) & (mins < b)
            hi = pd.Series(np.where(inr, d.h, np.nan)).groupby(date).transform("max").to_numpy()
            lo = pd.Series(np.where(inr, d.l, np.nan)).groupby(date).transform("min").to_numpy()
            win = (mins >= b) & (mins < b + BREAKOUT_HOURS * 60) & d.window & np.isfinite(hi)
            volok = d.v > VOL_MULT * vma
            for side, cond in ((1, win & volok & (d.c > hi)), (-1, win & volok & (d.c < lo))):
                first = pd.Series(cond).groupby(date).cumsum().to_numpy() == 1          # one per session per direction per date
                for j in np.flatnonzero(cond & first):
                    if j < 250 or j + 1 >= n:
                        continue
                    height = hi[j] - lo[j]
                    if not np.isfinite(atr_h1[j]) or height > MAX_RANGE_H1_ATR * atr_h1[j]:
                        continue
                    dist = min((d.c[j] - lo[j]) if side > 0 else (hi[j] - d.c[j]), STOP_ATR * d.atr[j])
                    if dist <= 0:
                        continue
                    sl = d.c[j] - dist if side > 0 else d.c[j] + dist
                    out.append(Signal(idx=int(j), time=d.t.iloc[j], side=side, entry_type="market", sl=float(sl), confidence=0.5,
                                      reason=f"{sess} range breakout {'up' if side > 0 else 'down'} (range {lo[j]:.2f}-{hi[j]:.2f})", strategy=self.name))
        return sorted(out, key=lambda x: x.idx)
