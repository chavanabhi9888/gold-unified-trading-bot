"""Demo execution dashboard (static HTML). Demo results only: never mixed with backtests or shadow results (shadow appears only in the explicit comparison)."""
from __future__ import annotations

import html
import json
from datetime import datetime
from pathlib import Path

import pandas as pd

from .. import ui
from .ledger import DemoLedger
from .reports import IST, breakdown, decisions_summary, equity_stats, exit_types, performance, period_table, shadow_vs_demo

E = html.escape
NUMERIC_HINT = ("trades", "wins", "losses", "net_pnl", "net_r", "lots", "risk_usd", "reward_usd", "open_price", "sl_current", "tp_current", "win_rate", "profit_factor", "expectancy_r",
                "shadow_r", "demo_net_r", "demo_slippage", "old_value", "new_value", "ticket", "avg_r", "total_r")


def _n(x, nd=2, pre="", suf=""):
    return "n/a" if x is None or (isinstance(x, float) and x != x) else f"{pre}{x:,.{nd}f}{suf}"


def _signed(x, nd=2, pre="$"):
    if x is None or (isinstance(x, float) and x != x):
        return "n/a"
    return f"{'+' if x > 0 else '-' if x < 0 else ''}{pre}{abs(x):,.{nd}f}"


def _cls(x):
    return "pos" if isinstance(x, (int, float)) and x > 0 else "neg" if isinstance(x, (int, float)) and x < 0 else ""


def _table(df: pd.DataFrame | None, cols: list, fmt: dict | None = None, wrap: tuple = ()) -> str:
    if df is None or len(df) == 0:
        return "<div class='empty'>none yet</div>"
    fmt = fmt or {}
    h = "".join(f"<th class='{'num' if c in NUMERIC_HINT else ''}'>{E(c.replace('_', ' '))}</th>" for c in cols)
    rows = ""
    for _, r in df.iterrows():
        cells = ""
        for c in cols:
            v = r[c]
            s = fmt[c](v) if c in fmt else ("" if v is None or (isinstance(v, float) and v != v) else str(v))
            inner = E(s)
            if c == "strategy":
                inner = ui.dot(str(v)) + inner
            elif c == "decision":
                inner = ui.tag(s, "good" if s == "ACCEPT" else "bad" if s == "REJECT" else "")
            elif c == "direction" and isinstance(v, (int, float)):
                inner = ui.tag("BUY" if v > 0 else "SELL", "good" if v > 0 else "bad")
            cls = ("num " if c in NUMERIC_HINT else "") + (_cls(v) if c in ("net_pnl", "net_r", "shadow_r", "demo_net_r", "avg_r", "total_r", "expectancy_r") else "") + (" wrapcell" if c in wrap else "")
            cells += f"<td class='{cls.strip()}'>{inner}</td>"
        rows += f"<tr>{cells}</tr>"
    return f"<div class='scroll'><table><thead><tr>{h}</tr></thead><tbody>{rows}</tbody></table></div>"


def _stamp(ts) -> str:
    try:
        return pd.Timestamp(str(ts)).strftime("%d %b %H:%M")
    except Exception:
        return str(ts)[5:16]


def _points_daily(pt: pd.DataFrame) -> list[dict]:
    if pt is None or len(pt) == 0:
        return []
    t = pt.tail(40)  # noqa: bar-limit (display rows only)
    return [dict(x=str(r["period"])[5:] if len(str(r["period"])) >= 10 else str(r["period"]), v=float(r["net_pnl"]), n=f"{int(r['trades'])} trades") for _, r in t.iterrows()]


def render_dashboard(led: DemoLedger, shadow_db: str | Path | None, cfg=None, approved: bool | None = None, heartbeat: dict | None = None) -> str:
    closed = led.closed_trades()
    open_t = led.open_trades()
    snaps = led.rows("SELECT * FROM equity_snapshots ORDER BY id")
    start_bal = float(led.get_state("start_balance") or (snaps[0]["balance"] if snaps else 0) or 0)
    es = equity_stats(snaps, start_bal or None)
    perf = performance(closed)
    kill = led.get_state("kill")
    now_ist = datetime.now(IST)

    pills = [ui.pill("DEMO ACCOUNT ONLY", "warn")]
    if approved is not None:
        pills.append(ui.pill("Execution approved: <b>YES</b>", "good") if approved else ui.pill("Execution approved: <b>NO (no orders can be placed)</b>", "bad"))
    pills.append(ui.pill(f"KILL SWITCH TRIPPED: {E(str(kill))}", "bad") if kill else ui.pill("Kill switch: off", "good"))
    if heartbeat:
        pills.append(ui.pill(f"Bot: {E(str(heartbeat.get('state')))} - last tick {E(str(heartbeat.get('utc')))} UTC"))
    subtitle = f"Refreshed {now_ist:%d %b %Y, %H:%M} IST - live trading is not a supported mode"

    net = perf["net_pnl"]
    wr = f"{100 * perf['win_rate']:.1f}%" if perf["win_rate"] is not None else "n/a"
    eq, bal, sb = es["equity"], es["balance"], es["start_balance"]
    chg = (eq - sb) if (eq is not None and sb) else None
    kpis = "<div class='grid kpis'>" + "".join([
        ui.kpi("Starting balance", _n(sb, 2, "$")),
        ui.kpi("Balance", _n(bal, 2, "$")),
        ui.kpi("Equity", _n(eq, 2, "$"), (_signed(chg) + " since start") if chg is not None else "", _cls(chg)),
        ui.kpi("Net P&amp;L (closed)", _signed(net), f"costs {_n(perf['total_costs'], 2, '$')} (commission + swap)", _cls(net)),
        ui.kpi("Max drawdown", _n(es["max_drawdown_pct"], 2, "", "%")),
        ui.kpi("Closed trades", str(perf["trades"]), f"{perf['wins']} wins / {perf['losses']} losses"),
        ui.kpi("Win rate", wr),
        ui.kpi("Net expectancy", _n(perf["expectancy_r"], 3, "", " R"), "per closed trade", _cls(perf["expectancy_r"])),
        ui.kpi("Profit factor", _n(perf["profit_factor"])),
        ui.kpi("Open positions", str(len(open_t)), "not counted as results"),
        ui.kpi("Avg slippage", _n(perf["avg_slippage"], 4)),
        ui.kpi("Protective exits", str(perf["protective_exits"]), f"{_signed(perf['protective_pnl'])} - separate from strategy exits"),
    ]) + "</div>"

    parts = ["<p class='note'><b>DEMO ACCOUNT ONLY.</b> Live trading is not a supported mode. Only CLOSED trades count as wins or losses. Demo results are kept separate from backtests and from the shadow forward test.</p>", kpis]

    eq_pts = [dict(x=_stamp(s.get("ts_utc", "")), v=float(s["equity"])) for s in snaps]
    parts.append(ui.section("Equity curve", ui.chart("line", eq_pts, "Equity over time", "$", base=sb or None), "Equity snapshots (dashed line = starting balance). Hover for values."))

    periods = {freq: period_table(closed, freq) for freq in ("D", "W", "M")}
    daily_body = ((ui.chart("bars", _points_daily(periods["D"]), "Daily net P&L", "$", h=190)
                   + _table(periods["D"].tail(30), ["period", "trades", "wins", "losses", "net_pnl"], {"net_pnl": lambda v: _signed(v)}))  # noqa: bar-limit (display rows only)
                  if len(periods["D"]) else "<div class='empty'>No closed trades yet: daily results appear here after the first trade closes.</div>")
    parts.append(ui.section("Daily P&amp;L", daily_body, "Closed trades, IST days (latest 30 in the table)."))
    two = ""
    for freq, name in (("W", "Weekly P&amp;L"), ("M", "Monthly P&amp;L")):
        two += f"<section class='card'><h2>{name}</h2><p class='sub'>Closed trades, IST.</p>" + _table(periods[freq].tail(30), ["period", "trades", "wins", "losses", "net_pnl"], {"net_pnl": lambda v: _signed(v)}) + "</section>"  # noqa: bar-limit (display rows only)
    parts.append(f"<div class='two'>{two}</div>")

    parts.append(ui.section("How trades exited", _table(exit_types(closed), ["exit_type", "kind", "trades", "net_pnl"], {"net_pnl": lambda v: _signed(v)}),
                            "Protective exits are the artificial 10R safety-net target, not a strategy exit."))
    fmt = {"win_rate": lambda v: "" if v is None else f"{100 * v:.0f}%", "profit_factor": lambda v: "n/a" if v is None else f"{v:.2f}", "expectancy_r": lambda v: "n/a" if v is None else f"{v:+.3f}",
           "net_pnl": lambda v: _signed(v)}
    two = ""
    for field, title in (("strategy", "Strategy-wise results"), ("symbol", "Instrument-wise results")):
        b = breakdown(closed, field)
        two += f"<section class='card'><h2>{title}</h2>" + (_table(b, list(b.columns), fmt) if len(b) else "<div class='empty'>no closed trades yet</div>") + "</section>"
    parts.append(f"<div class='two'>{two}</div>")

    if shadow_db:
        sv = shadow_vs_demo(led, shadow_db)
        if sv.get("shadow_available") and sv.get("demo_signals"):
            extra = (f"Average shadow R {_n(sv.get('avg_shadow_r'), 3)} vs demo net R {_n(sv.get('avg_demo_r'), 3)} (difference {_n(sv.get('avg_difference_r'), 3)} R) over {sv['paired_closed']} paired closed trades."
                     if sv["paired_closed"] else "No trade is closed in both yet.")
            parts.append(ui.section("Shadow versus demo execution", _table(sv["table"].tail(40), ["strategy", "signal_id", "in_shadow", "demo_decision", "demo_status", "shadow_r", "demo_net_r", "demo_slippage"]),  # noqa: bar-limit (display rows only)
                                    f"Signals handled by demo: {sv['demo_signals']}; also in the shadow ledger: {sv['signals_in_both']}. {extra}"))
        else:
            parts.append(ui.section("Shadow versus demo execution", "<div class='empty'>no signal handled by the demo pipeline yet</div>"))
    else:
        parts.append(ui.section("Shadow versus demo execution", "<div class='empty'>shadow ledger not provided</div>"))

    body = _table(pd.DataFrame(open_t), ["ticket", "strategy", "symbol", "direction", "lots", "open_time", "open_price", "sl_current", "tp_current", "risk_usd"]) if open_t else "<div class='empty'>no open position</div>"
    for t in open_t:
        body += f"<details class='trade'><summary>Why #{t['ticket']} {ui.dot(t['strategy'])}{E(t['strategy'])} {E(t['symbol'])} was opened</summary><div class='body'><p>{E(t['entry_reason'] or '')}</p></div></details>"
    parts.append(ui.section("Open positions", body, "Not counted as results."))

    hist = ""
    for t in closed[::-1][:60]:
        side = "BUY" if t["direction"] > 0 else "SELL"
        pnl = t["net_pnl"] or 0
        hist += (f"<details class='trade'><summary><b class='{_cls(pnl)}'>{_signed(pnl)}</b>{ui.dot(t['strategy'])}<span>{E(t['strategy'])} {ui.tag(side, 'good' if side == 'BUY' else 'bad')} {E(t['symbol'])} {t['lots']} lots</span>"
                 f"<span class='muted'>{E(str(t['open_time']))} to {E(str(t['close_time']))} UTC</span><span class='{_cls(t['net_r'] or 0)}'>{(t['net_r'] or 0):+.2f} R</span>{ui.tag(str(t.get('exit_type')))}</summary>"
                 f"<div class='body'><p><b>Entry reason:</b> {E(t['entry_reason'] or '')}</p><p><b>Exit reason:</b> {E(t['exit_reason'] or '')}</p>"
                 f"<p><b>Sizing:</b> fixed lot {t['lots']}; exact risk ${(t.get('risk_price_usd') or 0) + (t.get('risk_costs_usd') or 0):.2f} (stop ${t.get('risk_price_usd') or 0:.2f} + costs ${t.get('risk_costs_usd') or 0:.2f}; "
                 f"USD per price unit {t.get('usd_per_price_unit')}; conversion {t.get('conversion_rate')}) = {t.get('real_risk_pct') or 0:.3f}% of real equity, {t.get('reference_risk_pct') or 0:.3f}% of the "
                 f"${t.get('reference_equity') or 0:,.0f} reference; reward at target ${t.get('reward_usd') or 0:.2f}; feed offset {t.get('feed_offset')}.</p>"
                 f"<p><b>Result:</b> profit {t['profit']} + commission {t['commission']} + swap {t['swap']} = net {t['net_pnl']}</p></div></details>")
    parts.append(ui.section("Trade history", hist or "<div class='empty'>no closed trade yet</div>", "Closed trades, newest first (latest 60). Click one for the full entry and exit reasons."))

    dec = led.rows("SELECT ts_utc, strategy, decision, reasons FROM decisions ORDER BY id DESC LIMIT 40")
    ds = decisions_summary(led)
    top = (" Top rejection reasons: " + E("; ".join(f"{k} ({v})" for k, v in ds["top_rejections"].items()))) if ds["top_rejections"] else ""
    parts.append(ui.section("Decisions (latest 40)", _table(pd.DataFrame([dict(ts_utc=d["ts_utc"], strategy=d["strategy"], decision=d["decision"], reasons="; ".join(json.loads(d["reasons"]))[:240]) for d in dec]) if dec else None,
                                                             ["ts_utc", "strategy", "decision", "reasons"], wrap=("reasons",)), f"Accepted {ds['ACCEPT']}, rejected {ds['REJECT']}.{top}"))
    mods = led.rows("SELECT ts_utc, ticket, kind, old_value, new_value, reason, ok FROM modifications ORDER BY id DESC LIMIT 25")
    parts.append(ui.section("Modifications (stop/target changes)", _table(pd.DataFrame(mods) if mods else None, ["ts_utc", "ticket", "kind", "old_value", "new_value", "reason", "ok"], wrap=("reason",))))
    notes = led.rows("SELECT ts_utc, scope, ref, text FROM notes ORDER BY id DESC LIMIT 50")
    parts.append(ui.section("Manual observations and improvement notes", _table(pd.DataFrame(notes) if notes else None, ["ts_utc", "scope", "ref", "text"], wrap=("text",))
                            + "<p class='muted'>Add one: <code>python scripts\\demo_note.py \"your observation\" [--scope trade|strategy|general] [--ref TICKET_OR_STRATEGY]</code></p>"))
    ev = led.rows("SELECT ts_utc, level, step, message FROM events WHERE level IN ('WARN','ERROR','CRITICAL') ORDER BY id DESC LIMIT 25")
    parts.append(ui.section("Errors and warnings", _table(pd.DataFrame(ev) if ev else None, ["ts_utc", "level", "step", "message"], wrap=("message",))))
    return ui.page("GOLD_UNIFIED - Demo execution", subtitle, pills, "".join(parts))
