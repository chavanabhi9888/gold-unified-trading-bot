"""S4 SIMPLE (owner's request, 3 Dec 2026, demo only): the frozen S4 H4 breakout WITHOUT the "first close beyond the range only" rule. NOT the tested strategy.

Every H4 close beyond the previous N candles' high / low, with the 50 EMA sloping the same way, is a signal. Stop and every other field are computed as in the frozen class; only that one condition
is gone. The frozen files (legacy/s4, adapters/s4_adapter.py) are not changed: the class is replaced in memory in the process that asks for it. Read-only.

  python s4_simple.py signals --out file.json        (gold: same JSON as s4_adapter.py signals)"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))


def simple_class(Base):
    """The frozen strategy class with the first-close-only condition removed."""
    mod = sys.modules[Base.__module__]

    class SimpleBreakout(Base):
        def generate(self, md):
            p = self.params
            h = md.h4.copy().reset_index(drop=True)
            h["atr"] = mod.atr(h, 14)
            h["ema50"] = mod.ema(h.close, 50)
            hh = h.high.shift(1).rolling(p["N"]).max()
            ll = h.low.shift(1).rolling(p["N"]).min()
            slope = h.ema50 - h.ema50.shift(p["ema_slope_bars"])
            up = (h.close > hh) & (slope > 0)
            dn = (h.close < ll) & (slope < 0)
            T = h["time"] + pd.Timedelta(minutes=240)
            from strategy.sessions import label_sessions
            sess = label_sessions(pd.DatetimeIndex(T)).to_numpy()
            rows = []
            for d, cond in ((1, up), (-1, dn)):
                for i in np.flatnonzero((cond & h.atr.notna()).to_numpy()):
                    sl = h.close.iat[i] - d * p["init_sl_atr"] * h.atr.iat[i]
                    rows.append(dict(time=T.iat[i], dir=d, sl=float(sl), entry_type="market", entry_price=float(h.close.iat[i]), expiry_min=0, strategy=f"{self.strategy_id} simple", session=sess[i],
                                     atr=float(h.atr.iat[i]), h4_bias=d, setup=f"H4 close beyond {p['N']}-bar {'high' if d == 1 else 'low'} (not only the first one)", confirmation="H4 EMA50 slope agrees",
                                     reasons=f"Donchian({p['N']}) breakout on H4|EMA50 slope agrees", invalidation=f"Price {'below' if d == 1 else 'above'} {sl:.2f}", failure_risks="Range-bound whipsaw",
                                     level_name=f"Donchian({p['N']})", level_price=float(hh.iat[i] if d == 1 else ll.iat[i])))
            return mod.finalize(rows)

    return SimpleBreakout


def main():
    import s4_adapter as A
    args = sys.argv[1:]
    if args[0] != "signals":
        raise SystemExit("unknown mode")
    mods = A.load()
    reg = mods["cand"].REGISTRY
    reg["S4_TSMOM_H4"] = simple_class(reg["S4_TSMOM_H4"])          # S4N keeps the frozen class (it is switched off in the demo)
    Path(args[args.index("--out") + 1]).write_text(json.dumps(A.cmd_signals(mods), default=A.js), encoding="utf-8")


if __name__ == "__main__":
    main()
