"""OLD against NEW h4b breakout hours, 2015-2022 (PLAN.md). Research only: reads data, writes reports/h4b_hours. No order, no change to the frozen code or the bot."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "adapters"), str(ROOT / "research" / "ma_learn_m1")]
import h4b_adapter as A  # noqa: E402
import learn  # noqa: E402
from gold_unified import native_shadow as ns  # noqa: E402

OUT = ROOT / "reports" / "h4b_hours"


def bars(m1: pd.DataFrame, rule: str) -> pd.DataFrame:
    d = m1.set_index("time").resample(rule, label="left", closed="left").agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum", "spread": "first"}).dropna().reset_index()
    d["tick_volume"] = d.volume.astype("int64")
    d["spread"] = (d.spread / 0.01).round()                                   # points, as the terminal gives it
    return d[["time", "open", "high", "low", "close", "tick_volume", "spread"]]


def signals(S, MarketData, SessionBreakout, d, hours: dict) -> list:
    """The frozen generator, once per session, with that session's breakout hours."""
    mod = sys.modules[SessionBreakout.__module__]
    ranges, saved = dict(mod.RANGES_UTC), mod.BREAKOUT_HOURS
    out = []
    try:
        for sess, h in hours.items():
            mod.RANGES_UTC, mod.BREAKOUT_HOURS = {sess: ranges[sess]}, h
            out += A.candidates(SessionBreakout(S).generate(d), d, d.n)
    finally:
        mod.RANGES_UTC, mod.BREAKOUT_HOURS = ranges, saved
    return out


def settle(cands, m5: pd.DataFrame, spread_points=None) -> pd.DataFrame:
    c5 = m5[["time", "open", "high", "low", "close", "spread", "tick_volume"]].copy()
    if spread_points is not None:
        c5["spread"] = float(spread_points)
    times = c5.time.to_numpy()
    rows = []
    for c in cands:
        i = int(np.searchsorted(times, np.datetime64(pd.Timestamp(c["bar_time"]))))
        window = c5.iloc[max(i - 300, 0):i + 140].reset_index(drop=True)
        r = ns.replay("forward_h4b_native", c["side"], c["bar_time"], c["sl"], None, window, signal_close=c["close"], atr=c["atr"])
        if r.state != "closed":
            continue
        rows.append(dict(bar=pd.Timestamp(c["bar_time"]), side=c["side"], session=c["session"], pnl=(r.exit_fill - r.entry_fill) * c["side"], r=r.r_net, exit=r.rule))
    return pd.DataFrame(rows).sort_values("bar").reset_index(drop=True)


def stats(t: pd.DataFrame) -> dict:
    if not len(t):
        return dict(n=0)
    eq = t.pnl.cumsum()
    years = t.groupby(t.bar.dt.year).pnl.sum()
    loss = -t.pnl[t.pnl < 0].sum()
    return dict(n=len(t), win=100 * (t.pnl > 0).mean(), net=t.pnl.sum(), avg=t.pnl.mean(), r=t.r.mean(), pf=t.pnl[t.pnl > 0].sum() / loss if loss else np.inf,
                dd=float((eq.cummax().clip(lower=0) - eq).max()), pos=int((years > 0).sum()), years=years)


def main() -> None:
    S, MarketData, SessionBreakout = A.load()
    m1 = learn.load()
    m1 = m1[m1.time >= "2014-10-01"]
    m5, h1 = bars(m1, "5min"), bars(m1, "1h")
    d = MarketData(m5, h1, S)
    old = signals(S, MarketData, SessionBreakout, d, {"london": 3, "new_york": 3})
    new = signals(S, MarketData, SessionBreakout, d, {"london": 5.5, "new_york": 9})        # New York is cut by the strategy's own session window (16:00 New York)
    key = lambda c: (c["bar_time"], c["side"], c["session"])
    old_keys = {key(c) for c in old}
    added = [c for c in new if key(c) not in old_keys]
    assert old_keys <= {key(c) for c in new}, "the longer window must keep every old signal"
    L = ["# h4b hours: OLD against NEW, 2015-2022, 0.01 lot", "", f"M5 candles {m5.time.min():%Y-%m-%d} to {m5.time.max():%Y-%m-%d}. Signals: old {len(old)}, new {len(new)}, added {len(added)}."]
    for title, spread in (("Costs A: recorded historical spread", None), ("Costs B: constant 0.26 spread", 26)):
        res = {}
        for name, cands in (("OLD", old), ("NEW", new), ("ADDED hours only", added)):
            t = settle(cands, m5, spread)
            res[name] = stats(t[t.bar >= "2015-01-01"])
        L += ["", f"## {title}", "", "| | trades | win % | net $ | avg $ | avg R | profit factor | largest fall $ | years positive |", "|---|---|---|---|---|---|---|---|---|"]
        for name, s in res.items():
            L.append(f"| {name} | {s['n']} | {s['win']:.1f} | {s['net']:+.0f} | {s['avg']:+.3f} | {s['r']:+.3f} | {s['pf']:.2f} | {s['dd']:.0f} | {s['pos']} of {len(s['years'])} |")
        L += ["", "| year | OLD $ | NEW $ | ADDED $ |", "|---|---|---|---|"]
        for y in res["NEW"]["years"].index:
            L.append(f"| {y} | " + " | ".join(f"{res[n]['years'].get(y, 0.0):+.0f}" for n in ("OLD", "NEW", "ADDED hours only")) + " |")
        if spread is None:
            a = res["ADDED hours only"]
            ok = a["avg"] > 0 and a["pos"] >= 5 and res["NEW"]["net"] > res["OLD"]["net"]
            verdict = f"**Verdict by PLAN.md: {'PASS' if ok else 'FAIL'}** (added average {a['avg']:+.3f}, added positive years {a['pos']}, NEW {res['NEW']['net']:+.0f} against OLD {res['OLD']['net']:+.0f})."
    L += ["", verdict]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "REPORT.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
