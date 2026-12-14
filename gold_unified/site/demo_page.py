"""Demo execution dashboard (reports/demo_dashboard.html). Demo-account results only; never mixed with backtests or shadow results (shadow appears only in the explicit comparison)."""
from __future__ import annotations

import json
from datetime import datetime, timezone

import pandas as pd

from ..demo.reports import breakdown, equity_stats, exit_types, performance, period_table, shadow_vs_demo
from . import data as D
from . import kit as K

E = K.E
HIDDEN = ("module_b",)                       # strategies removed on 2026-11-26: their old ledger rows stay in the database but are never shown
NOT_HIDDEN = "strategy NOT IN (" + ",".join(f"'{h}'" for h in HIDDEN) + ")"
SECTIONS = [("overview", "Overview"), ("activity", "Trade activity"), ("performance", "Performance"), ("positions", "Positions & history"), ("strategies", "Strategies"),
            ("decisions", "Decisions"), ("system", "System"), ("changes", "What changed")]
SOURCE_LABEL = {"frozen_strategy": "Frozen strategy code", "native_h4b": "Native port (vendored frozen code)", "native_h4pb": "Native port (vendored frozen code)", "forward_h4b_ledger": "Copy of the old bot's orders", "forward_h4pb_ledger": "Copy of the old bot's orders"}


def _df_table(tid: str, df: pd.DataFrame | None, fmt: dict | None = None, caption: str = "", wrap: tuple = (), tail: int | None = None) -> str:
    if df is None or len(df) == 0:
        return K.empty("none yet")
    d = df.tail(tail) if tail else df  # noqa: bar-limit (display rows only)
    fmt = fmt or {}
    cols = [(c, "time (IST)" if c == "ts_utc" else c.replace("_", " "), "num" if pd.api.types.is_numeric_dtype(d[c]) else "wrap" if c in wrap else "text") for c in d.columns]
    rows = []
    for _, r in d.iterrows():
        row, cl = {}, {}
        for c in d.columns:
            v = r[c]
            if c == "ts_utc":
                row[c] = (D.fmt_ist(str(v)), str(v))
                continue
            row[c] = (fmt[c](v), v if isinstance(v, (int, float)) else None) if c in fmt else ("" if v is None or (isinstance(v, float) and v != v) else v)
            if c in ("net_pnl", "net_r", "avg_r", "total_r", "expectancy_r") and isinstance(v, (int, float)):
                cl[c] = K.cls_sign(v)
        row["_cls"] = cl
        rows.append(row)
    return K.table(tid, cols, rows, caption)


def _shadow_vs_demo_table(led, sv: dict) -> str:
    """One row per signal the demo pipeline handled: what the demo decided and whether/what the shadow forward test recorded for the same signal."""
    if not (sv.get("shadow_available") and sv.get("demo_signals")):
        return K.empty("No signal has been handled by the demo pipeline and the shadow forward test together yet.")
    t = sv["table"].set_index("signal_id") if "signal_id" in sv["table"].columns else pd.DataFrame()
    rows = []
    for r in led.rows("SELECT s.signal_id, s.ts_utc, s.strategy, s.direction, (SELECT decision FROM decisions d WHERE d.signal_id=s.signal_id ORDER BY d.id DESC LIMIT 1) dec FROM signals_seen s WHERE s.strategy NOT IN ('module_b') ORDER BY s.ts_utc DESC LIMIT 40"):
        x = t.loc[r["signal_id"]] if r["signal_id"] in t.index else None
        in_sh = bool(x["in_shadow"]) if x is not None and "in_shadow" in x else False
        sr = x["shadow_r"] if x is not None and "shadow_r" in x else None
        dr = x["demo_net_r"] if x is not None and "demo_net_r" in x else None
        f = lambda v: "" if v is None or (isinstance(v, float) and v != v) else f"{v:+.2f}"  # noqa: E731
        rows.append(dict(time=(E(D.fmt_ist(r["ts_utc"])), r["ts_utc"]), strategy=(f"{K.dot(r['strategy'])}{E(r['strategy'])}", r["strategy"]),
                         side=(K.tag("BUY" if r["direction"] > 0 else "SELL", "good" if r["direction"] > 0 else "bad"), r["direction"]), decision=(K.tag(r["dec"] or "n/a", "good" if r["dec"] == "ACCEPT" else "bad" if r["dec"] == "REJECT" else ""), r["dec"] or ""),
                         shadow=(K.tag("recorded", "info") if in_sh else K.tag("not in shadow"), int(in_sh)), shadow_r=(f(sr), sr if isinstance(sr, float) and sr == sr else None), demo_r=(f(dr), dr if isinstance(dr, float) and dr == dr else None), sid=r["signal_id"][:10]))
    return K.table("t-sv", [("time", "seen", "html"), ("strategy", "strategy", "html"), ("side", "side", "html"), ("decision", "demo decision", "html"), ("shadow", "shadow forward test", "html"),
                            ("shadow_r", "shadow R", "num"), ("demo_r", "demo net R", "num"), ("sid", "signal id", "text")], rows, "Signals handled by the demo pipeline (latest 40)")


def _decisions_summary(led) -> dict:
    """Accept / reject counts and the most frequent failing checks (text before the first colon of each reason) over the decisions that are shown."""
    cnt = {"ACCEPT": 0, "REJECT": 0}
    top: dict[str, int] = {}
    for r in led.rows(f"SELECT decision, reasons FROM decisions WHERE {NOT_HIDDEN}"):
        cnt[r["decision"]] = cnt.get(r["decision"], 0) + 1
        try:
            for why in json.loads(r["reasons"] or "[]"):
                k = str(why).split(":")[0].strip()
                top[k] = top.get(k, 0) + 1
        except (ValueError, TypeError):
            continue
    cnt["top_rejections"] = dict(sorted(top.items(), key=lambda kv: -kv[1])[:8])
    return cnt


def _age(ts: str | None, now: datetime) -> str:
    if not ts:
        return "n/a"
    try:
        t = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
        t = t if t.tzinfo else t.replace(tzinfo=timezone.utc)
        m = int((now - t).total_seconds() // 60)
    except ValueError:
        return str(ts)
    return "just now" if m < 1 else f"{m} min ago" if m < 120 else f"{m // 60} h {m % 60} min ago" if m < 2880 else f"{m // 1440} days ago"


def _points_daily(pt: pd.DataFrame) -> list[dict]:
    if pt is None or len(pt) == 0:
        return []
    return [{"x": str(r["period"])[5:], "v": float(r["net_pnl"]), "n": f"{int(r['trades'])} trades"} for _, r in pt.tail(40).iterrows()]  # noqa: bar-limit (display rows only)


def render(led, shadow_db, cfg=None, approved: bool | None = None, hb: dict | None = None, generated: datetime | None = None) -> str:
    now_local = generated or datetime.now()
    now = datetime.now(timezone.utc)
    closed, open_t = led.closed_trades(), led.open_trades()
    snaps = led.rows("SELECT * FROM equity_snapshots ORDER BY id")
    start_bal = float(led.get_state("start_balance") or (snaps[0]["balance"] if snaps else 0) or 0)
    es, perf = equity_stats(snaps, start_bal or None), performance(closed)
    kill = led.get_state("kill")
    n_orders = led.rows("SELECT COUNT(*) n FROM orders")[0]["n"]
    n_seen = led.rows(f"SELECT COUNT(*) n FROM signals_seen WHERE {NOT_HIDDEN}")[0]["n"]
    ds = _decisions_summary(led)
    acts = D.strategy_activity(led, cfg)
    on = [a for a in acts if a["enabled"]]

    # ---------------------------------------------------------------- header badge and pills
    cid = cfg.raw.get("config_id") or cfg.raw.get("meta", {}).get("config_id") if cfg else None
    pills = [K.pill("Demo account only", "warn")]
    pills.append(K.pill("Execution approved: <b>YES</b>", "good") if approved else K.pill("Execution approved: <b>NO</b> - no orders can be placed", "bad") if approved is not None else K.pill("Approval: unknown", "warn"))
    pills.append(K.pill(f"Kill switch TRIPPED: {E(str(kill))}", "bad") if kill else K.pill("Kill switch: off", "good"))
    if cfg:
        pills.append(K.pill(f"Fixed lot <b>{cfg.fixed_lot:g}</b> - risk caps informational", "info"))
    if hb:
        pills.append(K.pill(f"Bot <b>{E(str(hb.get('state')))}</b> - last tick {E(_age(hb.get('utc'), now))}", "good" if hb.get("state") in ("sleeping", "awake_done") else "warn"))
    pills.append(K.pill(f"{len(on)} of {len(acts)} strategies enabled"))
    badge = K.tag("DEMO", "warn")

    # ---------------------------------------------------------------- trade activity callout (why a refresh shows no new trade)
    last_sig = led.rows(f"SELECT * FROM signals_seen WHERE {NOT_HIDDEN} ORDER BY ts_utc DESC LIMIT 1")
    last_dec = led.rows(f"SELECT * FROM decisions WHERE {NOT_HIDDEN} ORDER BY id DESC LIMIT 1")
    if open_t:
        call = K.callout("Open positions", f"<p>{len(open_t)} demo position(s) are open right now; they are listed under <a href='#positions'>Positions &amp; history</a>.</p>", "good", "+")
    elif not closed and n_orders == 0:
        line = ""
        if last_sig:
            s = last_sig[0]
            side = "BUY" if s["direction"] > 0 else "SELL"
            why = ""
            if last_dec:
                try:
                    why = "; ".join(json.loads(last_dec[0]["reasons"]))[:200]
                except (ValueError, TypeError):
                    why = ""
            line = (f"<p>Last signal: <b>{E(s['strategy'])} {side} {E(s['symbol'] or '')}</b> on the {E(str(s['timeframe']))} bar {E(str(s['bar_time']))}, seen {E(D.fmt_ist(s['ts_utc']))}"
                    + (f" - decision <b>{E(last_dec[0]['decision'])}</b>: {E(why)}" if last_dec else "") + ".</p>")
        call = K.callout("No demo trade has been opened yet", f"<p>{n_seen} signal(s) seen so far, {ds['ACCEPT']} accepted and {ds['REJECT']} rejected; 0 orders sent.</p>{line}"
                         "<p class='muted'>Signals are infrequent by design, and every one passes the safety checks first (fresh signal, price drift, spread, news class, approved market). "
                         "This page is rebuilt every hour (at :52) by a scheduled job, so check the <b>Updated</b> badge at the top: a trade placed after that time appears only after the next rebuild.</p>", "warn", "!")
    else:
        call = K.callout("Trading activity", f"<p>{perf['trades']} closed trade(s), {n_orders} order(s) sent in total; last decision "
                         f"{E(last_dec[0]['decision']) if last_dec else 'n/a'} {E(D.fmt_ist(last_dec[0]['ts_utc'])) if last_dec else ''}.</p>", "good", "+")

    # ---------------------------------------------------------------- overview KPIs
    net, wr = perf["net_pnl"], (f"{100 * perf['win_rate']:.1f}%" if perf["win_rate"] is not None else "n/a")
    eq, bal, sb = es["equity"], es["balance"], es["start_balance"]
    chg = (eq - sb) if (eq is not None and sb) else None
    kpis = "<div class='grid kpis'>" + "".join([
        K.kpi("Equity", K.money(eq), (K.money(chg, signed=True) + " since start") if chg is not None else "", K.cls_sign(chg)),
        K.kpi("Balance", K.money(bal), f"start {K.money(sb)}"),
        K.kpi("Net P&amp;L (closed)", K.money(net, signed=True), f"costs {K.money(perf['total_costs'])}", K.cls_sign(net)),
        K.kpi("Open positions", str(len(open_t)), "not counted as results"),
        K.kpi("Closed trades", str(perf["trades"]), f"{perf['wins']} wins / {perf['losses']} losses"),
        K.kpi("Win rate", wr),
        K.kpi("Signals seen", str(n_seen), f"{ds['ACCEPT']} accepted / {ds['REJECT']} rejected"),
        K.kpi("Orders sent", str(n_orders), "all time"),
        K.kpi("Max drawdown", K.num(es["max_drawdown_pct"], 2, "%")),
        K.kpi("Profit factor", K.num(perf["profit_factor"])),
    ]) + "</div>"
    overview = f"<div class='pills' id='overview-pills'>{''.join(pills)}</div>{call}{kpis}"

    # ---------------------------------------------------------------- activity: pipeline per strategy
    cards = ""
    for a in acts:
        if not a["enabled"]:
            continue
        src = SOURCE_LABEL.get(a["source"], a["source"])
        cards += K.mini(f"{K.dot(a['name'])}{E(a['name'])}", [
            ("Timeframe", E(a["timeframe"])), ("Source", E(src)), ("Magic", E(str(a["magic"]))), ("Freshness limit", f"{a['max_age']} min"),
            ("Signals seen", f"{a['seen']} total, {a['seen_today']} today"), ("Decisions", f"{a['accepted']} accepted / {a['rejected']} rejected"),
            ("Last signal", E(D.fmt_ist(a["last_signal"]))), ("Last decision", (f"{E(a['last_decision'])} - {E(a['last_reason'])}" if a["last_decision"] else "none yet")),
            ("Trades", f"{a['trades']} ({a['open']} open, {a['closed']} closed)")],
            badge=(K.tag("experimental", "warn") if a["experimental"] else ""))
    off = [a["name"] for a in acts if not a["enabled"]]
    lc = D.last_collections(led)
    coll = "".join(f"<li>{E(k)}: last collected {E(D.fmt_ist(v, '%d %b %H:%M:%S'))} ({E(_age(v, now))})</li>" for k, v in sorted(lc["last_collected"].items())) or "<li>no collection yet</li>"
    activity = (f"<div class='cards3'>{cards}</div>" + (f"<p class='sub muted'>Switched off in the configuration (kept for reporting): {E(', '.join(off))}.</p>" if off else "")
                + f"<p class='sub'>Latest data collections (a collection runs when a bar closes):</p><ul>{coll}</ul>")

    # ---------------------------------------------------------------- performance
    eq_pts = [{"x": D.fmt_ist(s.get("ts_utc", ""), "%d %b %H:%M").replace(" IST", ""), "v": float(s["equity"])} for s in snaps if s.get("equity") is not None]
    periods = {f: period_table(closed, f) for f in ("D", "W", "M")}
    pf = {"net_pnl": lambda v: K.money(v, signed=True)}
    perf_html = (K.card("perf-eq", "Equity curve", K.chart("line", eq_pts, "Equity over time", "$", base=sb or None), "Equity snapshots; the dashed line is the starting balance. Hover for values.")
                 + K.card("perf-day", "Daily P&amp;L", (K.chart("bars", _points_daily(periods["D"]), "Daily net P&L", "$", h=190) + _df_table("t-day", periods["D"], pf, tail=30)) if len(periods["D"])
                          else K.empty("No closed trades yet: results appear here after the first trade closes."), "Closed trades only, IST days."))
    two = "".join(K.card(f"perf-{k.lower()}", n, _df_table(f"t-{k}", periods[k], pf, tail=24), "Closed trades, IST.") for k, n in (("W", "Weekly P&amp;L"), ("M", "Monthly P&amp;L")))
    fmt = {"win_rate": lambda v: "" if v is None else f"{100 * v:.0f}%", "profit_factor": lambda v: "n/a" if v is None else f"{v:.2f}", "expectancy_r": lambda v: "n/a" if v is None else f"{v:+.3f}", "net_pnl": lambda v: K.money(v, signed=True)}
    bys = "".join(K.card(f"perf-by-{f}", t, _df_table(f"t-by-{f}", breakdown(closed, f), fmt)) for f, t in (("strategy", "By strategy"), ("symbol", "By instrument")))
    sv = shadow_vs_demo(led, shadow_db) if shadow_db else {}
    sv_html = _shadow_vs_demo_table(led, sv)
    perf_html += f"<div class='two'>{two}</div><div class='two'>{bys}</div>" + K.card("perf-exit", "How trades exited", _df_table("t-exit", exit_types(closed), pf), "Protective exits are the artificial 10R safety-net target, not a strategy exit.") + K.card("perf-sv", "Shadow versus demo execution", sv_html, "Matched by signal id.")

    # ---------------------------------------------------------------- positions and history
    if open_t:
        ot = pd.DataFrame(open_t)[["ticket", "strategy", "symbol", "direction", "lots", "open_time", "open_price", "sl_current", "tp_current", "risk_usd"]]
        ot["direction"] = ot["direction"].map(lambda v: "BUY" if v > 0 else "SELL")
        opened = _df_table("t-open", ot) + "".join(f"<details class='trade'><summary>Why #{t['ticket']} {K.dot(t['strategy'])}{E(t['strategy'])} {E(t['symbol'])} was opened</summary><div class='body'><p>{E(t['entry_reason'] or '')}</p></div></details>" for t in open_t)
    else:
        opened = K.empty("No open position.")
    hist = ""
    for t in closed[::-1][:60]:
        side, pnl = ("BUY" if t["direction"] > 0 else "SELL"), (t["net_pnl"] or 0)
        hist += (f"<details class='trade'><summary><b class='{K.cls_sign(pnl)}'>{K.money(pnl, signed=True)}</b>{K.dot(t['strategy'])}<span>{E(t['strategy'])} {K.tag(side, 'good' if side == 'BUY' else 'bad')} {E(t['symbol'])} {t['lots']} lots</span>"
                 f"<span class='muted'>{E(str(t['open_time']))} to {E(str(t['close_time']))} UTC</span><span class='{K.cls_sign(t['net_r'] or 0)}'>{(t['net_r'] or 0):+.2f} R</span>{K.tag(str(t.get('exit_type')))}</summary>"
                 f"<div class='body'><p><b>Entry reason:</b> {E(t['entry_reason'] or '')}</p><p><b>Exit reason:</b> {E(t['exit_reason'] or '')}</p>"
                 f"<p><b>Sizing:</b> fixed lot {t['lots']}; risk ${(t.get('risk_price_usd') or 0) + (t.get('risk_costs_usd') or 0):.2f} (stop ${t.get('risk_price_usd') or 0:.2f} + costs ${t.get('risk_costs_usd') or 0:.2f}); "
                 f"reward at target ${t.get('reward_usd') or 0:.2f}; feed offset {t.get('feed_offset')}.</p><p><b>Result:</b> profit {t['profit']} + commission {t['commission']} + swap {t['swap']} = net {t['net_pnl']}</p></div></details>")
    positions = K.card("pos-open", "Open positions", opened, "Not counted as results.") + K.card("pos-hist", "Trade history", hist or K.empty("No closed trade yet."), "Closed trades, newest first (latest 60). Click one for the full entry and exit reasons.")

    # ---------------------------------------------------------------- strategies overview table
    rows = []
    for a in acts:
        rows.append(dict(strategy=(f"{K.dot(a['name'])}{E(a['name'])}", a["name"]), state=(K.tag("on", "good") if a["enabled"] else K.tag("off"), int(bool(a["enabled"]))), tf=a["timeframe"], source=SOURCE_LABEL.get(a["source"], a["source"]),
                         seen=a["seen"], acc=a["accepted"], rej=a["rejected"], trades=a["trades"], limit=(a["max_age"] or "")))
    strat = K.table("t-strat", [("strategy", "strategy", "html"), ("state", "state", "html"), ("tf", "timeframe", "text"), ("source", "source", "text"), ("seen", "signals seen", "num"), ("acc", "accepted", "num"),
                                ("rej", "rejected", "num"), ("trades", "trades", "num"), ("limit", "freshness limit (min)", "num")], rows, "All demo strategies", filterable=False)

    # ---------------------------------------------------------------- decisions
    dec = led.rows(f"SELECT ts_utc, strategy, decision, reasons FROM decisions WHERE {NOT_HIDDEN} ORDER BY id DESC LIMIT 60")
    drows = []
    for d in dec:
        try:
            rs = "; ".join(json.loads(d["reasons"]))[:600]
        except (ValueError, TypeError):
            rs = ""
        drows.append(dict(ts=(E(D.fmt_ist(d["ts_utc"])), d["ts_utc"]), strategy=(f"{K.dot(d['strategy'])}{E(d['strategy'])}", d["strategy"]), decision=(K.tag(d["decision"], "good" if d["decision"] == "ACCEPT" else "bad"), d["decision"]), reasons=rs))
    reasons = [{"x": k, "v": v, "c": "--bad"} for k, v in list(ds["top_rejections"].items())[:8]]
    dec_html = ((K.card("dec-why", "Why signals were rejected", K.chart("hbars", reasons, "Top rejection reasons", "n"), "Number of decisions in which each check failed (one decision can fail several checks).") if reasons else "")
                + K.card("dec-log", "Latest decisions", K.table("t-dec", [("ts", "time", "html"), ("strategy", "strategy", "html"), ("decision", "decision", "html"), ("reasons", "reasons", "wrap")], drows, "Latest 60 decisions", empty_text="No decision yet."),
                         f"Accepted {ds['ACCEPT']}, rejected {ds['REJECT']}."))
    mods = led.rows("SELECT ts_utc, ticket, kind, old_value, new_value, reason, ok FROM modifications ORDER BY id DESC LIMIT 25")
    dec_html += K.card("dec-mod", "Stop and target modifications", _df_table("t-mod", pd.DataFrame(mods) if mods else None, wrap=("reason",)), "Trailing and protective changes made by the engine.")
    ev = led.rows("SELECT ts_utc, level, step, message FROM events WHERE level IN ('WARN','ERROR','CRITICAL') ORDER BY id DESC LIMIT 25")
    dec_html += K.card("dec-ev", "Errors and warnings", _df_table("t-ev", pd.DataFrame(ev) if ev else None, wrap=("message",)), "Newest first. Older entries from before the 25 Nov fixes (lock contention, approval gap) remain for the record.")

    # ---------------------------------------------------------------- system
    locks = [D.lock_state("p6.lock"), D.lock_state("mt5.lock")]
    lk = "".join(f"<li><code>{E(x['name'])}</code>: " + (K.tag("free", "good") if x["state"] == "free" else K.tag(f"held by pid {x.get('pid')}" + (f", {x.get('children')} child" if x.get("children") else ""), "info") if x["state"] == "held"
                  else K.tag("stale, recoverable", "warn") if x["state"] == "stale" else K.tag("unreadable - not deleted", "bad")) + "</li>" for x in locks)
    sp = D.shadow_p6_runs(shadow_db)
    sp_rows = [dict(t=E(D.fmt_ist(r["ts"])), how=(K.tag(r["how"] or r["level"].lower(), "good" if r["how"] == "shared" else "info" if r["how"] == "computed" else "bad")), sec=(r["seconds"] if r["seconds"] is not None else ""), note=r["message"].split(" [")[0][:130]) for r in sp]
    sp_html = K.table("t-sp", [("t", "run", "html"), ("how", "P6 result", "html"), ("sec", "step seconds", "num"), ("note", "detail", "text")], sp_rows, "Hourly shadow P6 runs", filterable=False, empty_text="No shadow P6 run recorded.")
    checks, when = D.health_checks()
    hrows = [dict(s=(K.tag(c["status"], "good" if c["status"] == "OK" else "warn" if c["status"] == "WARN" else "bad"), c["status"]), name=c["name"], detail=c["detail"]) for c in checks]
    health = K.table("t-health", [("s", "status", "html"), ("name", "check", "text"), ("detail", "detail", "wrap")], hrows, "Latest health check", filterable=False, empty_text="No health run yet.")
    cfgbox = ""
    if cfg:
        news = cfg.raw.get("news", {}).get("require_class", "n/a")
        caps = cfg.risk.get("enforce_risk_caps", None)
        cfgbox = K.mini("Configuration", [("Config id", E(str(cid or "n/a"))), ("Account", f"demo ...{str(cfg.account_number)[-3:]} on {E(cfg.account_server)}"), ("Position size", f"fixed {cfg.fixed_lot:g} lot"),
                                          ("Reporting reference", K.money(cfg.reference_equity, 0) + " (reporting only, never used for sizing)"), ("Risk caps", "informational only (recorded, not enforced)" if caps is False else "enforced" if caps else "n/a"),
                                          ("News filter", f"trade unless blackout ({E(str(news))})" if news != "n/a" else "n/a"), ("Automatic stop", "kill switch file or -10% drawdown")])
    mini_hb = K.mini("Demo bot", [("State", E(str((hb or {}).get("state", "n/a")))), ("Last tick", E(_age((hb or {}).get("utc"), now))), ("Enabled timeframes", E(", ".join((hb or {}).get("enabled_timeframes", [])) or "n/a")),
                                  ("Cadence", "checks every 5 minutes; sleeps unless a bar has closed or a trade is open")])
    system = (f"<div class='cards3'>{cfgbox}{mini_hb}{K.mini('Locks', [('Current state', '<ul style=\"margin:0;padding-left:18px\">' + lk + '</ul>')])}</div>"
              + K.card("sys-p6", "Shadow P6 and demo sharing", sp_html, "The hourly shadow run reuses the demo's P6 result when the M15 data is identical ('shared'); otherwise it computes ('computed').")
              + K.card("sys-health", "Health checks", health, f"Last health run: {E(D.fmt_ist(when.isoformat()) if when else 'n/a')} (rebuilt daily at 04:00)."))

    # ---------------------------------------------------------------- what changed
    changes = K.card("chg-log", "Recent changes", K.timeline(D.CHANGELOG))

    body = (overview + K.card("activity", "Trade activity and strategy pipeline", activity, "What each strategy has produced and why nothing may have traded yet.")
            + f"<div id='performance'>{perf_html}</div>" + f"<div id='positions'>{positions}</div>"
            + K.card("strategies", "Strategies", strat, "Frozen code, native ports and switched-off followers.") + f"<div id='decisions'>{dec_html}</div>" + f"<div id='system'>{system}</div>" + f"<div id='changes'>{changes}</div>")
    body = body.replace("<div class='pills' id='overview-pills'>", "<div class='pills'>")
    body = "<div id='overview'></div>" + body
    sub = "Demo-account execution - live trading is not a supported mode"
    return K.page("GOLD_UNIFIED - Demo execution", sub, badge, SECTIONS, body, now_local, 75, r"python scripts\rebuild_dashboards.py", ("dashboard.html", "Shadow dashboard"))
