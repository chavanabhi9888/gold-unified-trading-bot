"""Break filter on MA 1m and Level bounce (PLAN.md). Research only. Writes reports/break_filter/REPORT.md."""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports" / "break_filter" / "REPORT.md"
SRC = ROOT / "reports" / "ma_any_of_three"


def mod(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def windows(t, o, h, l, c):
    """t = server epoch seconds of M1 candles. Returns {day: (up_start, dn_start)} (block from start to start+3600)."""
    m = pd.DataFrame(dict(t=np.asarray(t, np.int64), o=o, h=h, l=l, c=c))
    m["day"] = m.t // 86400
    dd = m.groupby("day").agg(o=("o", "first"), h=("h", "max"), l=("l", "min"), n=("c", "size"))
    f = m.assign(b=m.t // 300 * 300).groupby("b").agg(day=("day", "first"), c=("c", "last")).reset_index()
    f["sod"] = f.b % 86400
    f = f[(f.sod >= 3600) & (f.sod <= 21 * 3600 + 55 * 60)]
    out, prev = {}, None
    for day in dd.index:
        if prev is not None:
            pdh, pdl, do = dd.at[prev, "h"], dd.at[prev, "l"], dd.at[day, "o"]
            x = f[f.day == day]
            up = x.b[(x.c > pdh)].min() + 300 if do < pdh and (x.c > pdh).any() else None
            dn = x.b[(x.c < pdl)].min() + 300 if do > pdl and (x.c < pdl).any() else None
            out[day] = (up, dn)
        if dd.at[day, "n"] >= 600:
            prev = day
    return out


def blocked(W, T, s):
    up, dn = W.get(int(T) // 86400, (None, None))
    if s < 0 and up is not None and up <= T <= up + 3600:
        return True
    if s > 0 and dn is not None and dn <= T <= dn + 3600:
        return True
    return False


def ma_part(L):
    tm = pd.read_parquet(ROOT / "work" / "ma_range2h_tick_m1.parquet")
    Wt = windows(tm.time, tm.open, tm.high, tm.low, tm.close)
    tk = pd.read_csv(SRC / "ticks.csv")
    tk["blk"] = [blocked(Wt, t, s) for t, s in zip(tk.t0, tk.s)]

    base = mod("ma_sideways_run", ROOT / "research" / "ma_sideways" / "run.py")
    d = base.load()
    a, _ = base.context(d)
    side = pd.Series(a["cross"], index=pd.to_datetime(a["time"]))
    side = side[side != 0]
    ts = d.time.astype("datetime64[s]").astype("int64").to_numpy()
    Wh = windows(ts, d.open.to_numpy(), d.high.to_numpy(), d.low.to_numpy(), d.close.to_numpy())
    hs = pd.read_csv(SRC / "history.csv", parse_dates=["time"])
    hs = hs[hs.time < "2023-01-01"].copy()
    hs["s"] = side.reindex(hs.time).to_numpy()
    print("history side missing:", int(hs.s.isna().sum()), "of", len(hs), flush=True)
    sig = hs.time.astype("datetime64[s]").astype("int64").to_numpy() + 60
    hs["blk"] = [blocked(Wh, t, s) for t, s in zip(sig, hs.s.fillna(0))]
    hs["ds"] = np.where(hs.time.dt.year <= 2019, "2015-19", "2020-22")

    data = {"ticks DEV": tk[tk.ds == "DEV"], "ticks OOS": tk[tk.ds == "OOS"], "2015-19": hs[hs.ds == "2015-19"], "2020-22": hs[hs.ds == "2020-22"]}
    L += ["## MA 1m (live ADX rule = A)", "", "| | " + " | ".join(data) + " |", "|---|" + "---|" * len(data)]
    rowA, rowF, rowS, better = [], [], [], 0
    for c, x in data.items():
        a_ = x[x.A.astype(bool)]
        f_ = a_[~a_.blk]
        sk = a_[a_.blk]
        rowA.append(f"{a_.usd.sum():+.0f} ({len(a_)})")
        rowF.append(f"{f_.usd.sum():+.0f} ({len(f_)})")
        rowS.append(f"{sk.usd.sum():+.0f} ({len(sk)}, {sk.usd.mean() if len(sk) else 0:+.2f}/trade)")
        better += f_.usd.sum() > a_.usd.sum()
    L += ["| A live: total $ (trades) | " + " | ".join(rowA) + " |", "| A + break filter | " + " | ".join(rowF) + " |",
          "| Skipped trades: $ (count, per trade) | " + " | ".join(rowS) + " |", "",
          f"**MA 1m: filter better in {better} of 4 columns -> {'HELPS' if better == 4 else 'NOT BETTER'}.**", ""]


def bounce_part(L):
    src = (ROOT / "research" / "sr_retest_touch4" / "run.py").read_text(encoding="utf-8")
    src = src.split("# ------------------------------------------------------------------ report")[0]
    assert src.count('if x["signal"]:') == 1
    src = src.replace('if x["signal"]:', 'if x["signal"] and not (USE_FILTER and blocked(W, int(ce), x["side"])):')
    src = src.replace('ROOT = Path(__file__).resolve().parents[2]', 'ROOT = Path(r"%s")' % ROOT)
    ns = dict(__name__="sr_replay", blocked=blocked, USE_FILTER=False)
    exec(compile(src, "sr_replay", "exec"), ns)
    ns["W"] = windows(ns["t1"], ns["O"], ns["H"], ns["L"], ns["C"])
    HIST, NOW, T15 = ns["HIST"], int(ns["t1"][-1]) + 60, ns["T15"]
    periods = {"A) owner levels": (min(h["srv"] for h in HIST), NOW, ns["owner_levels"]), "B) pivot proxy": (int(T15[0]) + 3 * 86400, NOW, ns["pivot_levels"])}
    L += ["## Level bounce (SR_M15)", "", "| Period | Slippage | LIVE trades | LIVE total $ | FILTER trades | FILTER total $ | Change $ |", "|---|---|---|---|---|---|---|"]
    tot = {}
    for pn, (st, en, fn) in periods.items():
        for slip in (0.12, 0.30):
            for use in (False, True):
                ns["USE_FILTER"] = use
                r = ns["run"](st, en, fn, 2.0, False, slip)
                tot[(pn, slip, use)] = (len(r), r.pnl.sum() if len(r) else 0.0)
            a_, f_ = tot[(pn, slip, False)], tot[(pn, slip, True)]
            L.append(f"| {pn} {pd.to_datetime(st, unit='s'):%d %b}-{pd.to_datetime(en, unit='s'):%d %b} | {slip} | {a_[0]} | {a_[1]:+.1f} | {f_[0]} | {f_[1]:+.1f} | {f_[1] - a_[1]:+.1f} |")
    ok = all(tot[("B) pivot proxy", s, True)][1] > tot[("B) pivot proxy", s, False)][1] for s in (0.12, 0.30)) and \
        tot[("A) owner levels", 0.12, True)][1] >= tot[("A) owner levels", 0.12, False)][1] - 10
    L += ["", f"**Level bounce: {'HELPS' if ok else 'NOT BETTER'}.**", ""]


def main():
    L = ["# Break filter: skip trades against a fresh break of yesterday's high / low", "",
         "Plan and pass rule: research/break_filter/PLAN.md (written before this run). Research only.", ""]
    ma_part(L)
    print("\n".join(L), flush=True)
    bounce_part(L)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
