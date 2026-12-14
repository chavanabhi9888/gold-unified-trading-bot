"""h4pb: which filter is unnecessary, and what limits big losses. 2015-2022 gold H4 / D1 (from M1). Research only: no order, nothing in the bot changes.

Frozen rule (legacy/h4pb ema_pullback 20/50, D1 alignment): daily trend filter; H4 EMA20 above EMA50 and close above EMA50; the previous close above its EMA20; the candle touches EMA20 and closes
back above it (SELL mirrored). Stop = 3-candle extreme + 0.25 ATR, kept between 0.8 and 3 ATR; target 3 x stop; 30-candle limit. One filter is removed (or the stop cap changed) at a time.
Each signal counted alone. Costs: 0.26 spread + 0.10 slippage on entry and stop exits. 0.01 lot."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "research" / "ma_learn_m1"), str(ROOT / "legacy" / "h4pb")]
import learn  # noqa: E402
import strategies as S  # noqa: E402

OUT = ROOT / "reports" / "h4pb_filters" / "REPORT.md"


def bars(m1, rule):
    return m1.set_index("time").resample(rule).agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna().reset_index().rename(columns={"volume": "tick_volume"})


def run(ctx, d1_filter=True, h4_close=True, prev=True, cap=3.0, rr=3.0):
    ef, es, c, l, h = ctx.ema(20), ctx.ema(50), ctx.c, ctx.l, ctx.h
    up, dn = ef > es, ef < es
    if h4_close:
        up, dn = up & (c > es), dn & (c < es)
    buy, sell = up & (l <= ef) & (c > ef), dn & (h >= ef) & (c < ef)
    if prev:
        pc, pe = np.r_[c[0], c[:-1]], np.r_[ef[0], ef[:-1]]
        buy, sell = buy & (pc > pe), sell & (pc < pe)
    lo, hi = pd.Series(l).rolling(3).min().to_numpy(), pd.Series(h).rolling(3).max().to_numpy()
    sl_b, sl_s = (c - lo) + 0.25 * ctx.atr, (hi - c) + 0.25 * ctx.atr
    trend = ctx.htf_trend("D1")
    rows = []
    for side, mask, sl in ((1, buy, sl_b), (-1, sell, sl_s)):
        for i in np.flatnonzero(mask):
            if i < S.WARMUP or i + 1 >= ctx.n or not (np.isfinite(sl[i]) and sl[i] > 0) or (d1_filter and trend[i] != side):
                continue
            risk = float(np.clip(sl[i], 0.8 * ctx.atr[i], cap * ctx.atr[i]))
            fill = ctx.o[i + 1] + side * 0.10 + (0.26 if side > 0 else 0.0)
            stop, target = fill - side * risk, fill + side * rr * risk
            px = None
            for k in range(i + 1, min(i + 31, ctx.n)):
                ex = 0.0 if side > 0 else 0.26
                if (side > 0 and ctx.l[k] <= stop) or (side < 0 and ctx.h[k] + ex >= stop):
                    px = stop - side * 0.10
                    break
                if (side > 0 and ctx.h[k] >= target) or (side < 0 and ctx.l[k] + ex <= target):
                    px = target
                    break
            if px is None:
                px = ctx.c[min(i + 30, ctx.n - 1)] + (0.0 if side > 0 else 0.26)
            rows.append(dict(t=ctx.t.iat[i], pnl=(px - fill) * side, r=(px - fill) * side / risk))
    return pd.DataFrame(rows).sort_values("t").reset_index(drop=True)


def main():
    m1 = learn.load()
    frames = {"H4": bars(m1, "4h"), "D1": bars(m1, "1D")}
    ctx = S.Ctx("H4", frames=frames)
    variants = [("As now", {}), ("Without daily trend filter", dict(d1_filter=False)), ("Without 'H4 close beyond 50 EMA'", dict(h4_close=False)), ("Without 'previous close' check", dict(prev=False)),
                ("Without the two small checks", dict(h4_close=False, prev=False)), ("Max stop 2 x ATR (now 3)", dict(cap=2.0)), ("Max stop 1.5 x ATR", dict(cap=1.5)),
                ("Without two small checks + max stop 2 ATR", dict(h4_close=False, prev=False, cap=2.0))]
    L = ["# h4pb filters, 2015-2022, 0.01 lot", "", __doc__, "", "| version | trades | win % | total $ | average R | profit factor | worst loss $ | average loss $ | years positive |", "|---|---|---|---|---|---|---|---|---|"]
    for name, kw in variants:
        t = run(ctx, **kw)
        t = t[t.t >= "2015-01-01"]
        years = t.groupby(t.t.dt.year).pnl.sum()
        L.append(f"| {name} | {len(t)} | {100 * (t.pnl > 0).mean():.1f} | {t.pnl.sum():+.0f} | {t.r.mean():+.3f} | {t.pnl[t.pnl > 0].sum() / -t.pnl[t.pnl < 0].sum():.2f} | {t.pnl.min():.1f} | {t.pnl[t.pnl < 0].mean():.2f} | {(years > 0).sum()} of {len(years)} |")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L[5:]))


if __name__ == "__main__":
    main()
