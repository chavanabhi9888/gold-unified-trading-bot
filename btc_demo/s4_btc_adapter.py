"""Runs the FROZEN S4 (legacy/s4, byte-identical, hash-checked by adapters/s4_adapter.py) on the BTCUSD H4 store, in its own process (the legacy modules collide with other module names).
Read-only. Usage: python s4_btc_adapter.py signals --store X.parquet --lookback N --out y.json     (signals of the last N closed H4 bars)"""
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "adapters"))
import s4_adapter as s4  # noqa: E402  (frozen glue: load() verifies the manifest hashes, PARAMS, js())


def main():
    a = sys.argv[1:]
    arg = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    if a[0] != "signals":
        raise SystemExit("unknown mode")
    mods = s4.load()
    h4 = pd.read_parquet(arg("--store")).reset_index(drop=True)
    md = s4.make_market_data(mods, h4)
    cls = mods["cand"].REGISTRY["S4_TSMOM_H4"]
    if "--simple" in a:                                    # demo SIMPLE S4: without the first-close-only rule
        from s4_simple import simple_class
        cls = simple_class(cls)
    sigs = cls(**s4.PARAMS).generate(md)
    last_close = h4["time"].iloc[-1] + pd.Timedelta(minutes=240)
    lookback = int(arg("--lookback", 2))
    t = pd.to_datetime(sigs["time"], utc=True)
    keep = sigs[(t > last_close - pd.Timedelta(minutes=240 * lookback)) & (t <= last_close)]
    out = []
    for _, r in keep.iterrows():
        T = pd.Timestamp(r["time"]).tz_convert("UTC")
        row = h4[h4["time"] + pd.Timedelta(minutes=240) == T]
        out.append(dict(signal_time_utc=str(T), bar_open_server=str(row["time_server"].iloc[0]) if len(row) else None, bar_close=float(row["close"].iloc[0]) if len(row) else None,
                        sig={k: s4.js(v) for k, v in r.to_dict().items()}))
    res = dict(last_close_utc=str(last_close), h4_last=str(h4["time"].iloc[-1]), bars=len(h4), candidates=out)
    Path(arg("--out")).write_text(json.dumps(res, default=s4.js), encoding="utf-8")


if __name__ == "__main__":
    main()
