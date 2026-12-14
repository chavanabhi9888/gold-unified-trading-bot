"""Daily range breakout test (PLAN.md). Research only: reads candles, writes reports/daily_range_breakout/REPORT.md. No order."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "research" / "ma_learn_m1")]
CACHE = ROOT / "work" / "drb_m15_recent.parquet"
OUT = ROOT / "reports" / "daily_range_breakout" / "REPORT.md"
WIDE = "--wide" in sys.argv                                            # PLAN_WIDE_STOP.md: stop = 2 x ATR
if WIDE:
    OUT = OUT.with_name("REPORT_WIDE_STOP.md")
SLIP, VOL_X, ROOM_R, ATR_STOP, ATR_FLOOR, TP_NONE = 0.10, 1.5, 2.0, 1.5, 0.5, 3.0


def long_history() -> pd.DataFrame:
    import learn
    m1 = learn.load()
    d = m1.set_index("time").resample("15min", label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum", "spread": "mean"}).dropna().reset_index()
    return d


def recent() -> pd.DataFrame:
    if CACHE.exists():
        return pd.read_parquet(CACHE)
    import MetaTrader5 as mt5
    from gold_unified.lock import FileLock
    with FileLock(ROOT / "work" / "mt5.lock", wait_s=180):
        if not mt5.initialize(path="C:/Program Files/XMTrading MT5/terminal64.exe"):
            raise SystemExit(f"MT5 init failed {mt5.last_error()}")
        r = mt5.copy_rates_from_pos("GOLD", mt5.TIMEFRAME_M15, 1, 12000)
        mt5.shutdown()
    d = pd.DataFrame(r)
    d["time"] = pd.to_datetime(d.time, unit="s")
    d = d.rename(columns={"tick_volume": "volume"})[["time", "open", "high", "low", "close", "volume"]]
    d["spread"] = 0.26
    d.to_parquet(CACHE)
    return d


def prepare(d: pd.DataFrame) -> pd.DataFrame:
    d = d.sort_values("time").reset_index(drop=True)
    pc = d.close.shift(1)
    d["atr"] = pd.concat([d.high - d.low, (d.high - pc).abs(), (d.low - pc).abs()], axis=1).max(axis=1).ewm(alpha=1 / 14, adjust=False).mean()
    d["vavg"] = d.volume.astype(float).shift(1).rolling(20).mean()
    d["day"] = d.time.dt.normalize()
    day = d.groupby("day").agg(H=("high", "max"), L=("low", "min"), C=("close", "last"))
    p = (day.H + day.L + day.C) / 3
    lv = pd.DataFrame({"P": p, "R1": 2 * p - day.L, "S1": 2 * p - day.H, "R2": p + day.H - day.L, "S2": p - (day.H - day.L), "PDH": day.H, "PDL": day.L}).shift(1)
    return d.join(lv, on="day")


LEVELS = ["P", "R1", "R2", "S1", "S2", "PDH", "PDL"]


def run(d: pd.DataFrame, rng: str, vol: bool, room: bool) -> pd.DataFrame:
    up, dn = ("R1", "S1") if rng == "PIVOT" else ("PDH", "PDL")
    t, o, h, l, c = (d[k].to_numpy() for k in ("time", "open", "high", "low", "close"))
    atr, v, va, sp = d.atr.to_numpy(), d.volume.to_numpy(float), d.vavg.to_numpy(), d.spread.to_numpy()
    lv = d[LEVELS].to_numpy()
    trig = {1: d[up].to_numpy(), -1: d[dn].to_numpy()}
    days = d.day.to_numpy()
    mins = (d.time.dt.hour * 60 + d.time.dt.minute).to_numpy()
    rows, done = [], set()
    for i in range(21, len(d) - 1):
        close_min = mins[i] + 15
        if close_min < 60 or close_min > 22 * 60 or days[i] != days[i - 1]:
            continue
        for side in (1, -1):
            x = trig[side][i]
            if np.isnan(x) or (days[i], side) in done:
                continue
            if not (side * (c[i] - x) > 0 and side * (c[i - 1] - x) <= 0):
                continue
            done.add((days[i], side))
            if vol and not (va[i] > 0 and v[i] > VOL_X * va[i]):
                continue
            j = i + 1
            if days[j] != days[i]:
                continue
            fill = o[j] + side * SLIP + (sp[j] if side > 0 else 0.0)
            far = l[i] if side > 0 else h[i]
            if WIDE:
                risk = 2.0 * atr[i]                                       # PLAN_WIDE_STOP.md
            else:
                risk = min(side * (fill - far), ATR_STOP * atr[i])
                risk = max(risk, ATR_FLOOR * atr[i])
            ahead = [y for y in lv[j] if not np.isnan(y) and side * (y - fill) > 0]
            nxt = min(ahead, key=lambda y: side * (y - fill)) if ahead else None
            if room and nxt is not None and side * (nxt - fill) < ROOM_R * risk:
                continue
            tp = nxt if (nxt is not None and side * (nxt - fill) >= ROOM_R * risk) else fill + side * TP_NONE * risk
            stop = fill - side * risk
            for k in range(j, len(d)):
                ex = 0.0 if side > 0 else sp[k]
                worst, fav = (l[k] if side > 0 else h[k]) + ex, (h[k] if side > 0 else l[k]) + ex
                if side * (worst - stop) <= 0:
                    px = (min(o[k] + ex, stop) if side > 0 else max(o[k] + ex, stop)) - side * SLIP
                    rows.append((t[i], side * (px - fill), "stop")); break
                if side * (fav - tp) >= 0:
                    rows.append((t[i], side * (tp - fill), "target")); break
                if days[k + 1 if k + 1 < len(d) else k] != days[i] or k == len(d) - 1:
                    rows.append((t[i], side * (c[k] + ex - fill), "day end")); break
    return pd.DataFrame(rows, columns=["bar", "pnl", "how"])


def stats(r: pd.DataFrame) -> dict:
    if r.empty:
        return dict(n=0, win=0, net=0.0, pf=0.0, yp=0, ny=0, dd=0.0)
    pos, neg = r.pnl[r.pnl > 0].sum(), -r.pnl[r.pnl < 0].sum()
    yr = r.groupby(r.bar.dt.year).pnl.sum()
    eq = r.pnl.cumsum()
    return dict(n=len(r), win=100 * (r.pnl > 0).mean(), net=r.pnl.sum(), pf=pos / neg if neg else float("inf"), yp=int((yr > 0).sum()), ny=len(yr), dd=(eq.cummax() - eq).max(), years=yr)


VERSIONS = [("PIVOT + volume + room (owner)", "PIVOT", True, True), ("PIVOT + room", "PIVOT", False, True),
            ("PDHL + volume + room (owner)", "PDHL", True, True), ("PDHL + room", "PDHL", False, True),
            ("Reference: PIVOT plain", "PIVOT", False, False), ("Reference: PDHL plain", "PDHL", False, False)]


def main():
    hist = prepare(long_history())
    hist = hist[hist.time < "2023-01-01"]
    rec = prepare(recent())
    rec_start = rec.time.iloc[0] + pd.Timedelta(days=2)
    res = {}
    for name, rng, vol, room in VERSIONS:
        a = run(hist, rng, vol, room)
        a = a[a.bar >= "2015-01-01"]
        b = run(rec, rng, vol, room)
        b = b[b.bar >= rec_start]
        res[name] = (stats(a), stats(b), a, b)
    L = ["# Daily range breakout with volume and room check", "",
         ("WIDER STOP 2 x ATR (PLAN_WIDE_STOP.md). " if WIDE else "") + "Rules and pass rule: research/daily_range_breakout/PLAN.md (written before this run). 0.01 lot, so $1 per $1 move. M15 GOLD.", "",
         f"Recent period: {rec_start:%d %b %Y} to {rec.time.iloc[-1]:%d %b %Y}.", "",
         "| Version | 2015-22 trades | Win % | Net $ | Profit factor | Years positive | Worst drop $ | Recent trades | Recent net $ | Recent PF | WORKS? |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    for name, (s, r, _, _) in res.items():
        ok = s["net"] > 0 and s["pf"] >= 1.15 and s["yp"] >= 6 and s["n"] >= 200 and r["net"] > 0
        L.append(f"| {name} | {s['n']} | {s['win']:.0f} | {s['net']:+.0f} | {s['pf']:.2f} | {s['yp']} of {s['ny']} | {s['dd']:.0f} | {r['n']} | {r['net']:+.0f} | {r['pf']:.2f} | {'YES' if ok else 'no'} |")
    L += ["", "## Does volume help? (volume version against its twin without volume)", ""]
    for v, nv in (("PIVOT + volume + room (owner)", "PIVOT + room"), ("PDHL + volume + room (owner)", "PDHL + room")):
        a, b = res[v], res[nv]
        helps = a[0]["net"] > b[0]["net"] and a[0]["pf"] > b[0]["pf"] and a[1]["net"] > b[1]["net"] and a[1]["pf"] > b[1]["pf"]
        L.append(f"- {v.split(' +')[0]}: {'HELPS' if helps else 'does NOT help'} (2015-22 net {a[0]['net']:+.0f} vs {b[0]['net']:+.0f}, PF {a[0]['pf']:.2f} vs {b[0]['pf']:.2f}; recent net {a[1]['net']:+.0f} vs {b[1]['net']:+.0f}, PF {a[1]['pf']:.2f} vs {b[1]['pf']:.2f}).")
    L += ["", "## Net $ by year (2015-2022)", "", "| Version | " + " | ".join(str(y) for y in range(2015, 2023)) + " |", "|---|" + "---|" * 8]
    for name, (s, _, _, _) in res.items():
        yr = s.get("years", pd.Series(dtype=float))
        L.append(f"| {name} | " + " | ".join(f"{yr.get(y, 0):+.0f}" for y in range(2015, 2023)) + " |")
    L += ["", "## Exits", ""]
    for name, (_, _, a, b) in res.items():
        L.append(f"- {name}: 2015-22 " + ", ".join(f"{k} {n}" for k, n in a.how.value_counts().items()) + "; recent " + ", ".join(f"{k} {n}" for k, n in b.how.value_counts().items()) + ".")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
