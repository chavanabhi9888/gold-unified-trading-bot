"""Candidate strategies (rules frozen in research/hypothesis_registry.py).

All generators are causal: a signal stamped T only uses bars that closed at or before T.
tests/strategy/test_no_repaint.py asserts prefix-invariance.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from research.backtest import ExitSpec
from strategy.base_strategy import MarketData, Strategy, finalize, prepare_base
from strategy.indicators import atr, ema
from strategy.market_structure import fair_value_gaps


def _dedupe_gap(idx: np.ndarray, min_gap: int) -> np.ndarray:
    keep, last = [], -10**9
    for i in idx:
        if i - last >= min_gap:
            keep.append(i)
            last = i
    return np.array(keep, dtype=int)


# ======================================================================================
class SweepReclaim(Strategy):
    strategy_id, name, version = "S2_SWEEP_RECLAIM", "Liquidity Sweep & Reclaim", "1.0"

    @classmethod
    def default_params(cls):
        return dict(level="both", bias="with", tp_r=2.0, min_beyond_atr=0.05, min_wick_frac=0.4, sl_buf_atr=0.2,
                    min_risk_atr=0.5, max_risk_atr=4.0)

    def exit_spec(self):
        return ExitSpec(tp_r=(self.params["tp_r"],), max_hold_min=12 * 60)

    def generate(self, md: MarketData) -> pd.DataFrame:
        p = self.params
        m = prepare_base(md)
        rng = (m.high - m.low).replace(0, np.nan)
        a_prev = m["atr"].shift(1)
        uw = (m.high - np.maximum(m.open, m.close)) / rng
        lw = (np.minimum(m.open, m.close) - m.low) / rng
        levels_hi, levels_lo = [], []
        if p["level"] in ("pdhl", "both"):
            levels_hi.append(("Previous-day high", m.pdh)); levels_lo.append(("Previous-day low", m.pdl))
        if p["level"] in ("asia", "both"):
            ah = m.asia_high.where(m.asia_done); al = m.asia_low.where(m.asia_done)
            levels_hi.append(("Asian-session high", ah)); levels_lo.append(("Asian-session low", al))
        rows = []
        n = len(m)
        used = np.zeros(n, dtype=bool)
        for direction, levels in ((-1, levels_hi), (1, levels_lo)):
            for lname, lv in levels:
                if direction == -1:
                    cond = ((m.high - lv) >= p["min_beyond_atr"] * a_prev) & (m.close < lv) & (m.close.shift(1) <= lv) & (uw >= p["min_wick_frac"])
                    ext = m.high
                else:
                    cond = ((lv - m.low) >= p["min_beyond_atr"] * a_prev) & (m.close > lv) & (m.close.shift(1) >= lv) & (lw >= p["min_wick_frac"])
                    ext = m.low
                if p["bias"] == "with":
                    cond &= (m.h4_bias == direction)
                cond &= m.atr.notna() & lv.notna()
                for i in np.flatnonzero(cond.to_numpy()):
                    if used[i]:
                        continue
                    sl = ext.iat[i] + (p["sl_buf_atr"] * m.atr.iat[i]) * (1 if direction == -1 else -1)
                    risk = abs(m.close.iat[i] - sl)
                    if not (p["min_risk_atr"] * m.atr.iat[i] <= risk <= p["max_risk_atr"] * m.atr.iat[i]):
                        continue
                    used[i] = True
                    side = "high" if direction == -1 else "low"
                    rows.append(dict(
                        time=m["T"].iat[i], dir=direction, sl=float(sl), entry_type="market",
                        entry_price=float(m.close.iat[i]), expiry_min=0, strategy=f"{self.strategy_id} v{self.version}",
                        session=m.session.iat[i], atr=float(m.atr.iat[i]), h4_bias=int(m.h4_bias.iat[i]),
                        setup=f"M15 liquidity sweep of {lname.lower()}",
                        confirmation=f"M15 bar closed back {'below' if direction == -1 else 'above'} the level with a rejection wick",
                        reasons=f"Price swept {lname.lower()} ({lv.iat[i]:.2f}) and was rejected; stop-run completed|"
                                f"Closed back inside the range (reclaim)|H4 bias {'bearish' if m.h4_bias.iat[i] < 0 else 'bullish' if m.h4_bias.iat[i] > 0 else 'neutral'}|"
                                f"SL placed beyond the sweep {side} + {p['sl_buf_atr']} ATR",
                        invalidation=f"Price trades beyond {ext.iat[i]:.2f} (the sweep extreme)",
                        failure_risks="Sweep may be a genuine breakout/news continuation|Spread widening around data releases",
                        level_name=lname, level_price=float(lv.iat[i])))
        return finalize(rows)


# ======================================================================================
class AsiaBreakout(Strategy):
    strategy_id, name, version = "S1_ASIA_BREAKOUT", "London Open Asian-Range Breakout", "1.0"

    @classmethod
    def default_params(cls):
        return dict(mode="break", sl_cap_atr=1.5, tp_r=2.0, buffer_atr=0.1, min_range_atr=0.5, max_range_atr=4.0,
                    window_start_min=7 * 60, window_end_min=10 * 60 + 30)

    def exit_spec(self):
        return ExitSpec(tp_r=(self.params["tp_r"],), max_hold_min=8 * 60)

    def generate(self, md: MarketData) -> pd.DataFrame:
        p = self.params
        m = prepare_base(md)
        ldn = pd.DatetimeIndex(m["T"]).tz_convert("Europe/London")
        mins = (ldn.hour * 60 + ldn.minute).to_numpy()
        in_win = (mins > p["window_start_min"]) & (mins <= p["window_end_min"]) & m.asia_done.to_numpy()
        rng = m.asia_high - m.asia_low
        rng_ok = (rng >= p["min_range_atr"] * m.h1_atr) & (rng <= p["max_range_atr"] * m.h1_atr)
        up = in_win & rng_ok & (m.close > m.asia_high + p["buffer_atr"] * m.atr)
        dn = in_win & rng_ok & (m.close < m.asia_low - p["buffer_atr"] * m.atr)
        rows, done_days = [], set()
        for i in np.flatnonzero((up | dn).to_numpy()):
            day = m.ld.iat[i]
            if day in done_days:
                continue
            done_days.add(day)
            is_up = bool(up.iat[i])
            close, a1 = m.close.iat[i], m.h1_atr.iat[i]
            mid = (m.asia_high.iat[i] + m.asia_low.iat[i]) / 2
            if p["mode"] == "break":
                d = 1 if is_up else -1
                sl = max(mid, close - p["sl_cap_atr"] * a1) if d == 1 else min(mid, close + p["sl_cap_atr"] * a1)
                sl = min(sl, close - 0.5 * a1) if d == 1 else max(sl, close + 0.5 * a1)
                setup, conf = "Breakout of the Asian range at London open", "M15 close beyond the Asian range plus buffer"
                reasons = (f"Asian range {m.asia_low.iat[i]:.2f}-{m.asia_high.iat[i]:.2f} broken in the London window|"
                           f"Volatility expansion expected as London liquidity arrives|SL at range midpoint (capped at {p['sl_cap_atr']} H1 ATR)")
                inval = f"Price closes back inside the Asian range / below {sl:.2f}" if d == 1 else f"Price closes back inside the Asian range / above {sl:.2f}"
            else:  # fade the breakout
                d = -1 if is_up else 1
                ext = m.high.iat[i] if is_up else m.low.iat[i]
                sl = ext + 0.2 * m.atr.iat[i] if is_up else ext - 0.2 * m.atr.iat[i]
                setup, conf = "Fade of an Asian-range breakout", "M15 close beyond the range, trade opposite"
                reasons = "Breakouts of a quiet range often fail (stop-run)|SL beyond breakout extreme"
                inval = f"Price trades beyond {ext:.2f}"
            rows.append(dict(time=m["T"].iat[i], dir=d, sl=float(sl), entry_type="market", entry_price=float(close), expiry_min=0,
                             strategy=f"{self.strategy_id} v{self.version}", session=m.session.iat[i], atr=float(m.atr.iat[i]),
                             h4_bias=int(m.h4_bias.iat[i]), setup=setup, confirmation=conf, reasons=reasons, invalidation=inval,
                             failure_risks="False breakout|Low-volume/holiday session|News spike",
                             level_name="Asian high" if is_up else "Asian low",
                             level_price=float(m.asia_high.iat[i] if is_up else m.asia_low.iat[i])))
        return finalize(rows)


# ======================================================================================
class TrendPullback(Strategy):
    strategy_id, name, version = "S3_TREND_PULLBACK", "Multi-timeframe Trend Pullback", "1.0"

    @classmethod
    def default_params(cls):
        return dict(pullback_ema=50, tp_r=2.0, min_trend_gap_atr=0.5, touch_atr=0.3, lookback=4, swing_n=8,
                    sl_buf_atr=0.2, min_risk_atr=0.5, max_risk_atr=4.0, spacing=8)

    def exit_spec(self):
        return ExitSpec(tp_r=(self.params["tp_r"],), max_hold_min=24 * 60)

    def generate(self, md: MarketData) -> pd.DataFrame:
        p = self.params
        m = prepare_base(md)
        e = ema(m.close, p["pullback_ema"])
        rows = []
        for d in (1, -1):
            trend = (m.h4_bias == d) & (m.h4_gap_atr.abs() >= p["min_trend_gap_atr"])
            if d == 1:
                touched = m.low.rolling(p["lookback"]).min() <= e + p["touch_atr"] * m.atr
                resume = (m.close > m.high.shift(1)) & (m.close > e) & (m.close > m.open)
                swing = m.low.rolling(p["swing_n"]).min()
            else:
                touched = m.high.rolling(p["lookback"]).max() >= e - p["touch_atr"] * m.atr
                resume = (m.close < m.low.shift(1)) & (m.close < e) & (m.close < m.open)
                swing = m.high.rolling(p["swing_n"]).max()
            cond = (trend & touched & resume & m.atr.notna() & e.notna()).to_numpy()
            idx = _dedupe_gap(np.flatnonzero(cond), p["spacing"])
            for i in idx:
                sl = swing.iat[i] - d * p["sl_buf_atr"] * m.atr.iat[i]
                risk = abs(m.close.iat[i] - sl)
                if not (p["min_risk_atr"] * m.atr.iat[i] <= risk <= p["max_risk_atr"] * m.atr.iat[i]):
                    continue
                rows.append(dict(time=m["T"].iat[i], dir=d, sl=float(sl), entry_type="market", entry_price=float(m.close.iat[i]),
                                 expiry_min=0, strategy=f"{self.strategy_id} v{self.version}", session=m.session.iat[i],
                                 atr=float(m.atr.iat[i]), h4_bias=int(m.h4_bias.iat[i]),
                                 setup=f"Pullback to M15 EMA{p['pullback_ema']} in an H4 {'up' if d == 1 else 'down'}trend",
                                 confirmation="M15 momentum resumption (close beyond prior bar extreme, in trend direction)",
                                 reasons=f"H4 EMA50 {'>' if d == 1 else '<'} EMA200 with price {'above' if d == 1 else 'below'} EMA50|"
                                         f"Pullback reached EMA{p['pullback_ema']}|Resumption candle closed beyond prior bar|SL beyond pullback swing",
                                 invalidation=f"Price {'below' if d == 1 else 'above'} {sl:.2f} (pullback swing)",
                                 failure_risks="Trend exhaustion / reversal|Range-bound H4 regime",
                                 level_name=f"M15 EMA{p['pullback_ema']}", level_price=float(e.iat[i])))
        return finalize(rows)


# ======================================================================================
class DonchianTSMOM(Strategy):
    strategy_id, name, version = "S4_TSMOM_H4", "H4 Donchian Time-Series Momentum", "1.0"
    signal_tf = "H4"

    @classmethod
    def default_params(cls):
        return dict(N=55, trail_atr=3.0, init_sl_atr=2.5, ema_slope_bars=6)

    def exit_spec(self):
        p = self.params
        return ExitSpec(tp_r=(1000.0,), trail_r=p["trail_atr"] / p["init_sl_atr"], trail_start_r=0.0,
                        max_hold_min=60 * 24 * 40)

    def generate(self, md: MarketData) -> pd.DataFrame:
        p = self.params
        h = md.h4.copy().reset_index(drop=True)
        h["atr"] = atr(h, 14)
        h["ema50"] = ema(h.close, 50)
        hh = h.high.shift(1).rolling(p["N"]).max()
        ll = h.low.shift(1).rolling(p["N"]).min()
        slope = h.ema50 - h.ema50.shift(p["ema_slope_bars"])
        up = (h.close > hh) & (slope > 0) & ~(h.close.shift(1) > hh.shift(1))
        dn = (h.close < ll) & (slope < 0) & ~(h.close.shift(1) < ll.shift(1))
        T = h["time"] + pd.Timedelta(minutes=240)
        from strategy.sessions import label_sessions
        sess = label_sessions(pd.DatetimeIndex(T)).to_numpy()
        rows = []
        for d, cond in ((1, up), (-1, dn)):
            for i in np.flatnonzero((cond & h.atr.notna()).to_numpy()):
                sl = h.close.iat[i] - d * p["init_sl_atr"] * h.atr.iat[i]
                rows.append(dict(time=T.iat[i], dir=d, sl=float(sl), entry_type="market", entry_price=float(h.close.iat[i]),
                                 expiry_min=0, strategy=f"{self.strategy_id} v{self.version}", session=sess[i],
                                 atr=float(h.atr.iat[i]), h4_bias=d, setup=f"H4 close beyond {p['N']}-bar {'high' if d == 1 else 'low'}",
                                 confirmation="H4 EMA50 slope agrees", reasons=f"Donchian({p['N']}) breakout on H4|EMA50 slope agrees|Chandelier trail {p['trail_atr']} ATR",
                                 invalidation=f"Price {'below' if d == 1 else 'above'} {sl:.2f}", failure_risks="Range-bound whipsaw",
                                 level_name=f"Donchian({p['N']})", level_price=float(hh.iat[i] if d == 1 else ll.iat[i])))
        return finalize(rows)


# ======================================================================================
class FVGDisplacement(Strategy):
    strategy_id, name, version = "S6_FVG_DISPLACEMENT", "Displacement + FVG Retracement", "1.0"

    @classmethod
    def default_params(cls):
        return dict(min_disp_atr=1.0, tp_r=2.0, bias="with", expiry_min=120, sl_buf_atr=0.1,
                    min_risk_atr=0.5, max_risk_atr=4.0)

    def exit_spec(self):
        return ExitSpec(tp_r=(self.params["tp_r"],), max_hold_min=24 * 60)

    def generate(self, md: MarketData) -> pd.DataFrame:
        p = self.params
        m = prepare_base(md)
        f = fair_value_gaps(m, min_disp_body_atr=p["min_disp_atr"])
        rows = []
        for d, flag in ((1, f.fvg_bull), (-1, f.fvg_bear)):
            cond = flag.copy()
            if p["bias"] == "with":
                cond &= (m.h4_bias == d)
            for i in np.flatnonzero(cond.to_numpy()):
                a = m.atr.iat[i]
                mid = (f.fvg_lo.iat[i] + f.fvg_hi.iat[i]) / 2
                if (d == 1 and m.close.iat[i] <= mid) or (d == -1 and m.close.iat[i] >= mid):
                    continue          # already inside/through the zone: no retrace entry
                sl = f.fvg_origin.iat[i] - d * p["sl_buf_atr"] * a
                risk = abs(mid - sl)
                if not (p["min_risk_atr"] * a <= risk <= p["max_risk_atr"] * a):
                    continue
                rows.append(dict(time=m["T"].iat[i], dir=d, sl=float(sl), entry_type="limit", entry_price=float(mid),
                                 expiry_min=p["expiry_min"], strategy=f"{self.strategy_id} v{self.version}", session=m.session.iat[i],
                                 atr=float(a), h4_bias=int(m.h4_bias.iat[i]),
                                 setup=f"{'Bullish' if d == 1 else 'Bearish'} displacement leaving a fair value gap",
                                 confirmation="Limit entry at 50% of the FVG on retracement",
                                 reasons=f"Displacement candle >= {p['min_disp_atr']} ATR|FVG {f.fvg_lo.iat[i]:.2f}-{f.fvg_hi.iat[i]:.2f}|H4 bias agrees|SL beyond displacement extreme",
                                 invalidation=f"Price trades beyond {sl:.2f}", failure_risks="Gap fully retraces|News spike",
                                 level_name="FVG midpoint", level_price=float(mid)))
        return finalize(rows)


REGISTRY = {c.strategy_id: c for c in (SweepReclaim, AsiaBreakout, TrendPullback, DonchianTSMOM, FVGDisplacement)}
