"""PLAN.md. Research only. `python run.py history` = 2015-2022; `python run.py today` = the market picture at today's demo entries (read-only)."""
import sys
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "research" / "ma_dynamic_exit"), str(ROOT / "dashboard_web")]
from run import load, prepare  # noqa: E402
from switch import trade  # noqa: E402

OUT = ROOT / "reports" / "ma_entry_filters"
MIN = np.timedelta64(1, "m")


def context(d):
    """Arrays for the exit replay plus a function giving the facts of signal candle i, side s. d: time (server), open, high, low, close, volume, spread."""
    a = prepare(d)
    c = d.close
    a["er"] = np.nan_to_num(((c - c.shift(20)) / c.diff().abs().rolling(20).sum()).to_numpy())
    a["atrmed"] = np.nan_to_num(pd.Series(a["atr"]).rolling(240).median().to_numpy(), nan=np.inf)
    vol = d.volume.astype(float)
    ratio = (vol / vol.rolling(20).mean()).to_numpy()
    others = pd.Series((a["cross"] != 0).astype(float)).rolling(10).sum().shift(1).to_numpy()
    x = d.set_index("time")
    frames = {m: x.resample(f"{m}min").agg({"high": "max", "low": "min", "close": "last"}).dropna() for m in (5, 15, 60)}
    known = lambda m: (frames[m].index + pd.Timedelta(minutes=m)).to_numpy()
    f15, h1 = frames[15].close, frames[60].close
    up15 = np.sign((f15.ewm(span=9, adjust=False).mean() - f15.ewm(span=21, adjust=False).mean()).to_numpy())
    up60 = np.sign((h1 - h1.ewm(span=50, adjust=False).mean()).to_numpy())
    t15, t60 = known(15), known(60)

    swings = {}                                                            # side of level -> (known at, candle time, price), 3 candles each side
    for column, pick in (("low", "min"), ("high", "max")):
        parts = []
        for m in (5, 15):
            f = frames[m]
            roll = getattr(f[column].rolling(7, center=True, min_periods=7), pick)()
            at = np.flatnonzero((f[column] == roll).to_numpy())
            at = at[at + 3 < len(f)]
            parts.append((known(m)[at + 3], f.index.to_numpy()[at], f[column].to_numpy()[at]))
        k, born, price = (np.concatenate(z) for z in zip(*parts))
        order = np.argsort(k)
        swings[column] = (k[order], born[order], price[order])
    days = np.unique(d.time.to_numpy().astype("datetime64[D]"))

    def facts(i, s):
        now = a["time"][i] + MIN
        atr, price = a["atr"][i], a["c"][i]
        first_day = days[max(np.searchsorted(days, a["time"][i].astype("datetime64[D]")) - 2, 0)]
        levels = []
        for column in ("low", "high"):
            k, born, p = swings[column]
            hi = np.searchsorted(k, now, side="right")
            lo = np.searchsorted(k, first_day, side="left")
            levels.append(p[lo:hi][born[lo:hi] >= first_day])
        lows, highs = levels
        every = np.concatenate([lows, highs])
        support, resistance = lows[lows < price], highs[highs > price]
        support = support.max() if len(support) else None
        resistance = resistance.min() if len(resistance) else None
        ahead, behind = (resistance, support) if s > 0 else (support, resistance)
        room = None if ahead is None else s * (ahead - price)
        back = None if behind is None else s * (price - behind)
        j15, j60 = np.searchsorted(t15, now, side="right") - 1, np.searchsorted(t60, now, side="right") - 1
        return dict(trend15=bool(up15[j15] == s), trendh1=bool(up60[j60] == s), room=room, behind=back, atr=atr, vol=float(ratio[i]), others=int(np.nan_to_num(others[i])),
                    active=bool(atr >= a["atrmed"][i]), hour=pd.Timestamp(a["time"][i]).hour, levels=len(every))

    return a, facts


def passes(f):
    room = f["room"] is None or f["room"] > 3.3 * f["atr"]
    out = dict(NONE=True, TREND15=f["trend15"], TRENDH1=f["trendh1"], ROOM=room, ATLEVEL=f["behind"] is not None and f["behind"] <= 1.1 * f["atr"], VOL=f["vol"] >= 1.0,
               BIGVOL=f["vol"] >= 1.5, CALM=f["others"] <= 1, ACTIVE=f["active"], DAY=10 <= f["hour"] <= 22)
    out["ALL3"] = out["TREND15"] and room and out["VOL"]
    return out


def best_in_hour(a, i, s):
    """Highest profit (ATR) within 60 candles before the first stop (3.3 ATR) is touched."""
    j, atr = i + 1, a["atr"][i]
    spread = 0.15 * atr
    entry = a["o"][j] + (spread if s > 0 else 0.0)
    add = 0.0 if s > 0 else spread
    last = min(j + 60, len(a["c"]))
    against = s * ((a["l"] if s > 0 else a["h"])[j:last] + add - entry)
    favour = s * ((a["h"] if s > 0 else a["l"])[j:last] + add - entry)
    hit = np.flatnonzero(against <= -3.3 * atr)
    favour = favour[: hit[0]] if len(hit) else favour
    return max(float(favour.max()), 0.0) / atr if len(favour) else 0.0


def history():
    a, facts = context(load())
    rows = []
    for i in np.flatnonzero(a["cross"]):
        if i + 2 >= len(a["c"]) or a["time"][i] < np.datetime64("2015-01-01"):
            continue
        s = int(a["cross"][i])
        r = trade(a, i, s, "S1", "today")[1]
        rows.append(dict(passes(facts(i, s)), time=a["time"][i], r=r, best=best_in_hour(a, i, s)))
    x = pd.DataFrame(rows)
    names = [n for n in x.columns if n not in ("time", "r", "best")]
    lines = ["# MA_M1 entry filters, 2015-2022", "", "Rules: research/ma_entry_filters/PLAN.md. +$5 = 2.8 ATR, +$10 = 5.5 ATR; $ per trade at ATR $1.8, today-like cost.", "",
             "| filter | crosses | kept % | never reach +$5 % | reach +$10 % | $ per trade | 2015-19 | 2020-22 |", "|---|---|---|---|---|---|---|---|"]
    new = x.time >= "2020-01-01"
    for n in names:
        for label, m in ((n, x[n]), (f"{n} removed ones", ~x[n])):
            if not m.any():
                continue
            t = x[m]
            lines.append(f"| {label} | {len(t)} | {100 * len(t) / len(x):.0f} | {100 * (t.best < 2.8).mean():.1f} | {100 * (t.best >= 5.5).mean():.1f} | {t.r.mean() * 1.8:+.3f} | "
                         f"{x.r[m & ~new].mean() * 1.8:+.3f} | {x.r[m & new].mean() * 1.8:+.3f} |")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


def today(day="2026-12-04"):
    import MetaTrader5 as mt5
    import performance
    import server as S
    from extras import DEMO_SYMBOL, DEMO_TERMINAL
    from gold_unified.lock import FileLock

    zone = performance.SERVER_TZ
    with FileLock(ROOT / "work" / "mt5.lock", wait_s=30, ttl_s=200):
        assert mt5.initialize(path=DEMO_TERMINAL, timeout=15000), mt5.last_error()
        try:
            rates = mt5.copy_rates_from_pos(DEMO_SYMBOL["GOLD"], mt5.TIMEFRAME_M1, 1, 12000)          # noqa: bar-limit
            point = mt5.symbol_info(DEMO_SYMBOL["GOLD"]).point
        finally:
            mt5.shutdown()
    d = pd.DataFrame(rates).rename(columns={"tick_volume": "volume"})
    d["time"] = pd.to_datetime(d["time"], unit="s")
    d["spread"] = d.spread * point
    a, facts = context(d[["time", "open", "high", "low", "close", "volume", "spread"]])
    perf = performance.load()["orders"]
    rows = []
    for t in S.demo_trades("MA1"):
        if t["day"] != day or t["status"] != "closed":
            continue
        s = 1 if t["side"] == "BUY" else -1
        opened = datetime.fromisoformat(t["open"]).astimezone(zone).replace(tzinfo=None, second=0, microsecond=0)
        i = int(np.searchsorted(a["time"], np.datetime64(opened - timedelta(minutes=1)), side="right")) - 1
        f, p = facts(i, s), perf.get(t["id"], {})
        rows.append(dict(open=t["open"][11:16], ver=t["extra"]["version"][-4:], side=t["side"], pnl=t["pnl"], best_open=t["highest"], best_1h=p.get("best_usd"), no_trail=p.get("nt_usd"),
                         t15=f["trend15"], h1=f["trendh1"], room=None if f["room"] is None else round(float(f["room"]), 1), behind=None if f["behind"] is None else round(float(f["behind"]), 1),
                         atr=round(float(f["atr"]), 2), vol=round(f["vol"], 2), others=f["others"], hour=f["hour"], by_hand=t["extra"].get("by_hand"),
                         **{k: v for k, v in passes(f).items() if k != "NONE"}))
    x = pd.DataFrame(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    x.to_csv(OUT / f"today_{day}.csv", index=False)
    pd.set_option("display.width", 250)
    print(x.iloc[:, :17].to_string(index=False))
    x["pnl"] = x.pnl.astype(float)
    print("\ntotal", len(x), round(x.pnl.sum(), 2), "wins", int((x.pnl > 0).sum()))
    for col in ["side", "ver"] + [c for c in x.columns[17:]]:
        print(col, {str(k): (len(g), int((g.pnl > 0).sum()), round(float(g.pnl.sum()), 2)) for k, g in x.groupby(col)})


if __name__ == "__main__":
    history() if sys.argv[1] == "history" else today()
