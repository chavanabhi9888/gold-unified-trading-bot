"""Extra look, NOT part of the verdict in PLAN.md: the same OLD / NEW / ADDED signals with the 15% cost filter switched off, so there are more trades to compare. Costs are still charged."""
import numpy as np
import pandas as pd

import compare as C


def settle_all(cands, m5):
    times, rows = m5.time.to_numpy(), []
    for c in cands:
        i = int(np.searchsorted(times, np.datetime64(pd.Timestamp(c["bar_time"]))))
        r = C.ns.replay("forward_h4b_native", c["side"], c["bar_time"], c["sl"], None, m5.iloc[max(i - 300, 0):i + 140].reset_index(drop=True), signal_close=None, atr=c["atr"])
        if r.state == "closed":
            rows.append(dict(bar=pd.Timestamp(c["bar_time"]), pnl=(r.exit_fill - r.entry_fill) * c["side"], r=r.r_net))
    t = pd.DataFrame(rows).sort_values("bar")
    return t[t.bar >= "2015-01-01"].reset_index(drop=True)


S, MarketData, SessionBreakout = C.A.load()
m1 = C.learn.load()
m1 = m1[m1.time >= "2014-10-01"]
m5, h1 = C.bars(m1, "5min"), C.bars(m1, "1h")
d = MarketData(m5, h1, S)
old = C.signals(S, MarketData, SessionBreakout, d, {"london": 3, "new_york": 3})
new = C.signals(S, MarketData, SessionBreakout, d, {"london": 5.5, "new_york": 9})
keys = {(c["bar_time"], c["side"], c["session"]) for c in old}
added = [c for c in new if (c["bar_time"], c["side"], c["session"]) not in keys]
for title, spread in (("recorded spread", None), ("constant 0.26 spread", 26)):
    x = m5.copy()
    if spread:
        x["spread"] = float(spread)
    print(f"--- no cost filter, {title}")
    for name, cands in (("OLD", old), ("NEW", new), ("ADDED", added)):
        s = C.stats(settle_all(cands, x))
        print(f"{name:6s} trades {s['n']:5d} | win {s['win']:.1f}% | net {s['net']:+8.0f} $ | avg {s['avg']:+.3f} | avg R {s['r']:+.3f} | PF {s['pf']:.2f} | years positive {s['pos']} of {len(s['years'])}")
