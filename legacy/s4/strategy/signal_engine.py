"""Real-time signal generation: MT5 bars -> strategy -> risk gate -> sized, explained Signal."""
from __future__ import annotations

import logging

import pandas as pd

from app.config import Settings
from charts.chart_annotations import overlays_for
from charts.chart_generator import render_signal_chart
from data.mt5_connector import MT5Connector, TF_MINUTES
from data.timezone import to_ist, fmt_ist
from risk.position_sizing import position_size
from risk.risk_manager import RiskManager
from risk.sl_tp_engine import build_levels
from signals.signal_models import Signal, make_signal_id
from signals.signal_storage import SignalStore
from strategy.base_strategy import MarketData, Strategy
from risk.market_guard import MarketGuard
from strategy.news_guard import NewsGuard
from strategy.sessions import SESSION_PRETTY

log = logging.getLogger(__name__)
BARS = {"M15": 1500, "H1": 800, "H4": 800, "D1": 500}
FRESH_MIN = 45          # a signal older than this (e.g. after downtime) is NOT sent - it would be stale


def drop_forming(df: pd.DataFrame, tf: str, now_utc: pd.Timestamp) -> pd.DataFrame:
    return df[df["time"] + pd.Timedelta(minutes=TF_MINUTES[tf]) <= now_utc].reset_index(drop=True)


def fetch_market_data(conn: MT5Connector, now_utc: pd.Timestamp) -> MarketData:
    f = {tf: drop_forming(conn.get_rates(tf, n), tf, now_utc) for tf, n in BARS.items()}
    return MarketData(m15=f["M15"], h1=f["H1"], h4=f["H4"], d1=f["D1"])


class SignalEngine:
    def __init__(self, settings: Settings, conn: MT5Connector, store: SignalStore, strategy: Strategy,
                 risk: RiskManager, stats_line: str = "", news: NewsGuard | None = None, market: MarketGuard | None = None):
        self.s, self.conn, self.store, self.strat, self.risk = settings, conn, store, strategy, risk
        self.news, self.market = news, market
        self.stats_line = stats_line

    def scan(self, now_utc: pd.Timestamp, md: MarketData | None = None) -> list[tuple[Signal, list[str]]]:
        """Returns [(signal, blocked_reasons)]. blocked_reasons empty => emitted & stored."""
        md = md or fetch_market_data(self.conn, now_utc)
        tf = self.strat.signal_tf
        bars = {"M15": md.m15, "H1": md.h1, "H4": md.h4, "D1": md.d1}[tf]
        last_close = bars["time"].iloc[-1] + pd.Timedelta(minutes=TF_MINUTES[tf])
        marker = f"scan:{self.strat.strategy_id}"
        if self.store.kv_get(marker) == str(last_close):
            return []                                  # nothing new closed since the last scan
        self.store.kv_set(marker, last_close)
        sigs = self.strat.generate(md)
        out = []
        if sigs.empty:
            return out
        fresh = sigs[(sigs.time <= now_utc) & (now_utc - sigs.time <= pd.Timedelta(minutes=FRESH_MIN))]
        for _, r in fresh.iterrows():
            out.append(self._build(r, md, bars, now_utc))
        return [o for o in out if o is not None]

    def _build(self, r, md: MarketData, bars: pd.DataFrame, now_utc: pd.Timestamp):
        spec = self.conn.symbol_spec()
        tick = self.conn.get_tick()
        sym = spec.name
        sid = make_signal_id(sym, self.strat.strategy_id, int(r.dir), r.time)
        if self.store.exists(sid):
            return None
        d = int(r.dir)
        entry = tick["ask"] if d == 1 else tick["bid"]
        if r.entry_type == "limit":
            entry = float(r.entry_price)
        ex = self.strat.exit_spec()
        markers = ex.tp_r[0] >= 100 or ex.trail_r is not None
        spec_for_levels = type(ex)(tp_r=(1.0, 2.0, 3.0)) if markers else ex
        lv = build_levels(d, entry, float(r.sl), spec_for_levels, tick=spec.tick_size, digits=spec.digits,
                          stops_level_points=spec.stops_level, point=spec.point,
                          sl_reason=self._sl_reason(r, markers))
        reasons_block: list[str] = []
        if not lv.valid:
            reasons_block += lv.problems
        equity = self.risk.equity
        sz = position_size(equity, self.s.risk.risk_per_trade_pct, lv.risk, contract_size=spec.contract_size,
                           tick_size=spec.tick_size, tick_value=spec.tick_value, volume_min=spec.volume_min,
                           volume_step=spec.volume_step, volume_max=spec.volume_max)
        note = ""
        lots, risk_usd = sz.lots, sz.risk_usd
        if not sz.ok:      # stop too wide for the minimum lot at the configured risk
            per_unit = spec.tick_value / spec.tick_size
            lots = round(max(equity * self.s.risk.risk_per_trade_pct / 100 / (lv.risk * per_unit), 0.0), 4)
            risk_usd = lots * lv.risk * per_unit
            min_risk = spec.volume_min * lv.risk * per_unit
            note = (f"Theoretical size {lots:.4f} lot is BELOW the broker minimum {spec.volume_min}. At the minimum lot the trade would risk "
                    f"${min_risk:.2f} ({min_risk / equity * 100:.2f}% of equity > {self.s.risk.risk_per_trade_pct}% limit). Paper simulation uses the theoretical size; a real order would be blocked.")
        spread = tick["spread"]
        atr15 = float(r.atr)
        dec = self.risk.check(now=now_utc, direction=d, rr_tp1=lv.rr[0] if lv.rr else 0, rr_final=lv.rr[-1] if lv.rr else 0,
                              spread=spread, atr=atr15, risk_usd=risk_usd, strategy=self.strat.strategy_id)
        reasons_block += dec.reasons
        if self.news is not None:
            nd = self.news.check(now_utc)               # NEWS DATA UNAVAILABLE blocks by default policy - never assume "no news"
            if nd.blocked:
                reasons_block += nd.reasons
        if self.market is not None and self.market.blocked():
            reasons_block += [f"market guard: {x}" for x in [f"{c}: {self.market.detail.get(c, '')}" for c in self.market.active]]
        h4b = int(r.h4_bias)
        bias_txt = {1: "Bullish", -1: "Bearish", 0: "Neutral"}[h4b]
        session = r.session
        created_utc = pd.Timestamp(now_utc)
        expiry = created_utc + pd.Timedelta(minutes=int(r.expiry_min) if r.entry_type == "limit" else 30)
        sig = Signal(
            signal_id=sid, symbol=sym, direction=d, strategy=f"{self.strat.name} v{self.strat.version}", mode=self.s.mode,
            created_utc=str(created_utc), created_ist=fmt_ist(created_utc),
            server_time=str(pd.Timestamp(tick["time_server"])), session=session, entry_type=r.entry_type,
            entry=lv.entry, sl=lv.sl, tps=lv.tps, risk_points=lv.risk, rr=[round(x, 2) for x in lv.rr], atr=atr15,
            spread=spread, lots=lots, risk_usd=risk_usd, risk_pct=risk_usd / equity * 100, expiry_utc=str(expiry),
            h4_bias=bias_txt, htf_summary={f"{self.strat.signal_tf} setup": r.setup, "Confirmation": r.confirmation, "H4 bias": bias_txt},
            setup=r.setup, confirmation=r.confirmation, reasons=str(r.reasons).split("|"), failure_risks=str(r.failure_risks).split("|"),
            invalidation=str(r.invalidation), sl_reason=lv.sl_reason, tp_reasons=lv.tp_reasons if not markers else
            ["TP levels are 1R/2R/3R MARKERS only (alerts). The tested exit is the trailing stop - the position is NOT closed at TP."],
            be_after_tp1=ex.be_after_tp1, extra=dict(markers_only=markers, level_name=r.level_name, level_price=r.level_price,
                                                     strategy_id=self.strat.strategy_id, sizing_note=note,
                                                     trail_r=ex.trail_r, max_hold_min=ex.max_hold_min,
                                                     status=self.strat.status))
        if note:
            sig.reasons = sig.reasons + [note]
        if reasons_block:
            log.info("Signal %s blocked: %s", sid, reasons_block)
            return sig, reasons_block
        # chart from the bars available at decision time only
        try:
            tf_bars = bars[bars["time"] + pd.Timedelta(minutes=TF_MINUTES[self.strat.signal_tf]) <= pd.Timestamp(r.time)].reset_index(drop=True)
            ov = overlays_for(self.strat.strategy_id, tf_bars, sig, self.strat.params)
            path = self.s.chart_dir / f"{sid}.png"
            render_signal_chart(sig, tf_bars.assign(), path, tf_minutes=TF_MINUTES[self.strat.signal_tf],
                                tf_label=self.strat.signal_tf, levels=ov["levels"], emas=ov["emas"] or None)
            sig.chart_path = str(path)
        except Exception:
            log.exception("chart generation failed for %s", sid)
        if not self.store.insert(sig):
            return None
        self.risk.on_open(sid, risk_usd)
        return sig, []

    @staticmethod
    def _sl_reason(r, markers: bool) -> str:
        if markers:
            return "Initial stop 2.5 x ATR(H4) from entry (volatility-scaled, outside normal noise); then trails 3 x ATR(H4) below the highest high / above the lowest low (chandelier)."
        return "Structure-based: beyond the setup extreme plus an ATR buffer so ordinary noise does not trigger it."
