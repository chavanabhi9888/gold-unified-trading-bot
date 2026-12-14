"""The support / resistance levels P6 / P9b can ENTER from, and their chart patterns still waiting for a breakout, computed by the FROZEN code in legacy\\p6 (hash-checked, never modified).
Own process (the frozen modules have generic names); prints one JSON object. READ-ONLY: local gold candle store only. Used by watch_charts.py for the dashboard charts.
Usage: python p6_levels.py"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "adapters"))
sys.path.insert(0, str(ROOT))
import p6_adapter as p6  # noqa: E402

PER_SIDE = 3                      # levels shown above and below the price
MIN_GAP = 3.0                     # levels closer than this (dollars) are drawn once (the lowest timeframe wins, as in the frozen search)


def main() -> dict:
    mods = p6.setup()
    strategy, config, mt5_data, patterns, versions = mods["strategy"], mods["config"], mods["mt5_data"], None, None
    import patterns  # noqa: F811  (frozen, importable after setup)
    from versions import VERSIONS
    store = p6.load_store()

    def get_candles(symbol, tf, count):
        d = store[tf]
        return (d[d["time"] >= p6.WINDOW_START] if tf == "M15" else d).reset_index(drop=True)
    mt5_data.get_candles = get_candles
    candles = mt5_data.load_candles_until("GOLD", store["M15"]["time"].iloc[-1] + pd.Timedelta(minutes=15))
    for k, v in VERSIONS["P6"].items():
        setattr(config, k, v)
    df = candles["M15"].reset_index(drop=True)
    levels = strategy.build_levels(candles)
    i, now, price = len(df) - 1, df["time"].to_numpy()[-1], float(df["close"].iloc[-1])
    found = []
    for order, lv in enumerate(levels):
        if lv["tf"] in config.BLOCK_ENTRY_TFS:
            continue                                   # P6 / P9b never enter from these levels (they only serve as targets)
        idx = np.flatnonzero(strategy._valid(lv, now))
        for k, role in zip(idx, strategy._role(lv, idx, i)):
            found.append(dict(tf=lv["tf"], order=order, level=round(float(lv["price"][k]), 2), lo=round(float(lv["lo"][k]), 2), hi=round(float(lv["hi"][k]), 2),
                              role="resistance" if role > 0 else "support", touches=int(lv["touches"][k])))
    shown = []
    for above in (True, False):
        side = sorted((x for x in found if (x["level"] > price) == above), key=lambda x: (abs(x["level"] - price), x["order"]))
        kept = []
        for x in side:
            if all(abs(x["level"] - y["level"]) >= MIN_GAP for y in kept):
                kept.append(x)
            if len(kept) == PER_SIDE:
                break
        shown += kept
    # chart patterns waiting for their breakout: same swings and detectors as the frozen find_pattern_signals
    c, l, h = (df[k].to_numpy() for k in ("close", "low", "high"))
    prev = df["close"].shift()
    atr = pd.concat([df.high - df.low, (df.high - prev).abs(), (df.low - prev).abs()], axis=1).max(axis=1).ewm(alpha=1 / config.ATR_PERIOD, adjust=False).mean().to_numpy()
    swings, waiting = [], {}
    for conf, idx, typ, p in patterns._swing_events(df):
        if swings and swings[-1][1] == typ:
            if (typ == 1 and p <= swings[-1][2]) or (typ == -1 and p >= swings[-1][2]):
                continue
            swings[-1] = (idx, typ, p)
        else:
            swings.append((idx, typ, p))
        swings = swings[-12:]
        a = atr[conf]
        if not a > 0 or conf + config.PATTERN_WAIT < i:
            continue
        for det in patterns.DETECTORS:
            for cd in det(swings, a, conf):
                if cd["name"] not in config.PATTERNS_ACTIVE or cd["trig"][0] != "h":
                    continue
                cd["margin"] = config.PATTERN_BREAK_ATR * a
                kind, bad = cd["inval"]
                after_l, after_h = l[conf + 1:], h[conf + 1:]
                dead = bool((after_l < bad).any()) if kind == "below" else bool((after_h > bad).any())
                if dead or patterns._trigger(c, l, h, cd, len(df)) is not None:
                    continue
                buy = cd["side"] == "BUY"
                waiting[cd["name"]] = dict(name=cd["name"].replace("_", " ").title(), side=cd["side"], line=round(float(cd["trig"][1]), 2),
                                           trigger=round(float(cd["trig"][1] + (cd["margin"] if buy else -cd["margin"])), 2), cancel=round(float(bad), 2),
                                           candles_left=int(conf + config.PATTERN_WAIT - i))
    return dict(price=price, data_bar=str(df["time"].iloc[-1]), levels=sorted(shown, key=lambda x: -x["level"]), patterns=list(waiting.values()))


if __name__ == "__main__":
    print(json.dumps(main()))
