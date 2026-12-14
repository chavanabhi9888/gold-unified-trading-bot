"""Shadow-ledger support for the NATIVE ports of forward_h4b and forward_h4pb (strategies 'forward_h4b_native' and 'forward_h4pb_native').

Signals come from the vendored frozen code (adapters_runner.native_signals; forward_h4b through the live wrapper adapters/h4b_live_adapter.py). They go through the same shadow engine as every other strategy
(news class, sizing). Each signal is settled by replaying the FROZEN backtest engine of its strategy on closed Standard-terminal candles (see replay): forward_h4b_native reproduces
scalp_system.backtest.engine (spread + 0.10 slippage on entry and stop, R measured from the effective fill, ROLLOVER / TIME / MAXHOLD exits, 15% cost filter) and forward_h4pb_native reproduces
research_v2.engine (spread on entry, 30-candle horizon). tests/test_native_shadow.py checks the replay against the frozen engine trade by trade, so shadow R is comparable with the frozen backtest figures.

Differences from the live demo, by design: no live drift check, and the demo's stops are real broker fills. Concurrent positions are allowed (demo phase): a signal that arrives while another is open
is recorded and tracked like any other (the frozen backtests take one position at a time; the live bots do not). No order is ever sent from here."""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from .adapters_runner import GOLD_CONTRACT, GOLD_LOT, native_signals
from .lock import FileLock, run_child
from .shadow_engine import Candidate, process_candidates
from .store import Ledger

ROOT = Path(__file__).resolve().parent.parent
NATIVE = {"forward_h4b_native": dict(key="h4b", version="H4b-native", tf="M5", minutes=5, lookback=12, candles=8000),
          "forward_h4pb_native": dict(key="h4pb", version="H4PB-native", tf="H4", minutes=240, lookback=3, candles=400)}
RR = 3.0
H4B_COST_MAX, H4B_COST_EXTRA, H4B_SLIP = 0.15, 0.20, 0.10      # frozen: (spread + 0.10 entry + 0.10 stop slippage) / stop <= 15%; 0.10 adverse on market entries and stop exits
H4B_TIME_BARS, H4B_MAXHOLD_BARS, H4B_TIME_MFE_R = 12, 96, 1.0
H4B_FLAT_BUFFER, H4B_BLOCK_MINUTES, H4B_BREAK_GAP = 5, 30, 55  # minutes: flat when a candle closes within 5 of the 00:00 rollover; no entry in the last 30; a gap of 55+ is a market break
H4PB_BARS = 30


class AllowConcurrent:
    """Demo phase: several positions of the same strategy may be open together, so the engine's one-open-per-strategy check is switched off (the risk caps are off too, see groups.ENFORCE_CAPS)."""

    def __init__(self, ledger: Ledger):
        self._l = ledger

    def open_exists(self, strategy: str, market: str) -> bool:
        return False

    def __getattr__(self, name):
        return getattr(self._l, name)


def candidates_from_result(strategy: str, res: dict) -> list[tuple[Candidate, dict]]:
    """Adapter JSON -> (engine candidate, raw adapter row) pairs."""
    meta = NATIVE[strategy]
    out = []
    for c in res["candidates"]:
        d = int(c["side"])
        bar = pd.Timestamp(c["bar_time"])
        entry = float(c["close"])
        stop = float(c["sl"]) if strategy == "forward_h4b_native" else entry - d * float(c["sl_dist"])
        payload = dict(raw=c, strategy=strategy, tf=meta["tf"])
        note = (f"{c.get('session')} session range breakout {'up' if d > 0 else 'down'}" if strategy == "forward_h4b_native" else "H4 EMA20/50 pullback with the D1 trend")
        out.append((Candidate(strategy, meta["version"], "GOLD", "METALS", d, str(bar), bar + pd.Timedelta(minutes=meta["minutes"]), entry, stop, abs(entry - stop) * GOLD_CONTRACT, *GOLD_LOT,
                              payload=payload, note=note), c))
    return out


def collect(ledger: Ledger, cal, strategy: str, equity: float, risk_pct: float) -> str:
    """Signals of the last few closed bars from the vendored frozen code -> shadow ledger. The caller holds work/mt5.lock."""
    meta = NATIVE[strategy]
    res = native_signals(meta["key"], meta["lookback"])
    pairs = candidates_from_result(strategy, res)
    o = process_candidates(AllowConcurrent(ledger), [c for c, _ in pairs], equity, risk_pct, cal)       # the frozen cost filter needs the entry candle's spread: it is applied when the signal is settled
    return f"{len(pairs)} candidates in the last {meta['lookback']} bars, {len(o.new)} new, {len(o.blocked)} blocked, {o.duplicates} already logged"


# ------------------------------------------------------------------------------------------------ settlement (pure, unit-tested)
@dataclass
class Replay:
    state: str                    # closed | open | pending | missing | rejected
    entry_time: str | None = None
    exit_time: str | None = None
    entry_fill: float | None = None
    exit_fill: float | None = None
    bars_held: int = 0
    r_price: float | None = None
    r_net: float | None = None
    rule: str = ""
    unrealised_r: float | None = None


def _spread_eff(candles: pd.DataFrame, point: float) -> pd.Series:
    """Frozen cost model: the candle's recorded spread in price units, a zero is replaced by the last real one (causal)."""
    sp = candles["spread"].astype(float).where(candles["spread"] > 0).ffill().fillna(0.25 / point) * point
    return sp


def replay(strategy: str, direction: int, signal_bar: str, stop: float | None, sl_dist: float | None, candles: pd.DataFrame, point: float = 0.01,
           signal_close: float | None = None, atr: float | None = None) -> Replay:
    """Replays the FROZEN engine of the strategy on closed candles (columns time = candle OPEN in server time, open, high, low, close, spread in points), ascending.
    forward_h4b_native = scalp_system.backtest.engine.simulate_trade, exit mode B (verified trade by trade, tests/test_native_shadow.py):
        BUY fills at open + spread + 0.10, SELL at open - spread - 0.10 (bid chart); the SELL stop is stop - spread; R = 1 is the distance from that fill to the stop;
        target 3R; the stop exits 0.10 beyond the stop level; stop first when one candle touches both; after each candle: ROLLOVER (candle closing 23:55 or later, or a gap of 55+ minutes after it),
        TIME (12 candles and the best excursion below 1R), MAXHOLD (96 candles), all at the candle's close. No entry in the last 30 minutes before the rollover; 15% cost filter on the signal.
    forward_h4pb_native = research_v2.engine.outcomes with RR 3 and a 30-candle horizon: BUY fills at open + spread, SELL at open - spread, R = 1 is the signal's stop distance from the fill,
        stop first, target 3R, exit at the close of the 30th candle. No slippage, no other cost."""
    meta = NATIVE[strategy]
    step = pd.Timedelta(minutes=meta["minutes"])
    entry_at = pd.Timestamp(signal_bar) + step
    if len(candles) and candles["time"].iloc[0] > entry_at:
        return Replay("missing")           # older than the candles that can be fetched: it can no longer be settled
    sp_all = _spread_eff(candles, point)
    keep = candles["time"] >= entry_at
    c = candles[keep].reset_index(drop=True)
    sp = sp_all[keep].reset_index(drop=True)
    if len(c) == 0 or c["time"].iloc[0] != entry_at:
        return Replay("pending")          # the entry candle is not in the data yet (or is missing)
    d = direction
    t0 = c["time"].iloc[0]
    h4b = strategy == "forward_h4b_native"
    S = float(sp.iloc[0])
    o0 = float(c["open"].iloc[0])
    if h4b:
        close_min = t0.hour * 60 + t0.minute + meta["minutes"]
        if (1440 - close_min) % 1440 < H4B_BLOCK_MINUTES:
            return Replay("rejected", rule="entry blocked: last 30 minutes before the daily rollover")
        if signal_close is not None and (S + H4B_COST_EXTRA) / max(abs(signal_close - float(stop)), 1e-9) > H4B_COST_MAX:
            return Replay("rejected", rule=f"15% cost filter: ({S:.2f} + {H4B_COST_EXTRA:.2f}) is {100 * (S + H4B_COST_EXTRA) / max(abs(signal_close - float(stop)), 1e-9):.1f}% of the stop")
        fill = o0 + d * (S + H4B_SLIP)
        sl = float(stop) if d > 0 else float(stop) - S
        risk = (fill - sl) if d > 0 else (sl - fill)
        if risk <= 0 or (atr is not None and risk < 0.05 * atr):
            return Replay("rejected", rule="non-positive or degenerate risk")
    else:
        fill = o0 + d * S
        risk = float(sl_dist)
        sl = fill - d * risk
    tp = fill + d * RR * risk
    best, n = 0.0, len(c)
    for k in range(n):
        hi, lo, cl = float(c["high"].iloc[k]), float(c["low"].iloc[k]), float(c["close"].iloc[k])
        t_close = c["time"].iloc[k] + step
        held = k + 1
        px, rule = None, ""
        if (d > 0 and lo <= sl) or (d < 0 and hi >= sl):                                  # stop first
            px, rule = (sl - d * H4B_SLIP if h4b else sl), "stop"
        elif (d > 0 and hi >= tp) or (d < 0 and lo <= tp):
            px, rule = tp, "target"
        if px is None:
            best = max(best, ((hi - fill) if d > 0 else (fill - lo)) / risk)
            if h4b:
                close_min = t_close.hour * 60 + t_close.minute
                gap = (c["time"].iloc[k + 1] - t_close) >= pd.Timedelta(minutes=H4B_BREAK_GAP) if k + 1 < n else False
                if (1440 - close_min) % 1440 <= H4B_FLAT_BUFFER or gap:
                    px, rule = cl, "ROLLOVER"
                elif held >= H4B_TIME_BARS and best < H4B_TIME_MFE_R:
                    px, rule = cl, "TIME"
                elif held >= H4B_MAXHOLD_BARS:
                    px, rule = cl, "MAXHOLD"
            elif held >= H4PB_BARS:
                px, rule = cl, "TIME30"
        if px is not None:
            r = (px - fill) * d / risk
            return Replay("closed", str(t0), str(t_close), fill, float(px), held, r, r, rule)
    last = float(c["close"].iloc[-1])
    return Replay("open", str(t0), None, fill, None, n, None, None, "", unrealised_r=(last - fill) * d / risk)


def fetch_candles(tf: str, n: int, timeout: int = 300) -> tuple[pd.DataFrame, float]:
    """Closed candles from the Standard terminal in a child process, under the MT5 lock."""
    import sys
    import tempfile
    with FileLock(ROOT / "work" / "mt5.lock", wait_s=180, ttl_s=1200):
        with tempfile.TemporaryDirectory(dir=str(ROOT / "work")) as td:
            out = Path(td) / "c.json"
            r = run_child([sys.executable, "-I", str(ROOT / "scripts" / "native_candles.py"), tf, str(n), "--out", str(out)], timeout=timeout)
            if r.returncode != 0 or not out.exists():
                raise RuntimeError(f"native_candles {tf} failed (exit {r.returncode}): {(r.stderr or r.stdout)[-300:].strip()}")
            j = json.loads(out.read_text(encoding="utf-8"))
    d = pd.DataFrame(j["candles"], columns=["time", "open", "high", "low", "close", "spread", "tick_volume"])
    d["time"] = pd.to_datetime(d["time"])
    return d, float(j["point"])


def settle(ledger: Ledger, fetch=fetch_candles) -> dict:
    out = {"closed": 0, "open": 0, "pending": 0, "missing": 0, "rejected": 0}
    for strategy, meta in NATIVE.items():
        rows = ledger.shadow_signals(strategy)
        if not rows:
            continue
        candles, point = fetch(meta["tf"], meta["candles"])
        for s in rows:
            raw = json.loads(s["payload"])["raw"]
            r = replay(strategy, int(s["direction"]), s["bar_time"], raw.get("sl"), raw.get("sl_dist"), candles, point, raw.get("close"), raw.get("atr"))
            if r.state == "rejected":
                ledger.update_signal(s["signal_id"], status="blocked", signal_class="REJECTED_BY_FROZEN_RULE", portfolio_status=None, block_reason=r.rule)
                out["rejected"] += 1
            elif r.state == "closed":
                ok = ledger.save_shadow_result(signal_id=s["signal_id"], market=s["market"], direction=s["direction"], entry_time=r.entry_time, exit_time=r.exit_time, entry_fill=r.entry_fill,
                                               exit_fill=r.exit_fill, bars_held=r.bars_held, r_price=r.r_price, r_swap=0.0, r_net=r.r_net, risk_usd=s["risk_usd"],
                                               pnl_usd=r.r_net * (s["risk_usd"] or 0.0), recorded_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"))
                ledger.set_status(s["signal_id"], "closed", f"{r.rule} after {r.bars_held} candles")
                out["closed"] += int(ok)
            elif r.state == "open":
                ledger.set_status(s["signal_id"], "open")
                out["open"] += 1
            elif r.state == "missing":
                out["missing"] += 1
                ledger.log_event("settle_native", "WARN", f"{strategy} signal {s['signal_id']} (bar {s['bar_time']}) is older than the candle window and cannot be settled")
                ledger.update_signal(s["signal_id"], status="blocked", signal_class="UNSETTLED", portfolio_status=None,        # recorded once, then left alone (it would otherwise warn on every run, forever)
                                     block_reason="could not be settled: its candles are older than the fetched window")
            else:
                out["pending"] += 1
    return out
