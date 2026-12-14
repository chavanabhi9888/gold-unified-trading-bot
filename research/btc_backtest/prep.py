"""Builds the frozen-format BTCUSD inputs in work/btc_bt/ (NEW files only) and writes the data audit to reports/btc/DATA_AUDIT.md. Read-only on data/btc."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(r"C:\GOLD_UNIFIED")
sys.path.insert(0, str(ROOT))
from gold_unified.timezone import server_to_utc  # noqa: E402

SRC, WORK, REP = ROOT / "data" / "btc", ROOT / "work" / "btc_bt", ROOT / "reports" / "btc"
START = pd.Timestamp("2017-04-01")
(WORK / "raw").mkdir(parents=True, exist_ok=True)
REP.mkdir(parents=True, exist_ok=True)
COLS = ["time", "open", "high", "low", "close", "tick_volume", "spread", "real_volume"]

frames = {}
for tf in ("D1", "H4", "H1", "M15", "M5", "M1"):
    d = pd.read_parquet(SRC / f"BTCUSD_{tf}.parquet")
    d = d[d["time"] >= START].sort_values("time").drop_duplicates("time").reset_index(drop=True)
    frames[tf] = d
    if tf in ("D1", "H4", "H1", "M5"):
        d[COLS].to_csv(WORK / "raw" / f"{tf}.csv.gz", index=False)       # the layout the frozen adapters read (server time, naive)

# S4 / S4N input: UTC frames in the layout of data/s4store (time = bar OPEN in UTC, time_server, volume, spread)
for tf in ("H4", "M1"):
    d = frames[tf].copy()
    d["time_server"] = d["time"]
    d["time"] = server_to_utc(pd.DatetimeIndex(d["time_server"]))
    d = d.rename(columns={"tick_volume": "volume"})[["time", "time_server", "open", "high", "low", "close", "volume", "spread", "real_volume"]]
    d.to_parquet(WORK / f"BTC_{tf}_utc.parquet")

# ---------------------------------------------------------------- audit
L = ["# BTCUSD data audit (read-only)", "", f"Source `data/btc/BTCUSD_*.parquet`, window from {START.date()}. Server time (UTC+2 / UTC+3).", ""]
h1 = frames["H1"]
y = h1.groupby(h1.time.dt.year)
tab = pd.DataFrame(dict(h1_bars=y.size(), first=y.time.min().dt.strftime("%m-%d"), last=y.time.max().dt.strftime("%m-%d"), low=y.low.min().round(0), high=y.high.max().round(0),
                        median_spread_usd=(y.spread.median() * 0.01).round(1), p95_spread_usd=(y.spread.quantile(0.95) * 0.01).round(1), zero_spread_pct=(y.spread.apply(lambda s: (s == 0).mean()) * 100).round(1),
                        weekend_bars=y.apply(lambda g: int((g.time.dt.dayofweek >= 5).sum()))))
L += ["## H1 by year", "", tab.to_markdown(), ""]
exp = h1.groupby(h1.time.dt.year).apply(lambda g: len(pd.date_range(g.time.min().floor("D"), g.time.max().ceil("D"), freq="h", inclusive="left")), include_groups=False)
L += ["Hours present vs hours in the calendar span (24/7 would be ~100%): " + ", ".join(f"{k}: {100 * len(h1[h1.time.dt.year == k]) / v:.0f}%" for k, v in exp.items()), ""]
gaps = []
for tf, m in (("M5", 5), ("H1", 60), ("H4", 240)):
    d = frames[tf]
    g = d.time.diff().dt.total_seconds().div(60)
    big = d[g > m * 3].assign(gap_min=g[g > m * 3])
    gaps.append(f"- {tf}: {len(big)} gaps longer than 3 bars; longest {g.max():.0f} min at {d.time[g.idxmax()]}; duplicates removed on load.")
L += ["## Gaps", ""] + gaps + [""]
bad = []
for tf in ("M5", "H1", "H4", "D1"):
    d = frames[tf]
    r = (d.close / d.close.shift(1) - 1).abs()
    ohlc = ((d.high < d[["open", "close"]].max(axis=1)) | (d.low > d[["open", "close"]].min(axis=1)) | (d.low <= 0)).sum()
    bad.append(f"- {tf}: largest bar-to-bar move {100 * r.max():.1f}% at {d.time[r.idxmax()]}; bars with inconsistent OHLC: {int(ohlc)}; zero tick volume: {int((d.tick_volume == 0).sum())}")
L += ["## Quality", ""] + bad + [""]
d1 = frames["D1"]
L += ["## Benchmark (buy and hold, D1 closes)", "", f"Close {d1.close.iloc[0]:,.0f} ({d1.time.iloc[0].date()}) -> {d1.close.iloc[-1]:,.0f} ({d1.time.iloc[-1].date()}): x{d1.close.iloc[-1] / d1.close.iloc[0]:.1f}.", ""]
for a, b, n in (("2018-01-01", "2022-12-31", "dev 2018-2022"), ("2023-01-01", "2024-12-31", "val 2023-2024"), ("2025-01-01", "2026-12-31", "test 2025-2026")):
    s = d1[(d1.time >= a) & (d1.time <= b)]
    L.append(f"- {n}: {100 * (s.close.iloc[-1] / s.close.iloc[0] - 1):+.0f}%")
m15 = frames["M15"]
tr = pd.concat([m15.high - m15.low, (m15.high - m15.close.shift()).abs(), (m15.low - m15.close.shift()).abs()], axis=1).max(axis=1)
atr = tr.ewm(alpha=1 / 14, adjust=False).mean()
a_y = atr.groupby(m15.time.dt.year).median().round(1)
L += ["", "## M15 ATR(14) in USD by year (median)", "", ", ".join(f"{k}: {v}" for k, v in a_y.items()),
      "", "For comparison the frozen P6 rules need 1.5 x ATR(14) <= MAX_SL = $15, i.e. ATR(14) <= $10 on M15."]
(REP / "DATA_AUDIT.md").write_text("\n".join(L), encoding="utf-8")
print("\n".join(L))
