"""PLAN.md. Research only. python research/ma_momentum_adx/run.py"""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("ma_sideways_run", ROOT / "research" / "ma_sideways" / "run.py")
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
OUT = ROOT / "reports" / "ma_momentum_adx"


def adx(x, n=14):
    up, down = x.high.diff(), -x.low.diff()
    plus = up.where((up > down) & (up > 0), 0.0)
    minus = down.where((down > up) & (down > 0), 0.0)
    tr = pd.concat([x.high - x.low, (x.high - x.close.shift()).abs(), (x.low - x.close.shift()).abs()], axis=1).max(axis=1)
    sm = lambda s: s.ewm(alpha=1 / n, adjust=False).mean()
    a = sm(tr)
    p, m = sm(plus) / a, sm(minus) / a
    return sm((100 * (p - m).abs() / (p + m)).fillna(0.0))


d = base.load()
a, _ = base.context(d)
h = d.set_index("time")[["high", "low", "close"]].resample("15min").agg({"high": "max", "low": "min", "close": "last"}).dropna()
v = pd.DataFrame({"known": (h.index + pd.Timedelta(minutes=15)).astype("datetime64[ns]"), "adx15": adx(h).to_numpy()})
close = d.close.to_numpy()
rows = []
for i in np.flatnonzero(a["cross"]):
    if i + 2 >= len(close) or i < 15 or a["time"][i] < np.datetime64("2015-01-01"):
        continue
    s = int(a["cross"][i])
    rows.append(dict(time=a["time"][i], known=pd.Timestamp(a["time"][i]) + pd.Timedelta(minutes=1), mom=s * (close[i] - close[i - 15]) > 0, r=base.trade(a, i, s, "S1", "today")[1]))
x = pd.DataFrame(rows)
x["known"] = x.known.astype("datetime64[ns]")
x = pd.merge_asof(x.sort_values("known"), v, on="known")
assert x.time.max() < pd.Timestamp("2023-01-01")
new = x.time >= "2020-01-01"
lines = ["# MA_M1 recent momentum + trending market, 2015-2022", "", "Rules: research/ma_momentum_adx/PLAN.md. $ per trade at ATR $1.8, today-like cost, 0.01 lot.", "",
         "| rule | trades | kept % | win % | $ per trade | 2015-19 | 2020-22 | total $ |", "|---|---|---|---|---|---|---|---|"]
for label, m in (("no filter", x.r == x.r), ("M: moved its way in 15 min", x.mom), ("T: 15m ADX >= 20", x.adx15 >= 20), ("M + T (MAIN)", x.mom & (x.adx15 >= 20)), ("skipped by M + T", ~(x.mom & (x.adx15 >= 20)))):
    t = x[m]
    lines.append(f"| {label} | {len(t)} | {100 * len(t) / len(x):.0f} | {100 * (t.r > 0).mean():.1f} | {t.r.mean() * 1.8:+.3f} | {x.r[m & ~new].mean() * 1.8:+.3f} | {x.r[m & new].mean() * 1.8:+.3f} | {t.r.sum() * 1.8:+,.0f} |")
m = x.mom & (x.adx15 >= 20)
p1, p2 = x.r[m & ~new].mean(), x.r[m & new].mean()
lines += ["", f"## Verdict: {'PASS' if p1 > 0 and p2 > 0 else 'FAIL'} (M + T: {p1 * 1.8:+.3f} / {p2 * 1.8:+.3f} per trade)",
          f"Better than no filter in both periods: {'yes' if p1 > x.r[~new].mean() and p2 > x.r[new].mean() else 'no'}"]
OUT.mkdir(parents=True, exist_ok=True)
(OUT / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(lines))
