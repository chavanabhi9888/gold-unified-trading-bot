"""Turns shadow-engine candidates (from the frozen strategies) into demo signals, with the same deterministic signal id as the shadow ledger
(so every demo trade can be compared with its shadow twin), and provides market data for trailing stops and Telegram charts."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from ..newscal import NewsCalendar
from ..shadow_engine import Candidate, to_utc
from ..store import signal_id
from .config import DemoConfig
from .model import DemoSignal

TF = {"P6": "M15", "P9b": "M15", "S4": "H4", "S4N": "H4"}


def news_class(cal: NewsCalendar, entry_server: pd.Timestamp) -> str:
    a = cal.assess(to_utc(entry_server))
    return {"VALID": "VALID", "PARTIAL": "NEWS_PARTIAL", "UNVERIFIED": "NEWS_UNVERIFIED"}.get(a.status, "BLOCKED_NEWS")


def reason_text(c: Candidate) -> str:
    p = c.payload or {}
    s = p.get("sig", {})
    if c.strategy in ("P6", "P9b"):
        return (f"{s.get('mode', 'signal')} at an {s.get('tf', '?')} support/resistance level {s.get('level', '?')} ({s.get('touches', '?')} touches), volume {s.get('vol_x', '?')}x its average; "
                f"target = {s.get('target_tf', '?')} level (reward:risk {s.get('rr', '?')}). Frozen {c.strategy} rules: S/R + volume, H1 trend and daily-trend agreement.")
    if c.strategy in ("S4", "S4N"):
        return (f"{s.get('setup', 'H4 Donchian breakout')}; {s.get('confirmation', '')}. {s.get('reasons', '')}. "
                f"{'Passed the frozen S4N news guard.' if c.strategy == 'S4N' else ''}").strip()
    return c.note


ROOT = Path(__file__).resolve().parents[2]


def ref_close(strategy: str, market: str, bar_time: str, root: Path = ROOT):
    """Close of the signal bar on the feed the frozen strategy used: ('standard' gold store for P6/P9b/S4/S4N, all gold)."""
    try:
        t = pd.Timestamp(bar_time)
        if strategy in ("P6", "P9b"):
            f, feed = root / "data" / "gold" / "M15.parquet", "standard"
        elif strategy in ("S4", "S4N"):
            f, feed = root / "data" / "gold" / "H4.parquet", "standard"
        else:
            return None, ""
        if not f.exists():
            return None, ""
        d = pd.read_parquet(f)
        row = d[d["time"] == t.tz_localize(None)]
        return (float(row["close"].iloc[-1]), feed) if len(row) else (None, "")
    except Exception:
        return None, ""


BOTS = {"forward_h4b": dict(version="H4b", timeframe="M5", bar_minutes=5, label="forward_h4b bot (session breakout, 1:3, 15% cost filter)"),
        "forward_h4pb": dict(version="H4PB", timeframe="H4", bar_minutes=240, label="forward_h4pb bot (H4 EMA20/50 pullback with the D1 trend, RR 3, 30-bar time stop)")}


def from_h4b_row(cfg: DemoConfig, row: dict, cal: NewsCalendar, strategy: str = "forward_h4b") -> DemoSignal | None:
    """A frozen forward bot's ORDER row (forward_h4b or forward_h4pb) -> a demo signal (same id as the shadow mirror, so the comparison works)."""
    scfg = cfg.strategies.get(strategy)
    bot = BOTS[strategy]
    if scfg is None:
        return None
    d = 1 if str(row["side"]).strip().upper() in ("BUY", "1", "LONG", "+1") else -1
    bar = str(pd.Timestamp(row["bar_time"]))
    placed = pd.Timestamp(row["utc"]).tz_localize("UTC") if pd.Timestamp(row["utc"]).tzinfo is None else pd.Timestamp(row["utc"]).tz_convert("UTC")
    return DemoSignal(signal_id=signal_id(strategy, bot["version"], "GOLD", bar, d), strategy=strategy, version=bot["version"], market="GOLD", symbol=scfg.resolve_symbol("GOLD") or "",
                      direction=d, bar_time=bar, timeframe=bot["timeframe"], signal_time_utc=placed.isoformat(), entry_ref=float(row["price"]), sl=float(row["sl"]),
                      tp=float(row["tp"]) if row.get("tp") else None, news_class=news_class(cal, pd.Timestamp(bar) + pd.Timedelta(minutes=bot["bar_minutes"])), group="METALS",
                      reason=(f"The frozen {bot['label']} opened its own demo trade, ticket {row['ticket']}, at {row['utc']} UTC on {bot['timeframe']} bar {bar}. "
                              f"This account follows it at the fixed 0.01 lot with its own feed check and safety gates."), source=f"{strategy} ledger", payload=dict(ticket=row["ticket"], bot_fill=row["price"]))


NATIVE = {"forward_h4b_native": dict(version="H4b-native", timeframe="M5"), "forward_h4pb_native": dict(version="H4PB-native", timeframe="H4")}


def from_native(cfg: DemoConfig, strategy: str, c: dict, cal: NewsCalendar) -> DemoSignal | None:
    """A candidate of the vendored frozen forward_h4b (M5 session breakout) or forward_h4pb (H4 EMA pullback) -> a demo signal. Prices come from the Standard feed (ref_feed), so the Standard-versus-Ultra-Low
    feed check applies; the news class is taken at the bar close."""
    scfg = cfg.strategies.get(strategy)
    if scfg is None:
        return None
    meta = NATIVE[strategy]
    bar, close_srv = pd.Timestamp(c["bar_time"]), pd.Timestamp(c["bar_close"])
    d = int(c["side"])
    placed = pd.Timestamp(to_utc(close_srv)).tz_localize("UTC")
    if strategy == "forward_h4pb_native":
        dist = float(c["sl_dist"])
        sl, sl_dist = float(c["close"]) - d * dist, dist
        reason = (f"H4 EMA20/50 pullback in the direction of the D1 trend (EMA50 vs EMA200 and close vs EMA200), signal at the close of the H4 bar {bar}: the bar touched the EMA20 and closed back beyond it. "
                  f"Stop distance {dist:.2f} (beyond the lowest low / highest high of the last 3 bars plus 0.25 ATR, clipped to 0.8 to 3 ATR), applied to the fill; target 3 x the stop; time stop after 30 H4 bars (frozen forward_h4pb rules).")
    elif c.get("variant") == "trail":
        meta = dict(meta, version="H4b-trail")
        sl_dist = float(c["sl_dist"])
        sl = float(c["close"]) - d * sl_dist
        reason = (f"{c.get('session')} session range breakout {'up' if d > 0 else 'down'}: the M5 candle {bar} closed beyond the {c.get('range_low')} - {c.get('range_high')} range (no other filter). "
                  f"Stop {sl_dist:.2f} (2 x ATR) from the fill; after +1R the stop follows 1R behind and the target keeps moving ahead (trailing breakout, demo learning).")
    else:
        sl, sl_dist = float(c["sl"]), None
        reason = (f"{c.get('session')} session range breakout {'up' if d > 0 else 'down'}: the M5 candle {bar} closed beyond the {c.get('range_low')} - {c.get('range_high')} range with tick volume above 1.5 x its 20-candle mean. "
                  f"Stop {sl:.2f} = the smaller of the opposite side of the range and 1.5 x ATR(14); target 3 x the stop from the fill; 15% cost filter (frozen forward_h4b rules).")
    if c.get("variant") == "simple":
        meta = dict(meta, version="H4PB-simple")
        reason += " DEMO SIMPLE version: the 50 EMA close check and the previous-candle check mentioned above are NOT applied."
    if c.get("extra_hours"):
        reason += " Longer-hours version: this breakout is outside the original 3-hour window."
    return DemoSignal(signal_id=signal_id(strategy, meta["version"], "GOLD", str(bar), d), strategy=strategy, version=meta["version"], market="GOLD", symbol=scfg.resolve_symbol("GOLD") or "", direction=d,
                      bar_time=str(bar), timeframe=meta["timeframe"], signal_time_utc=placed.isoformat(), entry_ref=float(c["close"]), sl=sl, tp=None, news_class=news_class(cal, close_srv), group="METALS",
                      reason=reason, source=f"{strategy} (vendored frozen code)", payload=dict(candidate=c), ref_close=float(c["close"]), ref_feed="standard", sl_dist=sl_dist)


def from_candidate(cfg: DemoConfig, c: Candidate, cal: NewsCalendar) -> DemoSignal | None:
    scfg = cfg.strategies.get(c.strategy)
    if scfg is None:
        return None
    sig = (c.payload or {}).get("sig", {})
    note = " Demo SIMPLE S4: not only the first close beyond the range; trailing after +1R." if c.version == "v1.0-simple" else " Demo version WITHOUT the minimum ATR stop rule (the text above about frozen rules is for the other rules)." if c.version.startswith("legacy-no-min-atr") else ""
    if c.version == "legacy-no-min-atr-sr":
        note += " Also: no entry with a recent support / resistance between entry and target" + (", and the support bounce needs weak volume." if scfg.weak_volume_bounce else ".")
    if c.version == "legacy-no-min-atr-rr":
        note += " The 1.5R minimum reward is also removed."
    tp = float(sig["tp"]) if c.strategy in ("P6", "P9b") and sig.get("tp") is not None else None
    return DemoSignal(signal_id=signal_id(c.strategy, c.version, c.market, c.bar_time, c.direction), strategy=c.strategy, version=c.version, market=c.market,
                      symbol=scfg.resolve_symbol(c.market) or "", direction=c.direction, bar_time=c.bar_time, timeframe=scfg.timeframe,
                      signal_time_utc=to_utc(c.entry_server).tz_localize("UTC").isoformat(), entry_ref=c.entry_ref, sl=c.stop, tp=tp,
                      news_class=news_class(cal, c.entry_server), group=c.group, reason=reason_text(c) + note, source="frozen strategy via adapter", payload=c.payload,
                      ref_close=ref_close(c.strategy, c.market, c.bar_time)[0], ref_feed=ref_close(c.strategy, c.market, c.bar_time)[1])


class LiveData:
    """Market data for trailing stops (daily store / recent M5 bars) and for charts."""

    def __init__(self, root: Path, mt5=None):
        self.root, self.mt5 = Path(root), mt5

    def peak_since(self, trade: dict):
        import datetime as dt
        start = pd.Timestamp(trade["open_time"]).tz_convert("UTC").to_pydatetime() - dt.timedelta(minutes=10)
        rates = self.mt5.copy_rates_range(trade["symbol"], self.mt5.TIMEFRAME_M5, start, dt.datetime.now(dt.timezone.utc))
        if rates is None or len(rates) == 0:
            return None
        return float(np.max(rates["high"])) if trade["direction"] > 0 else float(np.min(rates["low"]))

    def chart_frame(self, strategy: str, market: str):
        """Recent closed bars on the strategy's own timeframe (columns time, open, high, low, close)."""
        if strategy in ("P6", "P9b"):
            return pd.read_parquet(self.root / "data" / "gold" / "M15.parquet").iloc[-90:]
        if strategy in ("S4", "S4N", "forward_h4pb", "forward_h4pb_native"):
            return pd.read_parquet(self.root / "data" / "gold" / "H4.parquet").iloc[-90:]
        return None
