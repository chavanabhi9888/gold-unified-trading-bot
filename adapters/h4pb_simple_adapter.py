"""forward_h4pb WITHOUT its two small checks (owner's request, 4 Dec 2026, demo only). NOT the tested frozen strategy.

Removed: "the H4 close is beyond the 50 EMA" and "the previous candle closed on the trend side of the 20 EMA". Kept: the daily trend filter, H4 20 EMA against 50 EMA, the candle touching the 20 EMA
and closing back, the stop (3-candle extreme + 0.25 ATR, 0.8 to 3 ATR), 3R target and 30-candle limit. See reports/h4pb_filters/REPORT.md.
The frozen files (legacy/h4pb, adapters/h4pb_adapter.py) are not changed: only the signal function is replaced in memory. Read-only. Same command line and JSON as h4pb_adapter.py."""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import h4pb_adapter as A  # noqa: E402


def simple_pullback(S):
    def ema_pullback(ctx, fast=20, slow=50):
        ef, es, c, l, h = ctx.ema(fast), ctx.ema(slow), ctx.c, ctx.l, ctx.h
        return S._two_sided(ctx, (ef > es) & (l <= ef) & (c > ef), (ef < es) & (h >= ef) & (c < ef))

    return ema_pullback


def use_simple_rules(S) -> None:
    S.FAMILIES["ema_pullback"] = (simple_pullback(S), S.FAMILIES["ema_pullback"][1], S.FAMILIES["ema_pullback"][2])


def main():
    a = sys.argv[1:]
    arg = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    if a[0] != "signals":
        raise SystemExit("unknown mode")
    data_io, S = A.load()
    use_simple_rules(S)
    frames, now = A.live_frames()
    ctx = S.Ctx("H4", frames=frames)
    cands = [dict(c, variant="simple") for c in A.candidates(S, ctx, int(arg("--lookback", 1)))]
    res = dict(mode="signals", server_now=now, last_closed_bar=str(ctx.t.iloc[-1]), bars=int(ctx.n), candidates=cands)
    Path(arg("--out")).write_text(json.dumps(res, default=A.js), encoding="utf-8")


if __name__ == "__main__":
    main()
