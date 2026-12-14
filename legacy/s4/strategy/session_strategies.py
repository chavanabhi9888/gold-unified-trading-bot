"""London / New York session strategies (protocol amendment A2). Causal: signals use bars closed at decision time."""
from __future__ import annotations

import numpy as np
import pandas as pd

from research.backtest import ExitSpec
from strategy.base_strategy import MarketData, Strategy, finalize, prepare_base
from strategy.candidates import REGISTRY

NY, LDN = "America/New_York", "Europe/London"


def _local_minutes(T: pd.Series, tz: str) -> np.ndarray:
    l = pd.DatetimeIndex(T).tz_convert(tz)
    return (l.hour * 60 + l.minute).to_numpy()


def _row(m, i, d, sl, strategy, setup, conf, reasons, inval, level_name, level_price, hold, version="1.0"):
    return dict(time=m["T"].iat[i], dir=d, sl=float(sl), entry_type="market", entry_price=float(m.close.iat[i]), expiry_min=0,
                strategy=strategy, session=m.session.iat[i], atr=float(m.h1_atr.iat[i]), h4_bias=int(m.h4_bias.iat[i]),
                setup=setup, confirmation=conf, reasons=reasons, invalidation=inval,
                failure_risks="Mean reversion after the impulse|News spike|Thin liquidity", level_name=level_name,
                level_price=float(level_price), max_hold_min=float(hold))


def _london_open_price(m: pd.DataFrame) -> pd.Series:
    """Open of the first bar at/after 07:00 London local, per London date (known from 07:00 on)."""
    mins = _local_minutes(m["time"], LDN)
    o = np.where(mins == 7 * 60, m["open"], np.nan)
    s = pd.Series(o, index=m.index)
    return s.groupby(m["ld"]).transform(lambda x: x.ffill())


def _hold_to(T: pd.Timestamp, hhmm: str, tz: str) -> float:
    h, mi = map(int, hhmm.split(":"))
    loc = pd.Timestamp(T).tz_convert(tz)
    end = loc.replace(hour=h, minute=mi, second=0, microsecond=0)
    return max((end - loc).total_seconds() / 60.0, 5.0)


class LondonNYContinuation(Strategy):
    strategy_id, name, version = "S7_LDN_NY_CONT", "London-to-New-York Continuation", "1.0"

    @classmethod
    def default_params(cls):
        return dict(thr=0.75, hold_to="16:00", sl_atr=1.5, mode="cont")

    def exit_spec(self):
        return ExitSpec(tp_r=(1000.0,), max_hold_min=12 * 60)

    def generate(self, md: MarketData) -> pd.DataFrame:
        p, m = self.params, prepare_base(md)
        ny = _local_minutes(m["T"], NY)
        lo = _london_open_price(m)
        r = (m.close - lo) / m.h1_atr
        cond = (ny == 9 * 60 + 30) & (r.abs() >= p["thr"]) & m.h1_atr.notna() & lo.notna()
        rows = []
        for i in np.flatnonzero(cond.to_numpy()):
            d = (1 if r.iat[i] > 0 else -1) * (1 if p["mode"] == "cont" else -1)
            sl = m.close.iat[i] - d * p["sl_atr"] * m.h1_atr.iat[i]
            rows.append(_row(m, i, d, sl, f"{self.strategy_id} v{self.version}", "London-session move continuing into New York",
                             "09:30 ET check after the 08:30 data release settled",
                             f"Price moved {r.iat[i]:+.2f} ATR(H1) since the London open|{'Intraday momentum tends to persist' if p['mode'] == 'cont' else 'Extended intraday moves tend to mean-revert'} into the US session|"
                             f"SL {p['sl_atr']} ATR(H1); time exit {p['hold_to']} ET",
                             f"Price {'below' if d == 1 else 'above'} {sl:.2f}", "London open price", lo.iat[i],
                             _hold_to(m['T'].iat[i], p["hold_to"], NY)))
        return finalize(rows)


class LondonDrive(Strategy):
    strategy_id, name, version = "S8_LDN_DRIVE", "London Opening Drive", "1.0"

    @classmethod
    def default_params(cls):
        return dict(thr=0.5, sl_atr=1.5, hold_h=4, mode="cont")

    def exit_spec(self):
        return ExitSpec(tp_r=(1000.0,), max_hold_min=int(self.params["hold_h"] * 60))

    def generate(self, md: MarketData) -> pd.DataFrame:
        p, m = self.params, prepare_base(md)
        lm = _local_minutes(m["T"], LDN)
        lo = _london_open_price(m)
        r = (m.close - lo) / m.h1_atr
        cond = (lm == 8 * 60) & (r.abs() >= p["thr"]) & m.h1_atr.notna() & lo.notna()
        rows = []
        for i in np.flatnonzero(cond.to_numpy()):
            d = (1 if r.iat[i] > 0 else -1) * (1 if p["mode"] == "cont" else -1)
            sl = m.close.iat[i] - d * p["sl_atr"] * m.h1_atr.iat[i]
            rows.append(_row(m, i, d, sl, f"{self.strategy_id} v{self.version}", "London first-hour opening drive",
                             "08:00 London: first-hour return exceeds threshold",
                             f"First London hour moved {r.iat[i]:+.2f} ATR(H1)|Initiative flow at the open tends to persist|SL {p['sl_atr']} ATR(H1); time exit {p['hold_h']}h",
                             f"Price {'below' if d == 1 else 'above'} {sl:.2f}", "London open price", lo.iat[i], p["hold_h"] * 60))
        return finalize(rows)


class LondonRangeNY(Strategy):
    strategy_id, name, version = "S9_LDN_RANGE_NY", "London Range Break at New York", "1.0"

    @classmethod
    def default_params(cls):
        return dict(mode="break", tp_r=2.0, buffer_atr=0.1)

    def exit_spec(self):
        return ExitSpec(tp_r=(self.params["tp_r"],), max_hold_min=8 * 60)

    def generate(self, md: MarketData) -> pd.DataFrame:
        p, m = self.params, prepare_base(md)
        lm = _local_minutes(m["time"], LDN)             # bar OPEN in London local
        in_rng = (lm >= 7 * 60) & (lm < 12 * 60 + 30)
        hi = pd.Series(np.where(in_rng, m.high, np.nan), index=m.index)
        lw = pd.Series(np.where(in_rng, m.low, np.nan), index=m.index)
        rh = hi.groupby(m["ld"]).cummax().groupby(m["ld"]).ffill()
        rl = lw.groupby(m["ld"]).cummin().groupby(m["ld"]).ffill()
        ny = _local_minutes(m["T"], NY)
        window = (ny > 9 * 60) & (ny <= 11 * 60 + 30) & (_local_minutes(m["time"], LDN) >= 12 * 60 + 30)
        rng_ok = ((rh - rl) >= 0.8 * m.h1_atr) & ((rh - rl) <= 5.0 * m.h1_atr)
        up = window & rng_ok & (m.close > rh + p["buffer_atr"] * m.atr)
        dn = window & rng_ok & (m.close < rl - p["buffer_atr"] * m.atr)
        rows, done = [], set()
        for i in np.flatnonzero((up | dn).to_numpy()):
            day = m.ld.iat[i]
            if day in done:
                continue
            done.add(day)
            is_up = bool(up.iat[i])
            d = (1 if is_up else -1) * (1 if p["mode"] == "break" else -1)
            mid, a1 = (rh.iat[i] + rl.iat[i]) / 2, m.h1_atr.iat[i]
            c = m.close.iat[i]
            sl = max(mid, c - 2.0 * a1) if d == 1 else min(mid, c + 2.0 * a1)
            sl = min(sl, c - 0.8 * a1) if d == 1 else max(sl, c + 0.8 * a1)
            rows.append(_row(m, i, d, sl, f"{self.strategy_id} v{self.version}",
                             f"{'Break' if p['mode'] == 'break' else 'Fade'} of the London range during New York",
                             "M15 close beyond London range after the US data release",
                             f"London range {rl.iat[i]:.2f}-{rh.iat[i]:.2f}|NY {'breakout' if p['mode'] == 'break' else 'failure'} of London liquidity|SL at range midpoint (bounded 0.8-2 ATR H1)",
                             f"Price {'below' if d == 1 else 'above'} {sl:.2f}", "London range high" if is_up else "London range low",
                             rh.iat[i] if is_up else rl.iat[i], _hold_to(m['T'].iat[i], "15:00", NY)))
        return finalize(rows)


for _c in (LondonNYContinuation, LondonDrive, LondonRangeNY):
    REGISTRY[_c.strategy_id] = _c
