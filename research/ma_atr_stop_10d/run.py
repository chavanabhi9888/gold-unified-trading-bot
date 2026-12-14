"""PLAN.md. Read-only. python run.py -> reports/ma_atr_stop_10d/REPORT.md"""
import sys
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "research" / "ma_early_protection"), str(ROOT / "dashboard_web")]
import core
from core import *
import MetaTrader5 as mt5
from extras import DEMO_SYMBOL, DEMO_TERMINAL
from gold_unified.lock import FileLock

core.lower_priority()
with FileLock(ROOT / "work" / "mt5.lock", wait_s=30, ttl_s=200):
    assert mt5.initialize(path=DEMO_TERMINAL, timeout=15000), mt5.last_error()
    try:
        rates = mt5.copy_rates_from_pos(DEMO_SYMBOL["GOLD"], mt5.TIMEFRAME_M1, 1, 20000)
    finally:
        mt5.shutdown()
d = pd.DataFrame(rates).rename(columns={"tick_volume": "volume"})
d["time"] = pd.to_datetime(d["time"], unit="s")
d = d[["time", "open", "high", "low", "close", "volume"]].reset_index(drop=True)
c = d.close.astype(float)
e9, e21, cross = rules.averages(d, 9, 21)
atr = sr.m1_atr(d)
path = c.diff().abs().rolling(20).sum()
vol = d.volume.astype(float)
cross = cross.copy(); cross[:3000] = 0
a = dict(time=d.time.to_numpy(), o=d.open.to_numpy(float), h=d.high.to_numpy(float), l=d.low.to_numpy(float), c=c.to_numpy(float), e9=e9.to_numpy(), e21=e21.to_numpy(), atr=atr.to_numpy(),
         er=np.nan_to_num(((c - c.shift(20)) / path.where(path > sr.TOL)).to_numpy()), atrmed=np.nan_to_num(atr.rolling(240).median().to_numpy(), nan=np.inf),
         loud=(vol >= vol.rolling(20, min_periods=1).mean()).to_numpy(), cross=cross)
P = dict(m1=a)
start = np.datetime64("2026-11-27")
k = np.flatnonzero(a["cross"])
k = k[(k + core.HOLD1 + 2 < len(a["c"])) & (a["time"][k] >= start)]
ent = dict(i=k, s=a["cross"][k].astype(float), unit=np.ones(len(k)), t=a["time"][k + 1])
n = len(k)
cost = COSTS["base"]
days = ent["t"].astype("datetime64[D]")
print("trades", n, "days", len(np.unique(days)), a["time"][k].min(), a["time"][k].max(), "median ATR %.2f" % np.median(a["atr"][k]))

def go(stop0):
    e = dict(ent, stop0=stop0)
    r = sim_m1(P, e, dict(kind="base"), cost, "delayed")
    return r, stop0

rows = {}
base, s0 = go(np.full(n, 6.0))
rows["baseline 6.00"] = (base, s0)
for kk in (1.5, 2.0, 2.5, 3.0):
    rows[f"{kk:g} x ATR"] = go(np.maximum(kk * a["atr"][k], 3.0))

def boot(x, day, draws=4000, rng=np.random.default_rng(7)):
    ud, inv = np.unique(day, return_inverse=True)
    s, cnt = np.bincount(inv, x), np.bincount(inv)
    pick = rng.integers(0, len(ud), (draws, len(ud)))
    m = s[pick].sum(1) / cnt[pick].sum(1)
    return float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))

L = ["# MA 1m: first stop sized by ATR, last 10 days (read-only test)", "",
     f"Plan: `research/ma_atr_stop_10d/PLAN.md` (written before the result). Data: MT5 demo M1 candles, {str(a['time'][k].min())[:10]} to {str(a['time'][k].max())[:10]} (server time), {n} crosses, median ATR {np.median(a['atr'][k]):.2f}. "
     "Real dollars at 0.01 lot after costs (spread 0.27, slip 0.03 / 0.12). Every cross judged alone; only the first stop differs; all other bot rules unchanged. One-time exception to the 2023-2026 rule, requested by the owner on 7 Dec 2026.", "",
     "| first stop | avg stop $ | stopped by first stop % | win % | $ per trade (same lot) | gain vs baseline | 95% range | $ per trade at same risk (6.00) | gain at same risk | total $ (same lot) | max drawdown $ |", "|---|---|---|---|---|---|---|---|---|---|---|"]
res = {}
for name, (r, s0) in rows.items():
    net, sk = r["net"], s0
    risk_net = net * 6.0 / sk
    first = float(np.mean(r["how"] == INITIAL) * 100)
    dd = float((np.maximum.accumulate(np.cumsum(net)) - np.cumsum(net)).max())
    res[name] = (net, risk_net)
    g, gr = net - base["net"], risk_net - base["net"]
    lo, hi = boot(g, days) if name != "baseline 6.00" else (0, 0)
    L.append(f"| {name} | {sk.mean():.2f} | {first:.0f} | {(net > 0).mean() * 100:.1f} | {net.mean():+.3f} | {g.mean():+.3f} | {lo:+.2f} .. {hi:+.2f} | {risk_net.mean():+.3f} | {gr.mean():+.3f} | {net.sum():+,.0f} | {dd:,.0f} |")
L += [""]
verd = []
for name in list(rows)[1:]:
    net, rn = res[name]; b = base["net"]
    g = net - b; lo, hi = boot(g, days)
    v = "FAIL" if (g.mean() <= 0 or (rn - b).mean() <= 0) else "PASS" if lo > 0 else "INCONCLUSIVE"
    verd.append((name, v))
L += ["## Verdicts (rules in PLAN.md)", "", "| model | verdict |", "|---|---|"] + [f"| {n} | **{v}** |" for n, v in verd]
L += ["", "## Limits", "", "- About 10 days (one market mood, high volatility) cannot prove anything; the 95% ranges show it. A PASS would only be a hint and could not choose k.",
      "- No tick data: stops are tested on candles (stop-first inside a candle, delayed execution). Bigger stops risk more money per trade: the 'same risk' column shows the result if the lot is reduced to keep 6.00 at risk.",
      "- All crosses are judged alone; the live bot takes fewer trades (one side at a time, 40 a day, spread gate)."]
out = ROOT / "reports" / "ma_atr_stop_10d"; out.mkdir(parents=True, exist_ok=True)
(out / "REPORT.md").write_text("\n".join(L) + "\n", encoding="utf-8")
print("\n".join(L))
