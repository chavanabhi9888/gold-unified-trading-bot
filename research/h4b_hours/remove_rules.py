"""Which h4b rule could be removed? 2015-2022 only, LONGER hours (what the demo now uses), 0.01 lot, one rule removed at a time. Research only: no order, nothing in the bot changes.

Rules removed: the volume filter (1.5 x average), the range-size filter (2 x H1 ATR), the 15% cost filter, and all three together. A rule would be worth removing only if it gives MORE trades and a
better average per trade (and profit factor). Not tested here: one trade per session and direction."""
import sys

import numpy as np
import pandas as pd

import compare as C

OUT = C.ROOT / "reports" / "h4b_hours" / "REMOVE_RULES.md"


def settle(cands, m5, cost_filter: bool):
    times, rows = m5.time.to_numpy(), []
    for c in cands:
        i = int(np.searchsorted(times, np.datetime64(pd.Timestamp(c["bar_time"]))))
        r = C.ns.replay("forward_h4b_native", c["side"], c["bar_time"], c["sl"], None, m5.iloc[max(i - 300, 0):i + 140].reset_index(drop=True), signal_close=c["close"] if cost_filter else None, atr=c["atr"])
        if r.state == "closed":
            rows.append(dict(bar=pd.Timestamp(c["bar_time"]), pnl=(r.exit_fill - r.entry_fill) * c["side"], r=r.r_net))
    t = pd.DataFrame(rows).sort_values("bar")
    return t[t.bar >= "2015-01-01"].reset_index(drop=True)


def main():
    S, MarketData, SessionBreakout = C.A.load()
    m1 = C.learn.load()
    m1 = m1[m1.time >= "2014-10-01"]
    m5, h1 = C.bars(m1, "5min"), C.bars(m1, "1h")
    d = MarketData(m5, h1, S)
    mod = sys.modules[SessionBreakout.__module__]
    saved = mod.VOL_MULT, mod.MAX_RANGE_H1_ATR

    def signals(vol: bool, size: bool):
        mod.VOL_MULT, mod.MAX_RANGE_H1_ATR = saved[0] if vol else 0.0, saved[1] if size else 1e9
        try:
            return C.signals(S, MarketData, SessionBreakout, d, {"london": 5.5, "new_york": 9})
        finally:
            mod.VOL_MULT, mod.MAX_RANGE_H1_ATR = saved

    variants = [("All rules (as now)", True, True, True), ("Without volume filter", False, True, True), ("Without range-size filter", True, False, True),
                ("Without cost filter", True, True, False), ("Without all three", False, False, False)]
    L = ["# h4b: removing rules one at a time, 2015-2022, longer hours, 0.01 lot", ""]
    for title, spread in (("Recorded historical spread", None), ("Constant 0.26 spread", 26)):
        x = m5.copy()
        if spread:
            x["spread"] = float(spread)
        L += [f"## {title}", "", "| rules | trades | win % | net $ | avg $ | avg R | profit factor | years positive |", "|---|---|---|---|---|---|---|---|"]
        for name, vol, size, cost in variants:
            s = C.stats(settle(signals(vol, size), x, cost))
            L.append(f"| {name} | {s['n']} | {s['win']:.1f} | {s['net']:+.0f} | {s['avg']:+.3f} | {s['r']:+.3f} | {s['pf']:.2f} | {s['pos']} of {len(s['years'])} |")
        L.append("")
    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
