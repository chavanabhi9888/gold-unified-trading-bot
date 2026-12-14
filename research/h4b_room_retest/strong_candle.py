"""h4b: skip near a level unless the breakout candle is strong (PLAN_STRONG_CANDLE.md). Research only. Writes reports/h4b_room_retest/STRONG_CANDLE.md."""
import json
import sys

import pandas as pd

import run as R

sys.path.insert(0, str(R.ROOT / "research" / "ma_learn_m1"))
OUT = R.ROOT / "reports" / "h4b_room_retest" / "STRONG_CANDLE.md"
NEAR_R, STRONG = 1.5, 1.5


def near(row, fill, side, risk) -> bool:
    return any(pd.notna(row[k]) and 0 < side * (row[k] - fill) <= NEAR_R * risk for k in R.LEVELS)


def strong(d, i, side) -> bool:
    return side * (d.close.iat[i] - d.open.iat[i]) >= STRONG * d.atr.iat[i]


def simulate(d, start):
    out = {"A": [], "E": [], "F": []}
    for b in R.breakouts(d):
        i, s = b["i"], b["side"]
        if d.time.iat[i] < start or i + 1 >= len(d):
            continue
        r = R.trade(d, i, s, False)
        if not r:
            continue
        fill = d.open.iat[i + 1] + s * R.SLIP + (R.SPREAD if s > 0 else 0.0)
        nr = near(d.iloc[i + 1], fill, s, R.ATR_MULT * d.atr.iat[i])
        r = dict(r, near=nr, strong=strong(d, i, s))
        out["A"].append(r)
        if not nr or r["strong"]:
            out["E"].append(r)
        if not nr:
            out["F"].append(r)
    return {k: pd.DataFrame(v) for k, v in out.items()}


def st(t, mid=None):
    pos, neg = t.pnl[t.pnl > 0].sum(), -t.pnl[t.pnl < 0].sum()
    s = dict(n=len(t), win=100 * (t.pnl > 0).mean(), net=t.pnl.sum(), pf=pos / neg if neg else float("inf"))
    if mid is not None:
        s.update(h1=t.pnl[t.bar < mid].sum(), h2=t.pnl[t.bar >= mid].sum())
    return s


def long_m5():
    import learn
    m1 = learn.load()
    m1 = m1[m1.time >= "2014-12-01"]
    return m1.set_index("time").resample("5min", label="left", closed="left").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna().reset_index()


def main():
    names = {"A": "A. Today (live rules)", "E": "E. Skip near level unless strong candle", "F": "F. Skip near level always (reference)"}
    rec = R.prepare(R.load())
    start = rec.time.iloc[0] + pd.Timedelta(days=3)
    mid = start + (rec.time.iloc[-1] - start) / 2
    r = simulate(rec, start)
    L = ["# h4b: skip near a level unless the breakout candle is strong", "",
         "Rules and pass rule: research/h4b_room_retest/PLAN_STRONG_CANDLE.md (written before this run). Stand-in levels (previous day high/low, daily pivots). 0.01 lot.", "",
         f"## Recent: {start:%d %b} to {rec.time.iloc[-1]:%d %b %Y} (halves split {mid:%d %b})", "",
         "| Version | Trades | Win % | Net $ | 1st half $ | 2nd half $ | Profit factor |", "|---|---|---|---|---|---|---|"]
    rs = {k: st(v, mid) for k, v in r.items()}
    for k, s in rs.items():
        L.append(f"| {names[k]} | {s['n']} | {s['win']:.0f} | {s['net']:+.0f} | {s['h1']:+.0f} | {s['h2']:+.0f} | {s['pf']:.2f} |")
    a = r["A"]
    L += ["", f"Recent trades near a level: {int(a.near.sum())} of {len(a)}; of those strong: {int((a.near & a.strong).sum())}. "
          f"Near & weak (skipped by E): net {a.pnl[a.near & ~a.strong].sum():+.0f} $. Near & strong (kept by E): net {a.pnl[a.near & a.strong].sum():+.0f} $."]
    print("recent done", flush=True)
    lg = R.prepare(long_m5())
    lr = simulate(lg, pd.Timestamp("2015-01-01"))
    lr = {k: v[v.bar < "2023-01-01"] for k, v in lr.items()}
    years = range(2015, 2023)
    yr = {k: v.groupby(v.bar.dt.year).pnl.sum() for k, v in lr.items()}
    L += ["", "## 2015-2022", "", "| Version | Trades | Win % | Net $ | Profit factor | " + " | ".join(map(str, years)) + " |", "|---|---|---|---|---|" + "---|" * 8]
    ls = {k: st(v) for k, v in lr.items()}
    for k, s in ls.items():
        L.append(f"| {names[k]} | {s['n']} | {s['win']:.0f} | {s['net']:+.0f} | {s['pf']:.2f} | " + " | ".join(f"{yr[k].get(y, 0):+.0f}" for y in years) + " |")
    la = lr["A"]
    L += ["", f"2015-22 near & weak (skipped by E): {int((la.near & ~la.strong).sum())} trades, net {la.pnl[la.near & ~la.strong].sum():+.0f} $. "
          f"Near & strong (kept by E): {int((la.near & la.strong).sum())} trades, net {la.pnl[la.near & la.strong].sum():+.0f} $."]
    e, b = rs["E"], rs["A"]
    better_years = sum(yr["E"].get(y, 0) > yr["A"].get(y, 0) for y in years)
    ok1 = e["net"] > b["net"] and e["h1"] > b["h1"] and e["h2"] > b["h2"] and e["pf"] > b["pf"] and e["n"] >= 30
    ok2 = ls["E"]["net"] > ls["A"]["net"] and better_years >= 5
    L += ["", "## Verdict (pass rule)", "", f"- Recent part: {'passes' if ok1 else 'fails'}.", f"- 2015-2022 part: {'passes' if ok2 else 'fails'} (E beats A in {better_years} of 8 years).",
          f"- **E is {'BETTER' if ok1 and ok2 else 'NOT BETTER'}.**"]
    # owner's own levels, information only
    hist = [json.loads(x) for x in open(R.ROOT / "data" / "manual_levels" / "history.jsonl", encoding="utf-8")]
    L += ["", "## With the owner's own levels (information only, too few trades to judge)", "", "| Breakout (server) | Side | Net $ | Near your level | Strong candle | E takes it? |", "|---|---|---|---|---|---|"]
    for b in R.breakouts(rec):
        i, s = b["i"], b["side"]
        t = rec.time.iat[i]
        utc = t.tz_localize(R.SERVER).tz_convert("UTC").tz_localize(None) + pd.Timedelta(minutes=5)
        prev = [h for h in hist if pd.Timestamp(h["saved_utc"]).tz_convert("UTC").tz_localize(None) <= utc]
        if not prev:
            continue
        tr = R.trade(rec, i, s, False)
        if not tr:
            continue
        fill, risk = rec.open.iat[i + 1], R.ATR_MULT * rec.atr.iat[i]
        nr = any(0 < s * (x - fill) <= NEAR_R * risk for x in prev[-1]["levels"])
        sg = strong(rec, i, s)
        L.append(f"| {t:%d %b %H:%M} | {'BUY' if s > 0 else 'SELL'} | {tr['pnl']:+.1f} | {'yes' if nr else 'no'} | {'yes' if sg else 'no'} | {'yes' if (not nr or sg) else 'no (skipped)'} |")
    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
