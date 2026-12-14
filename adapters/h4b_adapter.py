"""Native adapter for forward_h4b (frozen H4b session breakout: London 07:00-08:00 UTC and New York 13:30-14:30 UTC ranges, M5 close beyond the range with tick volume > 1.5 x its 20-candle mean, one trade per session
per direction, stop = opposite side of the range or 1.5 x ATR(14), skipped when the range exceeds 2 x H1 ATR). Runs the FROZEN scalp_system code in legacy/h4b (byte-identical copy, hash-checked every run) in its own
process. Only the strategy and its minimal dependencies are vendored; the bot's execution code is not. The glue is the same as the frozen bot's: MarketData(M5, H1, settings) -> SessionBreakout.generate -> last-closed-bar test.

  python h4b_adapter.py signals [--lookback N] --out y.json       live: closed M5 / H1 candles from the Standard terminal (read-only), signals of the last N closed M5 bars (default 1)
  python h4b_adapter.py history --raw DIR --out y.json            every signal of the research CSVs (parity tests); DIR holds M5.csv.gz / H1.csv.gz
"""
import hashlib
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
LEGACY = ROOT / "legacy" / "h4b"
STD_TERMINAL = "C:/Program Files/XMTrading MT5/terminal64.exe"
SYMBOL = "GOLD"
M5_BARS, H1_BARS = 8000, 1500                                              # the frozen bot's window sizes
TFMIN = {"M5": 5, "H1": 60}
PAT = re.compile(r"^(\w+) range breakout (up|down) \(range ([\d.]+)-([\d.]+)\)")


def verify_frozen():
    man = json.loads((LEGACY / "MANIFEST.json").read_text(encoding="utf-8"))["files"]
    for rel, h in man.items():
        if hashlib.sha256((LEGACY / rel).read_bytes()).hexdigest() != h:
            raise SystemExit(f"FROZEN CODE CHANGED: {rel} does not match its manifest hash - refusing to run")
    extra = {p.relative_to(LEGACY).as_posix() for p in LEGACY.rglob("*") if p.is_file() and p.suffix in (".py", ".yaml")} - set(man)
    if extra:
        raise SystemExit(f"unexpected files in legacy/h4b: {sorted(extra)}")


def js(x):
    if isinstance(x, (pd.Timestamp, np.datetime64)):
        return str(pd.Timestamp(x))
    if isinstance(x, np.floating):
        return float(x)
    if isinstance(x, np.integer):
        return int(x)
    if isinstance(x, float) and x != x:
        return None
    return x


def load():
    verify_frozen()
    sys.path.insert(0, str(LEGACY))
    from scalp_system.config.settings import load_settings
    from scalp_system.strategies.base import MarketData
    from scalp_system.strategies.session_breakout import SessionBreakout
    return load_settings(), MarketData, SessionBreakout


def candidates(sigs, d, lookback):
    out = []
    for g in sigs:
        if g.idx >= d.n - lookback:
            m = PAT.match(g.reason)
            out.append(dict(bar_time=str(g.time), bar_close=str(pd.Timestamp(g.time) + pd.Timedelta(minutes=5)), side=int(g.side), sl=float(g.sl), close=float(d.c[g.idx]), atr=float(d.atr[g.idx]),
                            bar_spread=float(d.spread[g.idx]), reason=g.reason, session=(m.group(1) if m else None), range_low=(float(m.group(3)) if m else None), range_high=(float(m.group(4)) if m else None), idx=int(g.idx)))
    return out


def live_frames():
    import MetaTrader5 as mt5
    if not mt5.initialize(path=STD_TERMINAL, timeout=30000):
        raise SystemExit(f"terminal not reachable: {mt5.last_error()}")
    try:
        mt5.symbol_select(SYMBOL, True)
        now = pd.Timestamp(mt5.symbol_info_tick(SYMBOL).time, unit="s")
        out = {}
        for tf, code, n in (("M5", mt5.TIMEFRAME_M5, M5_BARS), ("H1", mt5.TIMEFRAME_H1, H1_BARS)):
            r = mt5.copy_rates_from_pos(SYMBOL, code, 0, n)         # noqa: bar-limit (the frozen strategy's own window, fixed by its plan)
            if r is None or len(r) < 500:
                raise SystemExit(f"no {tf} data: {mt5.last_error()}")
            d = pd.DataFrame(r)
            d["time"] = pd.to_datetime(d["time"], unit="s")
            d = d[["time", "open", "high", "low", "close", "tick_volume", "spread"]]
            out[tf] = d[d["time"] + pd.Timedelta(minutes=TFMIN[tf]) <= now].reset_index(drop=True)      # closed candles only
        return out, str(now)
    finally:
        mt5.shutdown()


def main():
    a = sys.argv[1:]
    mode = a[0]
    arg = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    S, MarketData, SessionBreakout = load()
    if mode == "signals":
        frames, now = live_frames()
        d = MarketData(frames["M5"], frames["H1"], S)
        sigs = SessionBreakout(S).generate(d)
        res = dict(mode="signals", server_now=now, last_closed_bar=str(d.t.iloc[-1]), bars=int(d.n), candidates=candidates(sigs, d, int(arg("--lookback", 1))))
    elif mode == "history":
        raw = Path(arg("--raw"))
        m5 = pd.read_csv(raw / "M5.csv.gz", parse_dates=["time"]).sort_values("time").reset_index(drop=True)
        h1 = pd.read_csv(raw / "H1.csv.gz", parse_dates=["time"]).sort_values("time").reset_index(drop=True)
        s5 = S.model_copy(deep=True)
        s5.data.entry_tf, s5.data.htf_tf = "M5", "H1"
        d = MarketData(m5, h1, s5)
        sigs = SessionBreakout(s5).generate(d)
        res = dict(mode="history", bars=int(d.n), candidates=candidates(sigs, d, d.n))
    else:
        raise SystemExit("unknown mode")
    Path(arg("--out")).write_text(json.dumps(res, default=js), encoding="utf-8")


if __name__ == "__main__":
    main()
