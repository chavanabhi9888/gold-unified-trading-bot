"""h4pb (demo simple rules): fixed stop and target against the owner's step trailing, 2015-2022. Research only.
Steps: at 30% of the way to the target the stop goes to the entry; every further 30% moves it up one step. 'with S/R': after the first step the stop may also sit just beyond a passed H4 turning
point, and once the stop is at least at the entry the target moves to the next turning point (or +1R) when price comes within 0.25R of it. The trailing is updated at H4 closes here
(the bot updates every minute: its stops will act sooner)."""
import numpy as np
import pandas as pd
from compare import S, bars, learn


def trades(ctx, mode):
    ef, es, c, l, h, a = ctx.ema(20), ctx.ema(50), ctx.c, ctx.l, ctx.h, ctx.atr
    buy, sell = (ef > es) & (l <= ef) & (c > ef), (ef < es) & (h >= ef) & (c < ef)
    lo, hi = pd.Series(l).rolling(3).min().to_numpy(), pd.Series(h).rolling(3).max().to_numpy()
    trend = ctx.htf_trend("D1")
    piv_l = pd.Series(l) == pd.Series(l).rolling(7, center=True).min()
    piv_h = pd.Series(h) == pd.Series(h).rolling(7, center=True).max()
    rows = []
    for side, mask, sl_raw in ((1, buy, (c - lo) + 0.25 * a), (-1, sell, (hi - c) + 0.25 * a)):
        for i in np.flatnonzero(mask):
            if i < S.WARMUP or i + 1 >= ctx.n or not sl_raw[i] > 0 or trend[i] != side:
                continue
            risk = float(np.clip(sl_raw[i], 0.8 * a[i], 3 * a[i]))
            fill = ctx.o[i + 1] + side * 0.10 + (0.26 if side > 0 else 0.0)
            stop, target, best, px = fill - side * risk, fill + side * 3 * risk, fill, None
            step = 0.9 * risk
            for k in range(i + 1, min(i + 31, ctx.n)):
                ex = 0.0 if side > 0 else 0.26
                if (side > 0 and l[k] <= stop) or (side < 0 and h[k] + ex >= stop):
                    px = stop - side * 0.10
                    break
                if (side > 0 and h[k] >= target) or (side < 0 and l[k] + ex <= target):
                    px = target
                    break
                if mode == "fixed":
                    continue
                best = max(best, h[k]) if side > 0 else min(best, l[k] + ex)
                n = int(side * (best - fill) / step + 1e-9)
                if n < 1:
                    continue
                new = fill + side * (n - 1) * step
                price = c[k] + ex
                if mode == "steps+sr":
                    j0 = max(k - 300, 0)
                    window = (l if side > 0 else h)[j0:k - 2]
                    flags = (piv_l if side > 0 else piv_h).to_numpy()[j0:k - 2]
                    lv = window[flags]
                    lv = lv[side * (price - lv) > 0.5 * risk]
                    if len(lv):
                        cand = (lv.max() if side > 0 else lv.min()) - side * 0.1 * risk
                        new = max(new, cand) if side > 0 else min(new, cand)
                    if side * (stop - fill) >= -1e-9 and side * (target - price) <= 0.25 * risk:
                        ahead = (h if side > 0 else l)[j0:k - 2][(piv_h if side > 0 else piv_l).to_numpy()[j0:k - 2]]
                        ahead = ahead[side * (ahead - target) > 0.35 * risk]
                        target = (ahead.min() - 0.1 * risk if side > 0 else ahead.max() + 0.1 * risk) if len(ahead) else target + side * risk
                if side * (new - stop) > 0:
                    stop = new
                    if side * (price - stop) <= 0:
                        px = price
                        break
            if px is None:
                px = c[min(i + 30, ctx.n - 1)] + (0.0 if side > 0 else 0.26)
            rows.append(dict(t=ctx.t.iat[i], pnl=(px - fill) * side, r=(px - fill) * side / risk))
    return pd.DataFrame(rows).sort_values("t")


m1 = learn.load()
ctx = S.Ctx("H4", frames={"H4": bars(m1, "4h"), "D1": bars(m1, "1D")})
print("| exit | trades | win % | total $ | average R | profit factor | average win $ | average loss $ | years positive |")
print("|---|---|---|---|---|---|---|---|---|")
for name, mode in (("Fixed stop and 3R target (before)", "fixed"), ("Step trailing only", "steps"), ("Step trailing + S/R + moving target", "steps+sr")):
    t = trades(ctx, mode)
    t = t[t.t >= "2015-01-01"]
    y = t.groupby(t.t.dt.year).pnl.sum()
    print(f"| {name} | {len(t)} | {100 * (t.pnl > 0).mean():.1f} | {t.pnl.sum():+.0f} | {t.r.mean():+.3f} | {t.pnl[t.pnl > 0].sum() / -t.pnl[t.pnl < 0].sum():.2f} | {t.pnl[t.pnl > 0].mean():.2f} | {t.pnl[t.pnl < 0].mean():.2f} | {(y > 0).sum()} of {len(y)} |")
