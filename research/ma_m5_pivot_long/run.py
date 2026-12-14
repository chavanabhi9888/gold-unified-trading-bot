"""PLAN.md. READ-ONLY: local history only. Writes reports/ma_m5_pivot_long/REPORT.md."""
import importlib.util, sys, types
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "research" / "ma_learn_m1")]
from ma_demo import rules, sr  # noqa: E402,F401  the LIVE modules, imported before the engine can find an older copy
src = (ROOT / "research" / "ma_m5_stop_lock" / "run.py").read_text(encoding="utf-8").split('\nd = pd.read_parquet(W / "ma_m5_3m_candles.parquet")')[0]
M = types.ModuleType("m5lock"); M.__file__ = str(ROOT / "research" / "ma_m5_stop_lock" / "run.py")
exec(compile(src, M.__file__, "exec"), M.__dict__)
R, W = M.R, M.W
assert Path(R.sr.__file__).parent == ROOT / "ma_demo"
OUT = ROOT / "reports" / "ma_m5_pivot_long"
ON = dict(M.LIVE, half=10.0)
_trail, _ext = sr.lock_stop_candle, sr.m5_tp_extension


class Run(M.Run):
    def decide(self, i):                                  # same as the engine, but on a window (the whole prefix is far too slow for years)
        full = self.m5
        self.m5 = full.iloc[max(0, i - 2500):i + 1].reset_index(drop=True)
        try:
            return super().decide(len(self.m5) - 1)
        finally:
            self.m5 = full


def cases(run):
    out = {}
    for frozen in (True, False):
        sr.lock_stop_candle = (lambda *a: None) if frozen else _trail
        sr.m5_tp_extension = (lambda *a: None) if frozen else _ext
        run.cache = {}
        for name, case in (("A", dict(ON)), ("B", dict(ON, pivside=False))):
            if frozen:
                case["half"] = None
            for slip in R.SLIPS:
                out[(frozen, name, slip)] = M.select(run, case, slip)
    sr.lock_stop_candle, sr.m5_tp_extension = _trail, _ext
    return out


def month(job):
    label, dd, first, last, offset = job
    R.UTC_OFFSET = offset
    secs = dd.time.to_numpy("datetime64[s]").astype(np.int64)                  # the price path needs epoch SECONDS
    run = Run(label, dd, R.make_paths_from_candles(dd.assign(time=secs), 0.26), first, last)
    out = cases(run)
    for v in out.values():                                                      # every entry must follow its cross candle's close at once (or after a market gap)
        if len(v):
            lag = v.tfill.to_numpy() - (run.m5t[v.i.to_numpy()] + 300)
            assert (lag >= R.DELAY).all() and np.median(lag) < 60, (label, lag.min(), np.median(lag))
    return label, {k: v[["day", "tfill", "pnl", "why"]] if len(v) else v for k, v in out.items()}


def jobs():
    import learn
    m1 = learn.load()
    m1 = m1[(m1.time >= "2014-12-01") & (m1.time < "2023-01-01")].reset_index(drop=True)
    k = 3650.0 / float(m1[m1.time >= "2015-01-01"].close.median())
    for c in ("open", "high", "low", "close"):
        m1[c] = m1[c] * k
    t = m1.time
    epoch = (t - pd.Timestamp("1970-01-01")) // pd.Timedelta(seconds=1)
    for a in pd.date_range("2015-01-01", "2022-12-01", freq="MS"):
        b = a + pd.offsets.MonthBegin(1)
        part = (t >= a - pd.Timedelta(days=14)) & (t < b + pd.Timedelta(days=4))
        x = m1[part]
        if not len(x):
            continue
        dd = pd.DataFrame(dict(time=pd.to_datetime(epoch[part].to_numpy(), unit="s"), open=x.open.to_numpy(), high=x.high.to_numpy(), low=x.low.to_numpy(),
                               close=x.close.to_numpy(), volume=x.volume.to_numpy()))
        offset = 10800 if 4 <= a.month <= 10 else 7200
        yield f"{a:%Y-%m}", dd, int(a.timestamp()), int(b.timestamp()), offset


def recent():
    d = pd.read_parquet(W / "ma_m5_3m_candles.parquet")
    out = {}
    for pname, (a, b, off) in M.PER.items():
        R.UTC_OFFSET = off
        t0, t1 = int(pd.Timestamp(a).timestamp()), int(pd.Timestamp(b).timestamp())
        months = sorted({f"{x:%Y-%m}" for x in pd.date_range(pd.Timestamp(a) - pd.Timedelta(days=2), pd.Timestamp(b) + pd.Timedelta(days=3)) if x <= pd.Timestamp("2026-12-31")})
        tk = pd.concat([pd.read_parquet(W / f"ma_m5_3m_ticks_{m}.parquet") for m in months if (W / f"ma_m5_3m_ticks_{m}.parquet").exists()])
        tk = tk[(tk.time_msc >= (t0 - 3 * 86400) * 1000) & (tk.time_msc <= (t1 + 4 * 86400) * 1000)]
        paths = {1: (tk.time_msc.to_numpy() / 1000.0, tk.bid.to_numpy(float), tk.ask.to_numpy(float))}; paths[-1] = paths[1]
        dd = d[d.time < t1 + 4 * 86400]
        run = M.Run(pname, R.to_frame(dd), paths, t0, min(t1, int(dd.time.iloc[-1]) + 60))
        out[pname] = cases(run)
    return out


def main():
    results = {}
    with ProcessPoolExecutor(max_workers=3) as pool:
        for label, res in pool.map(month, list(jobs())):
            results[label] = res
            print(label, flush=True)
    periods = {"2015-19": [v for k, v in results.items() if k < "2020"], "2020-22": [v for k, v in results.items() if k >= "2020"]}
    periods.update({k: [v] for k, v in recent().items()})
    L = ["# MA 5m: with and without the daily pivot rule", "", "Plan: research/ma_m5_pivot_long/PLAN.md (written before the run). 0.01 lot, $."]
    better = True
    for frozen in (True, False):
        for slip in R.SLIPS:
            L += ["", f"## Trailing {'FROZEN (live today)' if frozen else 'ON'}, slippage {slip}", "",
                  "| Period | A rule on: trades | win % | $/trade | total | B rule off: trades | win % | $/trade | total | B-only trades: n / total |", "|---|---|---|---|---|---|---|---|---|---|"]
            for per, parts in periods.items():
                a = pd.concat([p[(frozen, "A", slip)] for p in parts]); b = pd.concat([p[(frozen, "B", slip)] for p in parts])
                extra = b[~b.tfill.isin(a.tfill)]
                f = lambda x: f"{len(x)} | {100 * (x.pnl > 0).mean():.0f} | {x.pnl.mean():+.2f} | {x.pnl.sum():+.0f}"
                L.append(f"| {per} | {f(a)} | {f(b)} | {len(extra)} / {extra.pnl.sum():+.0f} |")
                if frozen and not b.pnl.sum() > a.pnl.sum():
                    better = False
    L += ["", f"## Verdict (rule in PLAN.md): B without the pivot rule is **{'BETTER' if better else 'NOT BETTER'}**"]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "REPORT.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
