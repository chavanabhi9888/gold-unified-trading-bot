"""One history check of the fixed M5 EMA 20/50 rules (PLAN_M5.md). 2015-2022 only. Research only."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "research" / "ma_learn_m1"))
import learn as L  # noqa: E402

m1 = L.load()
m5 = m1.set_index("time").resample("5min", label="left", closed="left").agg({"open": "first", "high": "max", "low": "min", "close": "last", "spread": "first"}).dropna().reset_index()
assert m5.time.max() < L.END
c = m5.close
diff = (c.ewm(span=20, adjust=False).mean() - c.ewm(span=50, adjust=False).mean()).to_numpy()
prev = np.r_[np.nan, diff[:-1]]
side = np.where((diff > 0) & (prev <= 0), 1, np.where((diff < 0) & (prev >= 0), -1, 0))
side[:500] = 0
pc = c.shift(1)
atr = L.wilder(pd.concat([m5.high - m5.low, (m5.high - pc).abs(), (m5.low - pc).abs()], axis=1).max(axis=1)).to_numpy()
k = np.flatnonzero(side)
closes = m5.time.iloc[k] + pd.Timedelta(minutes=5)
minute = (closes.dt.hour * 60 + closes.dt.minute).to_numpy()
keep = (minute < 23 * 60 + 12) & (minute > 0) & (closes.to_numpy() >= L.START.to_datetime64())
k = k[keep]
chosen = np.arange(len(k))
out = ["# M5 EMA 20/50 (stop 3 ATR, target 3 ATR, 60 candles), 2015-2022, 0.01 lot", ""]
real = L.real_costs(m5, k, side[k], atr[k], 3.0, 3.0, chosen)
saved = L.SLIP
L.SLIP = 0.0
free = L.real_costs(m5.assign(spread=0.0), k, side[k], atr[k], 3.0, 3.0, chosen)
L.SLIP = saved
days = m1[m1.time >= L.START].time.dt.normalize().nunique()
for label, d in (("with spread and slippage", real), ("no spread, no slippage", free)):
    s = L.stats(d.net.to_numpy(), d.entry_time)
    line = (f"- **{label}:** {s['trades']:,} trades ({s['trades'] / days:.1f} a day), win {s['win']}%, average ${s['avg']:+.3f} (95% {s['low']:+.3f} to {s['high']:+.3f}), total ${s['net']:+,}, "
            f"profit factor {s['pf']}, largest fall ${s['fall']:,}. By year: {s['years']}")
    out.append(line)
(ROOT / "reports" / "ma_demo" / "M5_CHECK_2015_2022.md").write_text("\n".join(out) + "\n", encoding="utf-8")
print("\n".join(out))
