"""Event-driven trade simulator on M1 bid bars with real bid/ask spread, slippage and
conservative intrabar ordering.

Conventions
-----------
* MT5 bars are BID prices. Longs enter at ask (= bid + spread) and exit at bid; shorts enter
  at bid and exit at ask. We mirror shorts (negate prices, add spread) so one long-side code
  path serves both directions.
* Signals carry a decision time T = the CLOSE time of the bar that generated them. Market
  orders fill at the open of the first M1 bar at/after T + latency (default 1 min).
* If SL and a TP are both touched inside the same M1 bar, the STOP is assumed first
  (conservative). M1 is the finest series available, so this is the best resolvable.
* Stop-outs fill at the stop minus slippage (or the bar open if it gapped through).
* One position at a time; no martingale; daily loss / consecutive-loss locks are enforced.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Sequence

import numpy as np
import pandas as pd


@dataclass
class ExitSpec:
    """How a trade is managed after entry. All distances in R (initial risk) multiples."""
    tp_r: Sequence[float] = (2.0,)
    tp_frac: Sequence[float] | None = None      # fraction closed at each TP (default equal split)
    be_after_tp1: bool = False                  # move SL to entry after TP1
    trail_r: float | None = None                # trailing distance in R (after trail_start_r)
    trail_start_r: float = 1.0
    max_hold_min: int = 24 * 60

    def fracs(self) -> list[float]:
        if self.tp_frac is not None:
            f = list(self.tp_frac)
        else:
            f = [1.0 / len(self.tp_r)] * len(self.tp_r)
        s = sum(f)
        return [x / s for x in f]


@dataclass
class CostModel:
    slippage: float = 0.10            # price units per fill on market/stop orders
    spread_fallback: float = 0.40     # used where bar spread is 0/missing
    spread_cap: float = 3.00          # ignore absurd spread prints for fills
    spread_mult: float = 1.0          # cost-sensitivity knob
    commission_per_lot_rt: float = 0.0
    latency_min: int = 1


@dataclass
class RiskRules:
    max_trades_per_day: int = 3
    max_daily_loss_r: float = 3.0
    max_consecutive_losses: int = 4   # locks the rest of the day
    cooldown_min: int = 0


class M1Data:
    """Pre-extracted numpy views of the M1 series for fast simulation."""

    def __init__(self, m1: pd.DataFrame):
        t = pd.DatetimeIndex(m1["time"])
        if t.tz is not None:
            t = t.tz_convert("UTC").tz_localize(None)
        self.t = t.as_unit("ns").asi8
        self.o = m1["open"].to_numpy(float)
        self.h = m1["high"].to_numpy(float)
        self.l = m1["low"].to_numpy(float)
        self.c = m1["close"].to_numpy(float)
        sp = m1["spread"].to_numpy(float) * 0.01 if "spread" in m1 else np.zeros(len(m1))
        self.spread_raw = sp

    def spread(self, cm: CostModel) -> np.ndarray:
        sp = self.spread_raw.copy()
        sp[(sp <= 0) | (sp > cm.spread_cap)] = cm.spread_fallback
        return sp * cm.spread_mult


def _ns(ts: pd.Timestamp) -> int:
    t = pd.Timestamp(ts)
    if t.tzinfo is not None:
        t = t.tz_convert("UTC").tz_localize(None)
    return t.as_unit("ns").value


@dataclass
class Trade:
    signal_time: pd.Timestamp
    entry_time: pd.Timestamp
    exit_time: pd.Timestamp
    direction: int
    entry: float
    sl: float
    risk: float
    r: float                    # net R multiple (costs included)
    exit_reason: str
    hold_min: float
    spread_at_entry: float
    mfe_r: float
    mae_r: float
    meta: dict = field(default_factory=dict)


def simulate_trade(d: M1Data, sp: np.ndarray, sig: dict, spec: ExitSpec, cm: CostModel) -> Trade | None:
    """Simulate one signal. `sig` keys: time, dir, sl, entry_type ('market'|'limit'),
    entry_price + expiry_min (limit only).

    Shorts are mirrored (prices negated, spread added to the ask side) so that a single
    long-side loop is used. See module docstring.
    """
    T = _ns(sig["time"])
    direction = int(sig["dir"])
    n = len(d.t)
    i0 = int(np.searchsorted(d.t, T + cm.latency_min * 60 * 10**9, side="left"))
    if i0 >= n - 2:
        return None
    if d.t[i0] - T > 45 * 60 * 10**9:      # market closed / data hole -> no fill
        return None

    sl = float(sig["sl"]) if direction == 1 else -float(sig["sl"])

    is_limit = sig.get("entry_type", "market") == "limit"
    if not is_limit:
        fill_i = i0
        fill = (d.o[i0] + sp[i0] + cm.slippage) if direction == 1 else (-d.o[i0] + cm.slippage)
    else:
        e = float(sig["entry_price"])
        exp = min(n, int(np.searchsorted(d.t, T + (cm.latency_min + int(sig.get("expiry_min", 120))) * 60 * 10**9)))
        touch = ((d.l[i0:exp] + sp[i0:exp]) <= e) if direction == 1 else (d.h[i0:exp] >= e)
        if not touch.any():
            return None
        fill_i = i0 + int(np.argmax(touch))
        fill = e if direction == 1 else -e

    risk = fill - sl
    if risk <= 0.2 or sp[fill_i] > 0.25 * risk:    # wrong-side/too tight stop, or spread eats the trade
        return None

    tps = [fill + r * risk for r in spec.tp_r]
    fr = spec.fracs()
    mh = sig.get("max_hold_min")
    mh = spec.max_hold_min if mh is None or mh != mh else float(mh)          # per-signal clock exit overrides the spec
    end_i = min(n, max(fill_i + 2, int(np.searchsorted(d.t, d.t[fill_i] + int(mh * 60 * 10**9), side="right"))))
    w = slice(fill_i, end_i)
    if direction == 1:
        Hs, Ls, Os, Cs = (x[w].tolist() for x in (d.h, d.l, d.o, d.c))
    else:                       # mirrored ask-side series, built on the window only (fast)
        spw = sp[w]
        Hs = (-(d.l[w] + spw)).tolist()
        Ls = (-(d.h[w] + spw)).tolist()
        Os = (-(d.o[w] + spw)).tolist()
        Cs = (-(d.c[w] + spw)).tolist()
    slip = cm.slippage

    stop = sl
    rem, realized, stage = 1.0, 0.0, 0
    peak, trough = fill, fill
    reason, exit_k = "timeout", len(Hs) - 1
    for k in range(len(Hs)):
        o, h, l = Os[k], Hs[k], Ls[k]
        if l < trough:
            trough = l
        if l <= stop:                               # 1) stop first (conservative ordering)
            px = (o if o < stop else stop) - slip
            realized += rem * (px - fill) / risk
            rem = 0.0
            reason = "sl" if stage == 0 and stop <= sl else ("be_or_trail" if stage > 0 or stop > sl else "sl")
            exit_k = k
            break
        if stage < len(tps) and not (is_limit and k == 0):   # 2) targets (unknown path in limit-fill bar)
            while stage < len(tps) and h >= tps[stage]:
                take = min(fr[stage], rem)
                realized += take * (tps[stage] - fill) / risk
                rem -= take
                stage += 1
                if spec.be_after_tp1 and stage == 1:
                    stop = max(stop, fill)          # effective from the NEXT bar
            if stage > 0:
                reason = f"tp{stage}"
            if rem <= 1e-9:
                rem = 0.0
                exit_k = k
                break
        if h > peak:                                # 3) trail updates AFTER the bar (no lookahead)
            peak = h
        if spec.trail_r is not None and (peak - fill) >= spec.trail_start_r * risk:
            stop = max(stop, peak - spec.trail_r * risk)
    if rem > 1e-9:                                  # timeout: flatten at last close
        realized += rem * ((Cs[exit_k] - slip) - fill) / risk
        reason = "timeout" if stage == 0 else f"tp{stage}+timeout"
        rem = 0.0

    comm_r = cm.commission_per_lot_rt / (100.0 * risk) if cm.commission_per_lot_rt else 0.0
    ex_i = fill_i + exit_k
    return Trade(
        signal_time=pd.Timestamp(sig["time"]),
        entry_time=pd.Timestamp(int(d.t[fill_i]), unit="ns", tz="UTC"),
        exit_time=pd.Timestamp(int(d.t[ex_i]), unit="ns", tz="UTC"),
        direction=direction, entry=fill if direction == 1 else -fill, sl=float(sig["sl"]), risk=risk,
        r=realized - comm_r, exit_reason=reason, hold_min=(d.t[ex_i] - d.t[fill_i]) / 6e10,
        spread_at_entry=float(sp[fill_i]), mfe_r=(max(peak, max(Hs[:exit_k + 1])) - fill) / risk,
        mae_r=(trough - fill) / risk,
        meta={k: v for k, v in sig.items() if k not in ("time", "dir", "sl")})


def run_backtest(signals: pd.DataFrame, m1: M1Data, spec: ExitSpec, cm: CostModel | None = None,
                 rules: RiskRules | None = None) -> pd.DataFrame:
    """Chronologically replay signals with one-position-at-a-time and daily risk locks."""
    cm = cm or CostModel()
    rules = rules or RiskRules()
    sp = m1.spread(cm)
    sigs = signals.sort_values("time").to_dict("records")
    out: list[Trade] = []
    free_at = pd.Timestamp.min.tz_localize("UTC")
    day_r: dict = {}
    day_n: dict = {}
    day_losses: dict = {}
    for s in sigs:
        T = pd.Timestamp(s["time"])
        if T.tzinfo is None:
            T = T.tz_localize("UTC")
        if T < free_at + pd.Timedelta(minutes=rules.cooldown_min):
            continue
        day = T.floor("D")
        if day_n.get(day, 0) >= rules.max_trades_per_day:
            continue
        if day_r.get(day, 0.0) <= -rules.max_daily_loss_r:
            continue
        if day_losses.get(day, 0) >= rules.max_consecutive_losses:
            continue
        tr = simulate_trade(m1, sp, s, spec, cm)
        if tr is None:
            continue
        out.append(tr)
        free_at = tr.exit_time
        day_n[day] = day_n.get(day, 0) + 1
        day_r[day] = day_r.get(day, 0.0) + tr.r
        day_losses[day] = (day_losses.get(day, 0) + 1) if tr.r < 0 else 0
    return trades_to_frame(out)


def trades_to_frame(trades: list[Trade]) -> pd.DataFrame:
    if not trades:
        return pd.DataFrame(columns=["signal_time", "entry_time", "exit_time", "direction", "entry", "sl", "risk", "r",
                                     "exit_reason", "hold_min", "spread_at_entry", "mfe_r", "mae_r"])
    rows = []
    for t in trades:
        d = dict(signal_time=t.signal_time, entry_time=t.entry_time, exit_time=t.exit_time, direction=t.direction,
                 entry=t.entry, sl=t.sl, risk=t.risk, r=t.r, exit_reason=t.exit_reason, hold_min=t.hold_min,
                 spread_at_entry=t.spread_at_entry, mfe_r=t.mfe_r, mae_r=t.mae_r)
        d.update(t.meta)
        rows.append(d)
    return pd.DataFrame(rows)
