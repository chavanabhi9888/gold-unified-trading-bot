"""Shadow forward-test dashboard (reports/dashboard.html). Hypothetical trades only: no orders are ever sent from the shadow pipeline."""
from __future__ import annotations

from datetime import datetime

import pandas as pd

from ..registry import REGISTRY
from ..shadow_engine import stats_table
from . import data as D
from . import kit as K

E = K.E
SECTIONS = [("overview", "Overview"), ("strategies", "Strategies"), ("results", "Results"), ("signals", "Signals"), ("system", "System"), ("changes", "What changed")]
TIER_KIND = {"A": "good", "B": "good", "C": "warn"}


def _val(r, c):
    v = r.get(c)
    return "" if v is None or (isinstance(v, float) and v != v) else v


def render(led, shadow_db_path, generated: datetime | None = None) -> str:
    now_local = generated or datetime.now()
    sig, res = pd.DataFrame(led.all_signals()), pd.DataFrame(led.shadow_results())
    if len(sig):
        sig = sig[sig["strategy"] != "module_b"]                       # removed 2026-11-26: old rows stay in the ledger but are never shown
    checks, when = D.health_checks()
    n_ord = led.count("orders")
    n_sig = len(sig)
    n_res = int(len(res.merge(sig[["signal_id"]], on="signal_id"))) if len(res) and len(sig) else 0
    n_open = int((sig["status"] == "open").sum()) if len(sig) else 0
    n_blocked = int((sig["status"] == "blocked").sum()) if len(sig) else 0
    bad, warn = [c for c in checks if c.get("status") == "ERROR"], [c for c in checks if c.get("status") == "WARN"]

    pills = [K.pill("Shadow only - no orders", "good" if n_ord == 0 else "bad"),
             K.pill(f"Health: {len(bad)} error(s), {len(warn)} warning(s)" if checks else "Health: no run yet", "bad" if bad else "warn" if warn else "good"),
             K.pill(f"{len(REGISTRY)} strategies tracked")]
    kpis = "<div class='grid kpis'>" + "".join([K.kpi("Signals logged", str(n_sig)), K.kpi("Closed shadow results", str(n_res)), K.kpi("Open shadow positions", str(n_open)), K.kpi("Blocked signals", str(n_blocked)),
                                                K.kpi("Orders (must stay 0)", str(n_ord), "", "pos" if n_ord == 0 else "neg")]) + "</div>"
    note = K.callout("What this page is", "<p>The shadow forward test records the signals of every strategy and settles them as <b>hypothetical</b> trades. No order is sent from here. "
                     "Demo-account trading has its own page; its results are never mixed with these.</p><p class='muted'>This page is rebuilt once a day by a scheduled job (the <b>Updated</b> badge shows its age); "
                     "ledgers update every 15 minutes and hourly.</p>", "")
    overview = f"<div class='pills'>{''.join(pills)}</div>{note}{kpis}"

    # strategies
    rows = []
    for k, v in REGISTRY.items():
        s = sig[sig["strategy"] == k] if len(sig) else sig
        tracked = int((s["status"] != "blocked").sum()) if len(s) else 0
        closed = int(len(res.merge(s[["signal_id"]], on="signal_id"))) if len(res) and len(s) else 0
        rows.append(dict(strategy=(f"{K.dot(k)}{E(k)}", k), tier=(K.tag(v.tier, TIER_KIND.get(v.tier, "")), v.tier), version=v.version, tracked=tracked, closed=closed, note=v.note))
    strat = K.table("t-strat", [("strategy", "strategy", "html"), ("tier", "tier", "html"), ("version", "version", "text"), ("tracked", "tracked signals", "num"), ("closed", "closed", "num"), ("note", "note", "wrap")], rows,
                    "Registered strategies", filterable=False)
    strat += "<p class='sub muted'>Tier C = experimental or historically not significant; the native ports of forward_h4b and forward_h4pb are also tracked here, settled by replaying the frozen engines on closed candles, so their R is comparable with the frozen backtests.</p>"

    # results
    st = stats_table(led)
    if len(st):
        s2 = st.round(3)
        cols = [(c, c.replace("_", " "), "html" if c == "strategy" else "num" if pd.api.types.is_numeric_dtype(s2[c]) else "text") for c in ("strategy", "slice", "closed", "avg_r", "total_r", "win_rate") if c in s2.columns]
        srows = []
        for _, r in s2.iterrows():
            row = {c: ("" if pd.isna(r[c]) else r[c]) for c, _, _ in cols}
            row["strategy"] = (f"{K.dot(str(r['strategy']))}{E(str(r['strategy']))}", str(r["strategy"]))
            row["_cls"] = {c: K.cls_sign(r[c]) for c in ("avg_r", "total_r") if c in s2.columns and isinstance(r[c], (int, float))}
            srows.append(row)
        stats_html = K.table("t-stats", cols, srows, "Net R by strategy", filterable=False)
    else:
        stats_html = K.empty("No closed shadow trade yet.")
    cl = pd.DataFrame()
    if len(res) and len(sig):
        j = res.merge(sig[["signal_id", "strategy", "signal_class", "portfolio_status", "direction"]], on="signal_id", how="left")
        j["side"] = j["direction_y"].map({1: "BUY", -1: "SELL"}) if "direction_y" in j else ""
        cl = j.sort_values("exit_time", ascending=False).head(40)  # noqa: bar-limit (display rows only)
    crow = []
    for _, r in cl.iterrows():
        rn = r.get("r_net")
        crow.append(dict(strategy=(f"{K.dot(str(r['strategy']))}{E(str(r['strategy']))}", str(r["strategy"])), market=_val(r, "market"), side=(K.tag(r["side"], "good" if r["side"] == "BUY" else "bad"), r["side"]), entry=_val(r, "entry_time"),
                         exit=_val(r, "exit_time"), r_net=(f"{rn:+.2f}", rn), cls=_val(r, "signal_class"), _cls={"r_net": K.cls_sign(rn)}))
    closed_html = K.table("t-closed", [("strategy", "strategy", "html"), ("market", "market", "text"), ("side", "side", "html"), ("entry", "entry", "text"), ("exit", "exit", "text"), ("r_net", "net R", "num"), ("cls", "class", "text")],
                          crow, "Latest 40 closed shadow trades", empty_text="No shadow trade has closed yet.")
    results = K.card("res-stats", "Net R by strategy", stats_html, "Closed hypothetical trades only.") + K.card("res-closed", "Closed shadow trades", closed_html)

    # signals
    view = sig[sig["status"].isin(["shadow", "open"])] if len(sig) else sig
    orow = [dict(strategy=(f"{K.dot(str(r['strategy']))}{E(str(r['strategy']))}", str(r["strategy"])), market=_val(r, "market"), direction=(K.tag("BUY" if r["direction"] > 0 else "SELL", "good" if r["direction"] > 0 else "bad"), r["direction"]),
                 bar=_val(r, "bar_time"), status=_val(r, "status"), cls=_val(r, "signal_class"), port=_val(r, "portfolio_status")) for _, r in view.iterrows()]
    open_html = K.table("t-open", [("strategy", "strategy", "html"), ("market", "market", "text"), ("direction", "side", "html"), ("bar", "bar time", "text"), ("status", "status", "text"), ("cls", "news class", "text"), ("port", "portfolio", "text")],
                        orow, "Open and shadow signals", empty_text="No open shadow signal.")
    blk = sig[sig["status"] == "blocked"].tail(15) if len(sig) else sig  # noqa: bar-limit (display rows only)
    brow = [dict(strategy=(f"{K.dot(str(r['strategy']))}{E(str(r['strategy']))}", str(r["strategy"])), market=_val(r, "market"), bar=_val(r, "bar_time"), cls=_val(r, "signal_class"), why=_val(r, "block_reason")) for _, r in blk.iloc[::-1].iterrows()]
    blk_html = K.table("t-blk", [("strategy", "strategy", "html"), ("market", "market", "text"), ("bar", "bar time", "text"), ("cls", "class", "text"), ("why", "block reason", "wrap")], brow, "Latest blocked signals", filterable=False, empty_text="No blocked signal.")
    signals = K.card("sig-open", "Open shadow positions", open_html) + K.card("sig-blocked", "Latest blocked signals", blk_html, "Signals the portfolio, news or cap rules kept out of the shadow book.")

    # system
    sp = D.shadow_p6_runs(shadow_db_path)
    sp_rows = [dict(t=E(D.fmt_ist(r["ts"])), how=(K.tag(r["how"] or r["level"].lower(), "good" if r["how"] == "shared" else "info" if r["how"] == "computed" else "bad")), sec=(r["seconds"] if r["seconds"] is not None else ""), note=r["message"].split(" [")[0][:130]) for r in sp]
    sp_html = K.table("t-sp", [("t", "run", "html"), ("how", "P6 result", "html"), ("sec", "step seconds", "num"), ("note", "detail", "text")], sp_rows, "Hourly shadow P6 runs", filterable=False, empty_text="No shadow P6 run recorded.")
    hrows = [dict(s=(K.tag(c["status"], "good" if c["status"] == "OK" else "warn" if c["status"] == "WARN" else "bad"), c["status"]), name=c["name"], detail=c["detail"]) for c in checks]
    health = K.table("t-health", [("s", "status", "html"), ("name", "check", "text"), ("detail", "detail", "wrap")], hrows, "Latest health check", filterable=False, empty_text="No health run yet.")
    locks = [D.lock_state("p6.lock"), D.lock_state("mt5.lock")]
    lk = "".join(f"<li><code>{E(x['name'])}</code>: " + (K.tag("free", "good") if x["state"] == "free" else K.tag(f"held by pid {x.get('pid')}", "info") if x["state"] == "held" else K.tag("stale, recoverable", "warn") if x["state"] == "stale" else K.tag("unreadable - not deleted", "bad")) + "</li>" for x in locks)
    sched = K.mini("Schedule (IST)", [("Fast (every 15 min)", "S4, S4N and the old-bot mirrors (:02, :17, :32, :47)"), ("P6 hourly", "at :11 - after the demo's M15 collection, sharing its result when the data is identical"),
                                      ("Daily", "04:00 - calendar, health, status, dashboard, Telegram"), ("Demo tick", "every 5 minutes; sleeps unless a bar has closed or a trade is open")])
    system = (f"<div class='cards3'>{sched}{K.mini('Locks', [('Current state', '<ul style=\"margin:0;padding-left:18px\">' + lk + '</ul>')])}</div>"
              + K.card("sys-p6", "Hourly shadow P6 runs", sp_html, "'shared' = the demo's result for identical M15 data was reused; 'computed' = this run computed it.")
              + K.card("sys-health", "Health checks", health, f"Last health run: {E(D.fmt_ist(when.isoformat()) if when else 'n/a')} (rebuilt daily at 04:00)."))

    changes = K.card("chg-log", "Recent changes", K.timeline(D.CHANGELOG))

    body = (f"<div id='overview'></div>{overview}<div id='strategies'>{K.card('strat-card', 'Strategies', strat, 'Every strategy the shadow pipeline tracks.')}</div>"
            f"<div id='results'>{results}</div><div id='signals'>{signals}</div><div id='system'>{system}</div><div id='changes'>{changes}</div>")
    return K.page("GOLD_UNIFIED - Shadow forward test", "Hypothetical trades only - no orders", K.tag("SHADOW", "info"), SECTIONS, body, now_local, 75, r"python scripts\rebuild_dashboards.py", ("demo_dashboard.html", "Demo dashboard"), reload_min=30)
