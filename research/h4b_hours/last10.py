"""READ-ONLY: every h4b range of the last 10 trading days, BOTH directions: when price first CLOSED beyond the line, and what the h4b rules do with it. No order, nothing in the bot changes."""
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "adapters")]
import h4b_adapter as A  # noqa: E402
from gold_unified import native_shadow as ns  # noqa: E402
from gold_unified.lock import FileLock  # noqa: E402

IST, SRV = ZoneInfo("Asia/Kolkata"), ZoneInfo("Europe/Athens")

S, MarketData, SessionBreakout = A.load()
with FileLock(ROOT / "work" / "mt5.lock", wait_s=180, ttl_s=300):
    frames, _ = A.live_frames()
mod = sys.modules[SessionBreakout.__module__]
from scalp_system.data import sessions  # noqa: E402
from scalp_system.indicators import library as ind, mtf  # noqa: E402

d = MarketData(frames["M5"], frames["H1"], S)
utc = sessions.to_local(d.t, S.instrument.server_tz, "UTC")
mins = np.asarray(utc.hour * 60 + utc.minute)
dates = np.asarray(utc.date)
vma = ind.sma(d.v, 20)
a1 = ind.atr(d.htf["high"].to_numpy(float), d.htf["low"].to_numpy(float), d.htf["close"].to_numpy(float), 14)
atr_h1 = mtf.align_htf(d.t, d.htf, S.data.htf_tf, S.data.entry_tf, {"a": a1})["a"]
c5 = frames["M5"][["time", "open", "high", "low", "close", "spread", "tick_volume"]]


def ist(i):
    return (pd.Timestamp(d.t.iloc[i]) + pd.Timedelta(minutes=5)).tz_localize(SRV).tz_convert(IST)


lines = {"in current hours": 0, "later": 0}
now_trades, later_trades = [], []
for day in sorted(set(dates))[-10:]:
    for sess, (a, b) in mod.RANGES_UTC.items():
        inr = (dates == day) & (mins >= a) & (mins < b)
        if not inr.any():
            continue
        hi, lo = d.h[inr].max(), d.l[inr].min()
        end = 13 * 60 + 30 if sess == "london" else 24 * 60              # longer hours: London until the New York range starts; New York until its session window ends
        for side, word in ((1, "BUY "), (-1, "SELL")):                   # one trade per session AND per direction
            beyond = (d.c > hi) if side > 0 else (d.c < lo)
            after = np.flatnonzero((dates == day) & (mins >= b) & (mins < end) & d.window & beyond)
            if not len(after):
                continue
            first = int(after[0])
            size, limit = hi - lo, 2 * atr_h1[first]
            lines["later" if mins[first] >= b + 180 else "in current hours"] += 1
            cand = [int(i) for i in after if d.v[i] > 1.5 * vma[i]]
            if size > limit:
                why = f"no trade at any hour: range {size:.1f} over limit {limit:.1f}"
            elif not cand:
                why = "no trade: volume too low on every breakout candle"
            else:
                j = cand[0]
                later = mins[j] >= b + 180
                dist = min((d.c[j] - lo) if side > 0 else (hi - d.c[j]), 1.5 * d.atr[j])
                r = ns.replay("forward_h4b_native", side, str(d.t.iloc[j]), d.c[j] - side * dist, None, c5, signal_close=float(d.c[j]), atr=float(d.atr[j]))
                when = f"volume ok {ist(j):%H:%M}" + (" AFTER current hours" if later else "")
                if r.state == "rejected":
                    why = f"{when}: refused ({r.rule[:30]})"
                else:
                    pnl = (r.exit_fill - r.entry_fill) * side if r.state == "closed" else (float(d.c[-1]) - r.entry_fill) * side
                    why = f"{when}: {r.rule if r.state == 'closed' else 'open'} {pnl:+.1f} $"
                    (later_trades if later else now_trades).append(pnl)
            print(f"{day:%d-%b} {'London ' if sess == 'london' else 'NewYork'} {word} {hi if side > 0 else lo:8.1f} | first close beyond {ist(first):%H:%M} | {why}")

print("\nfirst close beyond a line:", lines)
for name, t in (("trades in CURRENT hours", now_trades), ("trades ONLY the longer hours add", later_trades)):
    print(f"{name}: {len(t)}, winners {sum(x > 0 for x in t)}, total {sum(t):+.1f} $ (0.01 lot, recorded spread)")
