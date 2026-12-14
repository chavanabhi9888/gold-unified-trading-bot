"""GB4 on markets never used for this rule (PLAN_strategy.md). Research only; reads candles from the Standard terminal (cached in data\\h1_momentum\\markets). Writes reports/h1_momentum/REPORT_markets.md."""
import json
import sys
from datetime import datetime, timezone

import numpy as np
import pandas as pd

import backtest as b
import backtest_volume10 as v

sys.path.insert(0, str(b.ROOT))
from gold_unified.lock import FileLock  # noqa: E402

MARKETS = ("SILVER", "US500Cash", "US100Cash", "OILCash", "BTCUSD", "EURUSD", "GBPUSD", "USDJPY")
CACHE = b.ROOT / "data" / "h1_momentum" / "markets"
TERMINAL = "C:/Program Files/XMTrading MT5/terminal64.exe"


def download():
    if all((CACHE / f"{m}_{tf}.csv.gz").exists() for m in MARKETS for tf in ("H1", "M5")):
        return
    import MetaTrader5 as mt5
    CACHE.mkdir(parents=True, exist_ok=True)
    points = {}
    with FileLock(b.ROOT / "work" / "mt5.lock", wait_s=60, ttl_s=900):
        assert mt5.initialize(path=TERMINAL, timeout=30000), mt5.last_error()
        try:
            for m in MARKETS:
                mt5.symbol_select(m, True)
                points[m] = mt5.symbol_info(m).point
                for tf, code in (("H1", mt5.TIMEFRAME_H1), ("M5", mt5.TIMEFRAME_M5)):
                    r = mt5.copy_rates_range(m, code, datetime(2014, 1, 1, tzinfo=timezone.utc), datetime(2026, 11, 20, 13, tzinfo=timezone.utc))
                    assert r is not None and len(r) > 10000, (m, tf, mt5.last_error())
                    d = pd.DataFrame(r)
                    d["time"] = pd.to_datetime(d["time"], unit="s")
                    d[["time", "open", "high", "low", "close", "tick_volume", "spread"]].to_csv(CACHE / f"{m}_{tf}.csv.gz", index=False)
        finally:
            mt5.shutdown()
    (CACHE / "points.json").write_text(json.dumps(points), encoding="utf-8")


def load(m):
    h1, m5 = (pd.read_csv(CACHE / f"{m}_{tf}.csv.gz", parse_dates=["time"]).sort_values("time").reset_index(drop=True) for tf in ("H1", "M5"))
    ratio = m5.time.dt.year.value_counts() / h1.time.dt.year.value_counts()
    years = sorted(int(y) for y in ratio[ratio >= 8].index)
    return h1, m5, years


def prices(h1, m5, point):
    spread = (m5.spread.astype(float).where(m5.spread > 0).ffill().bfill() * point).to_numpy(float)
    t5, t1 = m5.time.to_numpy(), h1.time.to_numpy()
    return dict(t5=t5, t1=t1, i0=np.searchsorted(t5, t1), atr=b.atr_before(h1).to_numpy(float), spread=spread, **{k: m5[k].to_numpy(float) for k in ("open", "high", "low", "close")})


def month_range(d, n=10000):
    rng = np.random.default_rng(20261127)
    g = d.groupby(d.signal_time.dt.to_period("M")).r.agg(["sum", "size"]).to_numpy()
    pick = rng.integers(0, len(g), (n, len(g)))
    means = g[:, 0][pick].sum(1) / g[:, 1][pick].sum(1)
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def main():
    download()
    points = json.loads((CACHE / "points.json").read_text(encoding="utf-8"))
    rows, everything, three, random_sum, total_n = {}, [], [], np.zeros(b.DRAWS), 0
    for k, m in enumerate(MARKETS):
        h1, m5, years = load(m)
        M = prices(h1, m5, points[m])
        sig = v.signals(h1, "V1")[0]
        sig[~h1.time.dt.year.isin(years).to_numpy()] = 0
        got = {}
        for rr in (4.0, 3.0):
            d = b.run(h1, M, sig, rr)
            got[rr] = d[d.signal_time.dt.year.isin(years)].assign(market=m)
        d = got[4.0]
        rnd = b.random_means(h1, M, pd.concat([d, d.iloc[:1].assign(side=-1)]), 4.0, seed=20261127 + k)["BUY"]
        random_sum += rnd * len(d)
        total_n += len(d)
        everything.append(d)
        three.append(got[3.0])
        cost = float(np.nanmedian(M["spread"]))
        stop = float(np.nanmedian(1.5 * M["atr"]))
        rows[m] = {"years used": f"{years[0]}-{years[-1]} ({len(years)})", "trades": len(d), "win %": round(100 * (d.r > 0).mean(), 1), "average R": round(d.r.mean(), 3), "total R": round(d.r.sum(), 1),
                   "random average R": round(float(rnd.mean()), 3), "beats random": "yes" if d.r.mean() > rnd.mean() else "no", "random runs at least as good %": round(100 * float((rnd >= d.r.mean()).mean()), 1),
                   "same signals, 3R: average R": round(got[3.0].r.mean(), 3), "typical spread / stop %": round(100 * cost / stop, 1)}
    pooled, pooled3 = pd.concat(everything), pd.concat(three)
    random_pooled = random_sum / total_n          # each market's draws are independent
    low, high = month_range(pooled)
    keys = list(next(iter(rows.values())))
    L = ["# GB4 on markets never used for this rule", "", "Plan and pass rule: `research/h1_momentum/PLAN_strategy.md`.", "", "| Market | " + " | ".join(keys) + " |", "|---" * (len(keys) + 1) + "|"]
    L += [f"| {m} | " + " | ".join(str(r[k]) for k in keys) + " |" for m, r in rows.items()]
    beats = sum(r["beats random"] == "yes" for r in rows.values())
    p95 = float(np.percentile(random_pooled, 95))
    checks = {f"1. all together above zero: {pooled.r.mean():+.3f}R ({len(pooled)} trades, total {pooled.r.sum():+.1f}R), 95% range {low:+.3f} to {high:+.3f}": pooled.r.mean() > 0 and low > 0,
              f"2. above the random 95th percentile ({p95:+.3f}; random average {random_pooled.mean():+.3f}; random runs at least as good {100 * (random_pooled >= pooled.r.mean()).mean():.1f}%)": pooled.r.mean() > p95,
              f"3. at least 6 of 8 markets beat random ({beats} of 8)": beats >= 6, f"4. SILVER above zero ({rows['SILVER']['average R']:+.3f}R)": rows["SILVER"]["average R"] > 0}
    ok = list(checks.values())
    verdict = "CONFIRMED OUTSIDE GOLD" if all(ok) else "SIGNAL BEATS RANDOM BUT DOES NOT PAY AFTER COSTS OUTSIDE GOLD" if ok[1] and ok[2] and not ok[0] else "NOT CONFIRMED OUTSIDE GOLD"
    L += ["", "## Pass rule", ""] + [f"- {k}: **{'PASS' if x else 'FAIL'}**" for k, x in checks.items()]
    L += ["", f"3R target, all together (information): {pooled3.r.mean():+.3f}R, {len(pooled3)} trades, total {pooled3.r.sum():+.1f}R.", "", f"## Verdict: {verdict}", ""]
    out = b.ROOT / "reports" / "h1_momentum"
    (out / "REPORT_markets.md").write_text("\n".join(L), encoding="utf-8")
    pooled.drop(columns="exit").to_csv(out / "trades_markets.csv", index=False)
    print("\n".join(L))


if __name__ == "__main__":
    main()
