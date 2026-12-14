"""Demo performance metrics and daily / weekly / monthly reports.
Only CLOSED trades count as completed wins or losses. Open trades are listed separately. Demo results are never mixed with backtests or shadow results;
the shadow-versus-demo comparison joins them by signal id and shows both side by side."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from .ledger import DemoLedger

IST = ZoneInfo("Asia/Kolkata")
EMPTY = dict(trades=0, wins=0, losses=0, breakeven=0, win_rate=None, net_pnl=0.0, gross_profit=0.0, gross_loss=0.0, profit_factor=None, expectancy_r=None,
             expectancy_usd=None, avg_win=None, avg_loss=None, best=None, worst=None, avg_slippage=None, total_costs=0.0,
             protective_exits=0, protective_pnl=0.0, strategy_exits=0)


def performance(trades: list[dict]) -> dict:
    """Statistics over CLOSED trades only."""
    t = [x for x in trades if x.get("status") == "CLOSED" and x.get("net_pnl") is not None]
    if not t:
        return dict(EMPTY)
    pnl = np.array([x["net_pnl"] for x in t], dtype=float)
    r = np.array([x["net_r"] for x in t if x.get("net_r") is not None], dtype=float)
    wins, losses = pnl[pnl > 0], pnl[pnl < 0]
    gp, gl = float(wins.sum()), float(-losses.sum())
    prot = [x for x in t if x.get("exit_type") == "protective_tp"]
    return dict(protective_exits=len(prot), protective_pnl=float(sum(x["net_pnl"] for x in prot)), strategy_exits=len(t) - len(prot), trades=len(t), wins=int((pnl > 0).sum()), losses=int((pnl < 0).sum()), breakeven=int((pnl == 0).sum()), win_rate=float((pnl > 0).mean()), net_pnl=float(pnl.sum()),
                gross_profit=gp, gross_loss=gl, profit_factor=(gp / gl) if gl > 0 else None, expectancy_r=float(r.mean()) if len(r) else None, expectancy_usd=float(pnl.mean()),
                avg_win=float(wins.mean()) if len(wins) else None, avg_loss=float(losses.mean()) if len(losses) else None, best=float(pnl.max()), worst=float(pnl.min()),
                avg_slippage=float(np.mean([x["slippage_open"] or 0.0 for x in t])), total_costs=float(sum((x.get("commission") or 0) + (x.get("swap") or 0) + (x.get("fee") or 0) for x in t)))


def equity_stats(snaps: list[dict], start_balance: float | None) -> dict:
    if not snaps:
        return dict(start_balance=start_balance, balance=start_balance, equity=start_balance, max_drawdown_pct=0.0, max_drawdown_usd=0.0, peak_equity=start_balance)
    eq = np.array([s["equity"] for s in snaps], dtype=float)
    base = start_balance if start_balance else eq[0]
    curve = np.concatenate(([base], eq))
    peak = np.maximum.accumulate(curve)
    dd = curve - peak
    i = int(dd.argmin())
    return dict(start_balance=base, balance=snaps[-1]["balance"], equity=float(eq[-1]), max_drawdown_usd=float(-dd.min()), max_drawdown_pct=float(100 * dd.min() / peak[i]) if peak[i] else 0.0,
                peak_equity=float(peak.max()))


def _to_ist(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series, utc=True).dt.tz_convert(IST)


def period_table(trades: list[dict], freq: str) -> pd.DataFrame:
    """freq: 'D' (IST day), 'W' (week starting Monday), 'M' (month). Closed trades only, by close time."""
    t = pd.DataFrame([x for x in trades if x.get("status") == "CLOSED" and x.get("net_pnl") is not None])
    if t.empty:
        return pd.DataFrame(columns=["period", "trades", "wins", "losses", "net_pnl"])
    c = _to_ist(t["close_time"])
    key = c.dt.strftime("%Y-%m-%d") if freq == "D" else (c - pd.to_timedelta(c.dt.day_of_week, unit="D")).dt.strftime("%Y-%m-%d") if freq == "W" else c.dt.strftime("%Y-%m")
    g = t.assign(period=key).groupby("period")
    return pd.DataFrame(dict(trades=g.size(), wins=g["net_pnl"].apply(lambda s: int((s > 0).sum())), losses=g["net_pnl"].apply(lambda s: int((s < 0).sum())), net_pnl=g["net_pnl"].sum().round(2))).reset_index()


def breakdown(trades: list[dict], field: str) -> pd.DataFrame:
    rows = []
    for k in sorted({x[field] for x in trades if x.get("status") == "CLOSED"}):
        p = performance([x for x in trades if x[field] == k])
        rows.append(dict(**{field: k}, trades=p["trades"], wins=p["wins"], losses=p["losses"], win_rate=p["win_rate"], net_pnl=p["net_pnl"], profit_factor=p["profit_factor"], expectancy_r=p["expectancy_r"]))
    return pd.DataFrame(rows)


def exit_types(trades: list[dict]) -> pd.DataFrame:
    """Closed trades grouped by HOW they exited. 'protective_tp' (the artificial 10R safety-net target) is NOT a strategy exit and is always shown on its own row."""
    t = pd.DataFrame([x for x in trades if x.get("status") == "CLOSED"])
    if t.empty:
        return pd.DataFrame(columns=["exit_type", "kind", "trades", "net_pnl"])
    t["exit_type"] = t["exit_type"].fillna("unknown")
    kind = {"protective_tp": "PROTECTIVE (not a strategy exit)", "manual": "manual / outside the strategy", "kill_switch": "safety (kill switch)", "protection_failure": "safety (protection failed)",
            "stop_out": "broker stop-out"}
    g = t.groupby("exit_type")["net_pnl"].agg(["count", "sum"]).reset_index()
    g["kind"] = g["exit_type"].map(lambda e: kind.get(e, "strategy exit"))
    return g.rename(columns={"count": "trades", "sum": "net_pnl"})[["exit_type", "kind", "trades", "net_pnl"]].round({"net_pnl": 2})


def decisions_summary(led: DemoLedger, since_iso: str | None = None) -> dict:
    q = "SELECT decision, reasons FROM decisions" + (" WHERE ts_utc>=?" if since_iso else "")
    rows = led.rows(q, (since_iso,) if since_iso else ())
    out = {"ACCEPT": 0, "REJECT": 0}
    why: dict[str, int] = {}
    for r in rows:
        out[r["decision"]] = out.get(r["decision"], 0) + 1
        if r["decision"] == "REJECT":
            for x in json.loads(r["reasons"]):
                k = x.split(":")[0]
                why[k] = why.get(k, 0) + 1
    out["top_rejections"] = dict(sorted(why.items(), key=lambda kv: -kv[1])[:8])
    return out


def shadow_vs_demo(led: DemoLedger, shadow_db: str | Path) -> dict:
    """Join demo trades and decisions to the shadow ledger by signal id (shadow ledger opened READ-ONLY)."""
    out = dict(shadow_available=False)
    p = Path(shadow_db)
    if not p.exists():
        return out
    sh = sqlite3.connect(f"file:{p.as_posix()}?mode=ro", uri=True)
    sh.row_factory = sqlite3.Row
    strategies = [r["strategy"] for r in led.rows("SELECT DISTINCT strategy FROM signals_seen")] or []
    shadow_sig = {r["signal_id"]: dict(r) for r in sh.execute("SELECT signal_id, strategy, market, signal_class, portfolio_status, status FROM signals")}
    shadow_res = {r["signal_id"]: dict(r) for r in sh.execute("SELECT signal_id, r_net, entry_fill, exit_fill, exit_time FROM shadow_results")}
    sh.close()
    demo_trades = {t["signal_id"]: t for t in led.rows("SELECT * FROM trades")}
    dec = {d["signal_id"]: d for d in led.rows("SELECT signal_id, decision, reasons FROM decisions ORDER BY id")}
    rows = []
    for sid, d in dec.items():
        s = shadow_sig.get(sid)
        t = demo_trades.get(sid)
        rows.append(dict(signal_id=sid, strategy=d.get("strategy") or (s or {}).get("strategy"), in_shadow=s is not None, demo_decision=d["decision"],
                         demo_status=(t or {}).get("status"), demo_net_r=(t or {}).get("net_r"), shadow_r=(shadow_res.get(sid) or {}).get("r_net"),
                         demo_slippage=(t or {}).get("slippage_open")))
    df = pd.DataFrame(rows)
    out.update(shadow_available=True, signals_in_both=int(df["in_shadow"].sum()) if len(df) else 0, demo_signals=len(df))
    paired = df[(df["demo_status"] == "CLOSED") & df["shadow_r"].notna()] if len(df) else df
    out["paired_closed"] = len(paired)
    if len(paired):
        out.update(avg_demo_r=float(paired["demo_net_r"].mean()), avg_shadow_r=float(paired["shadow_r"].mean()), avg_difference_r=float((paired["demo_net_r"] - paired["shadow_r"]).mean()),
                   avg_slippage=float(paired["demo_slippage"].mean()))
    out["table"] = df
    return out


def _fmt(x, nd=2):
    return "n/a" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:,.{nd}f}"


def period_report(led: DemoLedger, period: str, now_utc: datetime | None = None, shadow_db: str | Path | None = None) -> str:
    """period: daily | weekly | monthly. Window = the last full IST day / ISO week / calendar month containing 'now' minus one unit (or the current one if requested via now)."""
    now_utc = now_utc or datetime.now(timezone.utc)
    n = now_utc.astimezone(IST)
    if period == "daily":
        start = n.replace(hour=0, minute=0, second=0, microsecond=0)
        label = start.strftime("%A %Y-%m-%d")
    elif period == "weekly":
        start = (n - timedelta(days=n.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
        label = f"week starting {start:%Y-%m-%d}"
    else:
        start = n.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        label = start.strftime("%B %Y")
    start_utc = start.astimezone(timezone.utc).isoformat(timespec="seconds")
    closed_all = led.closed_trades()
    closed = [t for t in closed_all if t["close_time"] and pd.Timestamp(t["close_time"]) >= pd.Timestamp(start_utc)]
    opened = led.rows("SELECT * FROM trades WHERE open_time>=?", (start_utc,))
    open_now = led.open_trades()
    snaps = led.rows("SELECT * FROM equity_snapshots WHERE ts_utc>=? ORDER BY id", (start_utc,))
    allsnaps = led.rows("SELECT * FROM equity_snapshots ORDER BY id")
    start_bal = float(led.get_state("start_balance") or (allsnaps[0]["balance"] if allsnaps else 0) or 0)
    perf, cum = performance(closed), performance(closed_all)
    L = [f"# DEMO EXECUTION {period.upper()} REPORT: {label}", "",
         f"Generated {n:%Y-%m-%d %H:%M} IST. **Demo account only. Results are demo-execution results, separate from backtests and from the shadow forward test.** "
         "Only closed trades count as wins or losses; open trades are listed separately.", ""]
    L += ["## Account", "", f"- Starting balance (first look): **${_fmt(start_bal)}**"]
    if snaps:
        L += [f"- Balance / equity at the start of the period: ${_fmt(snaps[0]['balance'])} / ${_fmt(snaps[0]['equity'])}", f"- Balance / equity now: ${_fmt(snaps[-1]['balance'])} / ${_fmt(snaps[-1]['equity'])}"]
    elif allsnaps:
        L += [f"- Last known balance / equity: ${_fmt(allsnaps[-1]['balance'])} / ${_fmt(allsnaps[-1]['equity'])} (no snapshot in this period)"]
    es = equity_stats(allsnaps, start_bal or None)
    L += [f"- Maximum drawdown since the start: **{_fmt(es['max_drawdown_pct'])}%** (${_fmt(abs(es['max_drawdown_usd']))})", ""]
    L += ["## Closed trades in this period", "",
          f"Trades **{perf['trades']}**, wins {perf['wins']}, losses {perf['losses']}, win rate {_fmt(100 * perf['win_rate'], 1) + '%' if perf['win_rate'] is not None else 'n/a'}; "
          f"net P&L **${_fmt(perf['net_pnl'])}** (after commission and swap: costs ${_fmt(perf['total_costs'])}); profit factor {_fmt(perf['profit_factor'])}; "
          f"net expectancy {_fmt(perf['expectancy_r'], 3)} R per trade (${_fmt(perf['expectancy_usd'])})." if perf["trades"] else "_no trade closed in this period_", ""]
    if closed:
        df = pd.DataFrame(closed)[["strategy", "symbol", "direction", "lots", "open_time", "close_time", "open_price", "close_price", "net_pnl", "net_r", "exit_reason"]]
        df["direction"] = df["direction"].map({1: "BUY", -1: "SELL"})
        L += [df.round({"net_pnl": 2, "net_r": 3}).to_markdown(index=False), ""]
    L += ["## Trades opened in this period / open now (NOT counted as results)", "", f"Opened in the period: {len(opened)}; open right now: {len(open_now)}."]
    if open_now:
        L += ["", pd.DataFrame(open_now)[["strategy", "symbol", "direction", "lots", "open_time", "open_price", "sl_current", "tp_current", "risk_usd"]].round(5).to_markdown(index=False)]
    L += ["", "## Since the start (all closed trades)", "",
          f"Closed trades {cum['trades']}, wins {cum['wins']}, losses {cum['losses']}, win rate {_fmt(100 * cum['win_rate'], 1) + '%' if cum['win_rate'] is not None else 'n/a'}, net P&L ${_fmt(cum['net_pnl'])}, "
          f"profit factor {_fmt(cum['profit_factor'])}, net expectancy {_fmt(cum['expectancy_r'], 3)} R. A sample this small proves nothing; the demo exists to observe execution, not to validate a strategy."
          if cum["trades"] else "_no closed demo trade yet_", ""]
    for field, title in (("strategy", "By strategy"), ("symbol", "By instrument")):
        b = breakdown(closed_all, field)
        if len(b):
            L += [f"### {title}", "", b.round(3).to_markdown(index=False), ""]
    ex = exit_types(closed_all)
    L += ["## Exit types (all closed trades; protective exits are NOT strategy exits)", "", ex.to_markdown(index=False) if len(ex) else "_none yet_", ""]
    d = decisions_summary(led, start_utc)
    L += ["## Decisions in this period", "", f"Accepted {d['ACCEPT']}, rejected {d['REJECT']}." + (" Top rejection reasons: " + "; ".join(f"{k} ({v})" for k, v in d["top_rejections"].items()) if d["top_rejections"] else ""), ""]
    ev = led.rows("SELECT ts_utc, level, step, message FROM events WHERE ts_utc>=? AND level IN ('WARN','ERROR','CRITICAL') ORDER BY id DESC LIMIT 20", (start_utc,))
    L += ["## Errors and warnings", ""] + ([f"- {e['ts_utc']} [{e['level']}] {e['step']}: {e['message']}" for e in ev] if ev else ["_none_"]) + [""]
    if shadow_db:
        sv = shadow_vs_demo(led, shadow_db)
        if sv.get("shadow_available") and sv["demo_signals"]:
            L += ["## Shadow versus demo", "", f"Signals handled by the demo pipeline: {sv['demo_signals']} (also in the shadow ledger: {sv['signals_in_both']}); closed in both: {sv['paired_closed']}."]
            if sv["paired_closed"]:
                L += [f"Average shadow R {_fmt(sv['avg_shadow_r'], 3)} vs demo net R {_fmt(sv['avg_demo_r'], 3)} (difference {_fmt(sv['avg_difference_r'], 3)} R; average entry slippage {_fmt(sv['avg_slippage'], 4)} price units)."]
            L += [""]
    notes = led.rows("SELECT ts_utc, scope, ref, text FROM notes WHERE ts_utc>=? ORDER BY id", (start_utc,))
    L += ["## Manual observations and improvement notes", ""] + ([f"- {x['ts_utc']} ({x['scope']}{', ' + x['ref'] if x['ref'] else ''}): {x['text']}" for x in notes] if notes else ["_none yet (add one with scripts\\demo_note.py)_"])
    return "\n".join(L)
