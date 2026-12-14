"""
Combined P6 + P9b strategy (rules declared BEFORE any combined result was seen).

Both configs are evaluated on the same candles/levels (versions.VERSIONS), then merged:
  R1  P6 and P9b signal on the same candle, same side  -> ONE trade, P9b's entry/SL/TP, tag "P6+P9b"
  R2  same candle, opposite sides                      -> skip both (conflict)
  R3  only one of them signals                         -> that signal, tagged "P6" or "P9b"
  R4  one trade at a time overall (shared slot, as in backtest.simulate / MAX_OPEN_TRADES=1)
"""
import config
import strategy
from versions import VERSIONS


def _run(key, df, levels, spread, h1, htf):
    saved = {k: getattr(config, k) for k in VERSIONS[key]}
    for k, v in VERSIONS[key].items():
        setattr(config, k, v)
    try:
        return strategy.find_signals(df, levels, spread, h1, htf)
    finally:
        for k, v in saved.items():
            setattr(config, k, v)


def combined_signals(df, levels, spread, h1=None, htf=None):
    p6 = {s["index"]: s for s in _run("P6", df, levels, spread, h1, htf)}
    p9 = {s["index"]: s for s in _run("P9b", df, levels, spread, h1, htf)}
    out = []
    for i in sorted(set(p6) | set(p9)):
        a, b = p6.get(i), p9.get(i)
        if a and b:
            if a["side"] != b["side"]:
                continue                                   # R2
            s = dict(b); s["strategy"] = "P6+P9b"          # R1
        else:
            s = dict(a or b); s["strategy"] = "P6" if a else "P9b"   # R3
        out.append(s)
    return out
