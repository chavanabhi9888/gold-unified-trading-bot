"""Native adapter for forward_h4pb (frozen hypothesis H4-EMA-PB: H4 EMA20/50 pullback with the D1 trend). Runs the FROZEN research code in legacy/h4pb (byte-identical copy, hash-checked every run) in its own process.
Only the signal code is vendored; the glue below is the same three lines the frozen bot uses (strategies.Ctx -> strategies.generate -> last-closed-bar test).

  python h4pb_adapter.py signals [--lookback N] --out y.json         live: closed H4 / D1 candles from the Standard terminal (read-only), signals of the last N closed H4 bars (default 1)
  python h4pb_adapter.py history --raw DIR --out y.json              every signal of the research CSVs (for the parity tests); DIR holds H4.csv.gz / D1.csv.gz
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
LEGACY = ROOT / "legacy" / "h4pb"
STD_TERMINAL = "C:/Program Files/XMTrading MT5/terminal64.exe"
SYMBOL = "GOLD"
FAM, PARAMS, ALIGN = "ema_pullback", dict(fast=20, slow=50), "D1"        # the frozen configuration
H4_BARS, D1_BARS = 6000, 2000                                              # the frozen bot's window sizes
TFMIN = {"H4": 240, "D1": 1440}


def verify_frozen():
    man = json.loads((LEGACY / "MANIFEST.json").read_text(encoding="utf-8"))["files"]
    for rel, h in man.items():
        if hashlib.sha256((LEGACY / rel).read_bytes()).hexdigest() != h:
            raise SystemExit(f"FROZEN CODE CHANGED: {rel} does not match its manifest hash - refusing to run")
    extra = {p.relative_to(LEGACY).as_posix() for p in LEGACY.rglob("*.py")} - set(man)
    if extra:
        raise SystemExit(f"unexpected files in legacy/h4pb: {sorted(extra)}")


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
    import data_io
    import strategies as S
    return data_io, S


def candidates(S, ctx, lookback):
    idx, side, sl = S.generate(ctx, FAM, PARAMS, ALIGN)
    out = []
    for i, sd, d in zip(idx, side, sl):
        if i >= ctx.n - lookback:
            out.append(dict(bar_time=str(ctx.t.iloc[i]), bar_close=str(ctx.t.iloc[i] + pd.Timedelta(minutes=240)), side=int(sd), sl_dist=float(d), close=float(ctx.c[i]), atr=float(ctx.atr[i]), idx=int(i)))
    return out


def live_frames():
    import MetaTrader5 as mt5
    if not mt5.initialize(path=STD_TERMINAL, timeout=30000):
        raise SystemExit(f"terminal not reachable: {mt5.last_error()}")
    try:
        mt5.symbol_select(SYMBOL, True)
        now = pd.Timestamp(mt5.symbol_info_tick(SYMBOL).time, unit="s")
        out = {}
        for tf, code, n in (("H4", mt5.TIMEFRAME_H4, H4_BARS), ("D1", mt5.TIMEFRAME_D1, D1_BARS)):
            rates = mt5.copy_rates_from_pos(SYMBOL, code, 0, n)    # noqa: bar-limit (the frozen strategy's own window, fixed by its plan)
            if rates is None or len(rates) < 500:
                raise SystemExit(f"no {tf} data: {mt5.last_error()}")
            d = pd.DataFrame(rates)
            d["time"] = pd.to_datetime(d["time"], unit="s")
            d = d[["time", "open", "high", "low", "close", "tick_volume"]]
            out[tf] = d[d["time"] + pd.Timedelta(minutes=TFMIN[tf]) <= now].reset_index(drop=True)      # closed candles only
        return out, str(now)
    finally:
        mt5.shutdown()


def main():
    a = sys.argv[1:]
    mode = a[0]
    arg = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    data_io, S = load()
    if mode == "signals":
        frames, now = live_frames()
        ctx = S.Ctx("H4", frames=frames)
        res = dict(mode="signals", server_now=now, last_closed_bar=str(ctx.t.iloc[-1]), bars=int(ctx.n), candidates=candidates(S, ctx, int(arg("--lookback", 1))))
    elif mode == "history":
        data_io.RAW = arg("--raw")
        ctx = S.Ctx("H4")
        res = dict(mode="history", bars=int(ctx.n), candidates=candidates(S, ctx, ctx.n))
    else:
        raise SystemExit("unknown mode")
    Path(arg("--out")).write_text(json.dumps(res, default=js), encoding="utf-8")


if __name__ == "__main__":
    main()
