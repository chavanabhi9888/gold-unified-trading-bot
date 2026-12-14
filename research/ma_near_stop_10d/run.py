"""PLAN.md. READ-ONLY, observational. python run.py -> reports/ma_near_stop_10d/REPORT.md (+ trades.csv)."""
import sqlite3, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "dashboard_web")]
import MetaTrader5 as mt5
from extras import DEMO_SYMBOL, DEMO_TERMINAL
from gold_unified.lock import FileLock

OUT = ROOT / "reports" / "ma_near_stop_10d"; OUT.mkdir(parents=True, exist_ok=True)
with FileLock(ROOT / "work" / "mt5.lock", wait_s=30, ttl_s=200):
    assert mt5.initialize(path=DEMO_TERMINAL, timeout=15000), mt5.last_error()
    try:
        tk = mt5.copy_ticks_range(DEMO_SYMBOL["GOLD"], datetime(2026, 11, 29, tzinfo=timezone.utc), datetime.now(timezone.utc) + timedelta(hours=4), mt5.COPY_TICKS_ALL)
    finally:
        mt5.shutdown()
tk = pd.DataFrame(tk); tk = tk[(tk.bid > 0) & (tk.ask > 0)].reset_index(drop=True)
TMS, BID, ASK = tk.time_msc.to_numpy(np.int64), tk.bid.to_numpy(float), tk.ask.to_numpy(float)
db = sqlite3.connect(f"file:{(ROOT / 'data' / 'ma_demo_ledger.db').as_posix()}?mode=ro", uri=True)
T = pd.read_sql("select ticket,direction,open_time,open_price,sl_initial,sl_current,close_time,close_price,exit_reason,net_pnl from trades where strategy like 'MA_M1%' and status='CLOSED' and open_time>='2026-11-30' and ticket<>2400121302 order by open_time", db)
db.close()
T["open_utc"] = pd.to_datetime(T.open_time, utc=True).dt.tz_convert(None); T["close_utc"] = pd.to_datetime(T.close_time, utc=True).dt.tz_convert(None)
T["ledger_stop"] = T.exit_reason.str.contains("initial stop", case=False)
assert len(T) == 72
# a trade closed by its stop after the stop was only nudged (0.25 or less) from the initial level is an initial-stop loss, whatever label the ledger gave it
T["nudged_stop"] = T.exit_reason.str.contains("stop", case=False) & ((T.sl_current - T.sl_initial).abs() <= 0.25) & (T.net_pnl < 0) & ~T.ledger_stop
ms = lambda ts: int(pd.Timestamp(ts).value // 1_000_000)
H = 2                                                                         # broker clock = UTC + 2 (checked in research/ma_early_loss_10d: 71 of 72 entries matched a tick)

def first(a, level, start=0):
    j = np.flatnonzero(a[start:] >= level)
    return None if not len(j) else start + int(j[0])

rows = []
for _, r in T.iterrows():
    d = float(r.direction)
    s = np.searchsorted(TMS, ms(r.open_utc) + H * 3600_000)
    e = np.searchsorted(TMS, ms(r.close_utc) + H * 3600_000)
    px = BID[s:e + 1] if d > 0 else ASK[s:e + 1]
    chart = BID[s:e + 1]                                                       # what a bid chart shows
    f = d * (px - r.open_price); fc = d * (chart - r.open_price)
    sl = abs(r.open_price - r.sl_initial)
    trig = np.flatnonzero(f <= -sl)
    hit = len(trig) > 0
    nudged = bool(r.nudged_stop)
    if hit:
        k = int(trig[0]); f, fc = f[: k + 1], fc[: k + 1]
        px = px[: k + 1]; e = s + k
    t = (TMS[s: s + len(f)] - TMS[s]) / 1000.0
    dist = f + sl
    c = int(np.argmin(dist))                                                   # closest approach (first if tied)
    low = float(f[c])
    row = dict(ticket=r.ticket, side="BUY" if d > 0 else "SELL", entry_time=r.open_utc + timedelta(hours=5, minutes=30), entry=r.open_price, sl=r.sl_initial, sl_dist=sl, ledger_stop=bool(r.ledger_stop), trigger_found=hit, nudged=nudged,
               closest_price=float(px[c]), min_dist=float(dist[c]), mae=-low, t_closest=float(t[c]), mfe_before=float(f[: c + 1].max()), net=float(r.net_pnl), duration=float(t[-1]),
               chart_min_dist=float((d * (chart - r.open_price) + sl).min()))
    after = f[c:]; ta = t[c:]
    rv = np.flatnonzero(after >= low + 0.5)
    row["t_reversal"] = float(ta[rv[0]] - t[c]) if len(rv) else np.nan
    for name, lvl in (("be", 0.0), ("p1", 1.0), ("p2", 2.0), ("p3", 3.0), ("p5", 5.0)):
        j = np.flatnonzero(after >= lvl)
        row[f"t_{name}"] = float(ta[j[0]] - t[c]) if len(j) else np.nan
    row["max_recovery"] = float(after.max())
    row["max_after_low_from_low"] = float(after.max() - low)
    rows.append(row)
X = pd.DataFrame(rows)
X["group"] = np.where(X.ledger_stop | X.trigger_found | X.nudged, "A hit SL", np.where(X.min_dist <= 1.5, "B near-stop", "C never close"))      # the ledger is the truth for a stop-out; ticks that went through the SL count too
odd = X[(~X.ledger_stop) & X.trigger_found]
ths = [0.10, 0.25, 0.50, 1.00, 1.50]
B = X[X.group == "B near-stop"]
Aset = X[X.group == "A hit SL"]
# verification of the stop levels: the trigger tick versus the ledger close
ver_gap = []
for _, r in T[T.ledger_stop].iterrows():
    x = X[X.ticket == r.ticket].iloc[0]
    ver_gap.append(abs(r.direction * (r.close_price - r.open_price) + x.sl_dist))
X.to_csv(OUT / "trades.csv", index=False)

mins = lambda s: s / 60.0
def stats(v):
    v = v.dropna()
    return "n/a (none)" if not len(v) else f"{mins(v.median()):.1f} / {mins(v.mean()):.1f} / {mins(v.min()):.1f} / {mins(v.max()):.1f} (n={len(v)})"
prof = lambda g: int((g.net > 0).sum())
L = ["# MA 1m: trades that came close to the initial stop, did not hit it, and later made money", "",
     "Observational, read-only. Plan (written before the result): `research/ma_near_stop_10d/PLAN.md`. Code: `research/ma_near_stop_10d/run.py`. Nothing in the bot, configuration, approval files, hashes or live folder was touched; no approval code; no stop setting is tested or recommended.", "",
     "## 1. Data and verification", "",
     f"- 72 closed MA 1m trades (30 Nov to 7 Dec 2026): {int((X.side == 'BUY').sum())} BUY, {int((X.side == 'SELL').sum())} SELL. The trade opened on 7 Dec 04:04 UTC (ticket 2400121302, open when the study was ordered) is excluded. Real ticks: {len(TMS):,} bid/ask ticks (broker clock = UTC + 2).",
     f"- Initial stop distances in the ledger: {X.sl_dist.round(2).value_counts().sort_index().to_dict()} (the first days used smaller stops; each trade is measured against its own stop).",
     f"- Executable trigger: BUY = bid at or below the stop, SELL = ask at or above the stop. The ledger says 'initial stop' for {int(X.ledger_stop.sum())} trades, but the terminal's tick history reaches the stop level on only {int(X[X.ledger_stop].trigger_found.sum())} of them: on the other {int((X.ledger_stop & ~X.trigger_found).sum())} the closest tick stayed a median of {X[X.ledger_stop & ~X.trigger_found].min_dist.median():.2f} short of the stop (largest {X[X.ledger_stop & ~X.trigger_found].min_dist.max():.2f}). "
     "The broker's server decides the stop with its own tick stream, and the terminal's copy misses some extreme ticks. **So the ledger is used as the truth for 'the SL was hit' (group A), and the tick distance is accurate only to about this error: the $0.10 and $0.25 bands are blurred.**",
     f"- {len(odd)} more trades are labelled 'trailing stop hit' with the stop at the initial level and their ticks went through the initial SL; counted as hit: tickets {', '.join(str(int(x)) for x in odd.ticket)}.",
     f"- {int((X.nudged & ~X.trigger_found).sum())} more trades are also labelled 'trailing stop hit' although the stop had only been nudged 0.01-0.02 from the initial level (final loss equal to the initial stop): they are initial-stop losses and counted as hit (tickets {', '.join(str(int(x)) for x in X[X.nudged & ~X.trigger_found].ticket)}). Without this correction they would look like trades that nearly hit the SL and lost.", "",
     "## 2. The four groups (separate)", "", "| group | trades | closed in profit | closed at a loss |", "|---|---|---|---|"]
for g in ("A hit SL", "B near-stop", "C never close"):
    s = X[X.group == g]
    L.append(f"| {g} | {len(s)} | {prof(s)} | {int((s.net <= 0).sum())} |")
L += ["", "A = the initial SL was actually hit (ledger stop-out, or the executable price went through it and the trade closed there). B = never triggered, but came within 1.50 of it. C = never closer than 1.50.", "",
      "## 3. Table A: near-stop reversal summary", "",
      "Cumulative (a trade is in every threshold it passes) and unique bands (each trade once). Only trades that did NOT hit the SL.", "",
      "| distance from SL | trades (cumulative) | eventually profitable | eventually losing | unique band | trades in band | profitable | losing |", "|---|---|---|---|---|---|---|---|"]
lo = 0.0
for th in ths:
    cu = B[B.min_dist <= th]; bd = B[(B.min_dist > lo) & (B.min_dist <= th)] if th != 0.10 else B[B.min_dist <= th]
    L.append(f"| within ${th:.2f} | {len(cu)} | {prof(cu)} | {len(cu) - prof(cu)} | {'<= 0.10' if th == 0.10 else f'{lo:.2f} to {th:.2f}'} | {len(bd)} | {prof(bd)} | {len(bd) - prof(bd)} |")
    lo = th
L += [f"| **unique total (<= 1.50)** | **{len(B)}** | **{prof(B)}** | **{len(B) - prof(B)}** | | | | |", ""]
L += ["## 4. Table B: reversal timing (minutes from the closest approach: median / average / min / max)", "",
      f"A reversal is counted when the executable price is 0.50 above the low (confirmed bounce). n = trades that reached it.", "",
      "| distance from SL | recovery begins (+0.50) | to break-even | to +$1 | to +$3 | to +$5 |", "|---|---|---|---|---|---|"]
for th in ths:
    cu = B[B.min_dist <= th]
    L.append(f"| within ${th:.2f} (n={len(cu)}) | {stats(cu.t_reversal)} | {stats(cu.t_be)} | {stats(cu.t_p1)} | {stats(cu.t_p3)} | {stats(cu.t_p5)} |")
L += ["", "Only the profitable near-stop trades:", "", "| distance from SL | recovery begins | to break-even | to +$1 | to +$3 | to +$5 |", "|---|---|---|---|---|---|"]
for th in ths:
    cu = B[(B.min_dist <= th) & (B.net > 0)]
    L.append(f"| within ${th:.2f} (n={len(cu)}) | {stats(cu.t_reversal)} | {stats(cu.t_be)} | {stats(cu.t_p1)} | {stats(cu.t_p3)} | {stats(cu.t_p5)} |")
L += ["", "Time from the ENTRY to the closest approach (near-stop trades, minutes median / average / min / max): " + stats(B.t_closest) + ". Total trade duration: " + stats(B.duration) + ".", "",
      "## 5. How far did they recover, and how did they end", "", "| distance from SL | recovered to entry | reached +$1 | +$2 | +$3 | +$5 | closed profit |", "|---|---|---|---|---|---|---|"]
for th in ths:
    cu = B[B.min_dist <= th]
    L.append(f"| within ${th:.2f} (n={len(cu)}) | {int(cu.t_be.notna().sum())} | {int(cu.t_p1.notna().sum())} | {int(cu.t_p2.notna().sum())} | {int(cu.t_p3.notna().sum())} | {int(cu.t_p5.notna().sum())} | {prof(cu)} |")
L += ["", f"Counts include trades that had already been in profit before the closest approach; {int((B.mfe_before >= 1).sum())} of the {len(B)} near-stop trades had been at +$1 or better BEFORE they came close to the stop.", "",
      "## 6. Table C: trade by trade (group B, near-stop, sorted by distance; times in minutes; IST)", "",
      "| trade | side | entry time | entry | initial SL | closest price | distance from SL | mins to closest | reversal after (mins) | to break-even (mins) | max recovery | final P&L |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
fm = lambda v: "never" if pd.isna(v) else f"{v / 60:.1f}"
for _, r in B.sort_values("min_dist").iterrows():
    L.append(f"| {r.ticket} | {r.side} | {r.entry_time:%d %b %H:%M} | {r.entry:.2f} | {r.sl:.2f} | {r.closest_price:.2f} | {r.min_dist:.2f} | {r.t_closest / 60:.1f} | {fm(r.t_reversal)} | {fm(r.t_be)} | {r.max_recovery:+.2f} | {r.net:+.2f} |")
L += ["", "The full table for all 72 trades, including groups A and C, is in `reports/ma_near_stop_10d/trades.csv`.", "",
      "## 7. Chart versus executable stop trigger", ""]
chartB = X[(X.chart_min_dist <= 1.5) & ~(X.ledger_stop & X.trigger_found)]
L += [f"- SELL stops trigger on the ASK, which is about 0.26 above the bid line of a normal chart. On a bid-only chart, {int(((X.chart_min_dist <= 1.5) != (X.min_dist <= 1.5)).sum())} trades would sit in a different near-stop class (within 1.50) than they do on executable prices.",
      f"- Average distance difference chart vs executable for SELL trades: {(X[X.side == 'SELL'].chart_min_dist - X[X.side == 'SELL'].min_dist).mean():+.2f}; for BUY trades: {(X[X.side == 'BUY'].chart_min_dist - X[X.side == 'BUY'].min_dist).mean():+.2f}.", ""]
nB, nP = len(B), prof(B)
reach3 = int(B.t_p3.notna().sum()); reach5 = int(B.t_p5.notna().sum())
bp = B[B.net > 0]
L += ["## 8. Final conclusion (answers)", "",
      f"1. **Out of 72 trades, {nP} came within $1.50 of the initial SL without hitting it and closed in profit** ({len(B)} came that close and survived; {len(B) - nP} of them closed at a loss). Within $0.50: {prof(B[B.min_dist <= 0.5])} of {len(B[B.min_dist <= 0.5])}; within $0.25: {prof(B[B.min_dist <= 0.25])} of {len(B[B.min_dist <= 0.25])}; within $0.10: {prof(B[B.min_dist <= 0.1])} of {len(B[B.min_dist <= 0.1])}.",
      f"2. That is **{100 * nP / 72:.1f}%** of all 72 trades. For reference: {len(Aset)} trades ({100 * len(Aset) / 72:.0f}%) hit the SL, {int((X.group == 'C never close').sum())} ({100 * (X.group == 'C never close').sum() / 72:.0f}%) never came closer than $1.50.",
      f"3. **{100 * nP / max(nB, 1):.0f}%** of the near-stop trades ({nP} of {nB}) eventually closed in profit.",
      f"4. The profitable ones came within a median of ${bp.min_dist.median():.2f} of the SL (closest ${bp.min_dist.min():.2f}, widest ${bp.min_dist.max():.2f}); the losing near-stop ones within a median of ${B[B.net <= 0].min_dist.median() if (B.net <= 0).any() else float('nan'):.2f}.",
      f"5. From the closest approach the confirmed bounce (+0.50) took a median of {mins(bp.t_reversal.median()):.1f} min, break-even a median of {mins(bp.t_be.median()):.1f} min (average {mins(bp.t_be.mean()):.1f}, min {mins(bp.t_be.min()):.1f}, max {mins(bp.t_be.max()):.1f}), among the profitable near-stop trades.",
      f"6. **{reach3} of the {nB} near-stop trades later reached +$3, and {reach5} reached +$5** (the level where the bot's profit lock starts).",
      f"7. Evidence to investigate a stop-management improvement: **only a first look.** {nB} near-stop trades in one week, one market mood (high volatility), no tick history before this week; the closest approach is only known afterwards, so these numbers describe what happened, not something a rule could have used live. "
      f"The count, the {100 * nP / max(nB, 1):.0f}% survival rate and the timing say whether the question deserves a larger study; they do not justify a stop change, and none is proposed here. A proper study would need tick data from years (not only this week) so that thousands of trades, both near-stop survivors and the trades that really hit the stop, can be compared the same way.", "",
      "## 9. Limits", "",
      "- 72 trades, one week, one volatility mood; no significance claim.",
      "- Ticks are the broker's quote ticks (no order book, no real stop-order queue). The bot's stop is a server-side stop at the broker; ticks show when the executable price crossed it.",
      "- The closest approach is a hindsight measure. The reversal is defined by a 0.50 bounce so that it could be recognised in real time, but 0.50 is a convention; a different bounce size moves the 'reversal begins' times.",
      "- Trades are measured against their own initial stop (the first days used smaller stops than 6.00).",
      "- The ledger close time is when the bot recorded the close; for stop-outs the real fill time is the first trigger tick."]
(OUT / "REPORT.md").write_text("\n".join(L) + "\n", encoding="utf-8")
print("\n".join(L))
