"""PLAN.md. Research only. python research/ma_loss_pause/run.py"""
import heapq
import importlib.util
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("ma_sideways_run", ROOT / "research" / "ma_sideways" / "run.py")
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
OUT = ROOT / "reports" / "ma_loss_pause"


def apply(times, ends, results, n_loss, pause):
    """times/ends in seconds; results in $. Returns a mask of taken trades."""
    taken = np.zeros(len(times), bool)
    pending, streak, until = [], 0, -1.0
    for k in range(len(times)):
        while pending and pending[0][0] <= times[k]:
            end, r = heapq.heappop(pending)
            streak = streak + 1 if r <= 0 else 0
            if streak >= n_loss:
                until, streak = end + pause, 0
        if times[k] < until:
            continue
        taken[k] = True
        heapq.heappush(pending, (ends[k], results[k]))
    return taken


RULES = (("2 losses / 60 min (MAIN)", 2, 3600), ("2 losses / 30 min", 2, 1800), ("3 losses / 60 min", 3, 3600), ("3 losses / 120 min", 3, 7200))
d = base.load()
a, _ = base.context(d)
sec = a["time"].astype("datetime64[s]").astype(np.int64)
rows = []
for i in np.flatnonzero(a["cross"]):
    if i + 2 >= len(a["c"]) or a["time"][i] < np.datetime64("2015-01-01"):
        continue
    k, r = base.trade(a, i, int(a["cross"][i]), "S1", "today")
    rows.append((sec[i] + 60, sec[min(k, len(sec) - 1)] + 60, r * 1.8, a["time"][i]))
x = pd.DataFrame(rows, columns=["t", "end", "usd", "time"])
assert x.time.max() < pd.Timestamp("2023-01-01")
new = (x.time >= "2020-01-01").to_numpy()
lines = ["# MA_M1 pause after losses in a row, 2015-2022", "", "Rules: research/ma_loss_pause/PLAN.md. $ at ATR $1.8, today-like cost, 0.01 lot.", "",
         "| rule | trades | kept % | win % | $ per trade | 2015-19 per trade | 2020-22 per trade | 2015-19 total | 2020-22 total |", "|---|---|---|---|---|---|---|---|---|"]
def line(label, m):
    t = x.usd[m]
    lines.append(f"| {label} | {m.sum()} | {100 * m.mean():.0f} | {100 * (t > 0).mean():.1f} | {t.mean():+.3f} | {x.usd[m & ~new].mean():+.3f} | {x.usd[m & new].mean():+.3f} | {x.usd[m & ~new].sum():+,.0f} | {x.usd[m & new].sum():+,.0f} |")
every = np.ones(len(x), bool)
line("no rule", every)
masks = {}
for label, n, p in RULES:
    masks[label] = apply(x.t.to_numpy(), x.end.to_numpy(), x.usd.to_numpy(), n, p)
    line(label, masks[label])
m = masks[RULES[0][0]]
ok = all(x.usd[m & per].mean() > x.usd[per].mean() and x.usd[m & per].sum() > x.usd[per].sum() for per in (~new, new))
lines += ["", f"## Verdict: {'PASS' if ok else 'FAIL'} (MAIN better per trade and in total in both periods)"]

db = sqlite3.connect(f"file:{(ROOT / 'data' / 'ma_demo_ledger.db').as_posix()}?mode=ro", uri=True)
t = pd.read_sql("SELECT open_time, close_time, net_pnl FROM trades WHERE strategy='MA_M1' AND status='CLOSED' ORDER BY open_time", db)
ts = lambda s: pd.to_datetime(s, utc=True).astype("datetime64[s, UTC]").astype("int64").to_numpy()
lines += ["", "## The real demo trades (in-sample, description only)", "", "| rule | trades | won | total $ |", "|---|---|---|---|", f"| as traded | {len(t)} | {(t.net_pnl > 0).sum()} | {t.net_pnl.sum():+.1f} |"]
for label, n, p in RULES:
    mk = apply(ts(t.open_time), ts(t.close_time), t.net_pnl.to_numpy(), n, p)
    lines.append(f"| {label} | {mk.sum()} | {(t.net_pnl[mk] > 0).sum()} | {t.net_pnl[mk].sum():+.1f} |")
OUT.mkdir(parents=True, exist_ok=True)
(OUT / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(lines))
