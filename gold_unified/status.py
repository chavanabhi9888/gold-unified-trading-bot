"""Daily status report (markdown + dict). Sections: new signals, blocked signals and reasons, open shadow positions, closed trades, net R and expectancy,
data and broker errors, forward-test progress. Reads the ledger and the health results; sends nothing."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pandas as pd

from .shadow_engine import stats_table
from .store import Ledger

IST = ZoneInfo("Asia/Kolkata")
FORWARD_START = pd.Timestamp("2026-11-23")
MIN_TRADES, MIN_DAYS = 100, 182
STRATS = ["P6", "P9b", "S4", "S4N", "forward_h4b", "forward_h4pb", "forward_h4b_native", "forward_h4pb_native"]


def _md(df: pd.DataFrame) -> str:
    return df.to_markdown(index=False) if len(df) else "_none_"


def build_status(ledger: Ledger, checks: list | None = None, since_utc: datetime | None = None, now_utc: datetime | None = None) -> tuple[str, dict]:
    now_utc = now_utc or datetime.now(timezone.utc)
    since_utc = since_utc or (now_utc - timedelta(hours=24))
    since = since_utc.isoformat(timespec="seconds")
    sig = pd.DataFrame(ledger.all_signals())
    res = pd.DataFrame(ledger.shadow_results())
    L = ["# GOLD_UNIFIED DAILY STATUS", "", f"Generated {now_utc.astimezone(IST):%Y-%m-%d %H:%M} IST. Window: since {since_utc.astimezone(IST):%Y-%m-%d %H:%M} IST. "
         "**Shadow mode only: no orders are sent; no strategy is Tier B.**", ""]
    info = {"generated_utc": now_utc.isoformat(timespec="seconds")}
    if len(sig) == 0:
        sig = pd.DataFrame(columns=["created_utc", "strategy", "market", "direction", "status", "signal_class", "portfolio_status", "block_reason", "bar_time", "risk_pct", "entry", "stop"])
    new = sig[sig["created_utc"] >= since]
    # ---------------------------------------------------------------- 1 new signals
    tracked = new[new["status"] != "blocked"]
    L += ["## 1. New signals (tracked)", ""]
    if len(tracked):
        t = tracked.assign(side=tracked["direction"].map({1: "BUY", -1: "SELL"}))[["strategy", "market", "side", "bar_time", "entry", "stop", "signal_class", "portfolio_status", "risk_pct"]]
        L += [_md(t.round({"risk_pct": 2, "entry": 5, "stop": 5})), ""]
    else:
        L += ["_no new tracked signals_", ""]
    valid_n = int((tracked["signal_class"] == "VALID").sum()) if len(tracked) else 0
    L += [f"VALID (news data complete for the entry time): **{valid_n}**; NEWS_PARTIAL/NEWS_UNVERIFIED (kept separate, not valid evidence): **{len(tracked) - valid_n}**.", ""]
    # ---------------------------------------------------------------- 2 blocked signals
    blocked = new[(new["status"] == "blocked") | (new["portfolio_status"].isin(["CAP_BLOCKED", "NOT_TRADABLE"]))]
    L += ["## 2. Blocked signals and reasons", ""]
    if len(blocked):
        b = blocked.assign(kind=blocked["signal_class"].where(blocked["status"] == "blocked", blocked["portfolio_status"] + " (tracked standalone)"))
        L += [_md(b[["strategy", "market", "bar_time", "kind", "block_reason"]]), ""]
        L += ["By reason: " + "; ".join(f"{k}: {v}" for k, v in blocked["block_reason"].fillna("").str.slice(0, 60).value_counts().items()), ""]
    else:
        L += ["_none_", ""]
    # ---------------------------------------------------------------- 3 open positions
    openp = sig[sig["status"].isin(["shadow", "open"])] if len(sig) else sig
    L += ["## 3. Open shadow positions (counted in the group-risk caps when ACCEPTED)", ""]
    if len(openp):
        o = openp.assign(side=openp["direction"].map({1: "BUY", -1: "SELL"}), state=openp["status"].map({"shadow": "waiting for fill/settlement", "open": "open"}))
        L += [_md(o[["strategy", "market", "side", "bar_time", "state", "signal_class", "portfolio_status", "group_name", "risk_pct"]].round({"risk_pct": 2})), ""]
        held = ledger.held_positions()
        gr = pd.DataFrame(held).groupby("group")["risk_pct"].sum().round(2) if held else pd.Series(dtype=float)
        L += ["Group open risk (accepted, % of equity; cap 1.5% per group, 5% total): " + (", ".join(f"{k} {v}%" for k, v in gr.items()) or "none") + f"; total {sum(h['risk_pct'] for h in held):.2f}%", ""]
    else:
        L += ["_none_", ""]
    # ---------------------------------------------------------------- 4 closed trades
    L += ["## 4. Closed trades", ""]
    if len(res):
        r = res.merge(sig[["signal_id", "strategy", "signal_class"]], on="signal_id", how="left") if len(sig) else res
        recent = r[r["recorded_utc"] >= since]
        L += [f"Closed in the window: **{len(recent)}**; closed in total: **{len(r)}**.", ""]
        if len(recent):
            L += [_md(recent[["strategy", "market", "exit_time", "r_net", "pnl_usd", "signal_class"]].round({"r_net": 3, "pnl_usd": 2})), ""]
    else:
        L += ["_no trade has closed yet_", ""]
    # ---------------------------------------------------------------- 5 net R
    st = stats_table(ledger)
    L += ["## 5. Net R and expectancy (hypothetical, $10,000 at 0.5%)", ""]
    L += [_md(st.round(3)) if len(st) else "_no closed trades yet: no expectancy can be stated_", ""]
    L += ["Legacy strategies (P6, P9b, S4, S4N, forward_h4b) report R on their OWN frozen cost conventions (P6/P9b: flat $0.55 spread, no swap; S4: real spread + $0.10 slippage; forward_h4b: real demo fills), so their R is not comparable with module B's net R.", ""]
    # ---------------------------------------------------------------- 6 errors
    ev = ledger.events_since(since)
    L += ["## 6. Data and broker errors", ""]
    bad = [c for c in (checks or []) if c.status != "OK"]
    if ev or bad:
        if bad:
            L += ["Health checks not OK:", ""] + [f"- **{c.status}** {c.name}: {c.detail}" for c in bad] + [""]
        if ev:
            L += ["Pipeline events (warnings and errors):", ""] + [f"- {e['ts_utc']} [{e['level']}] {e['step']}: {e['message']}" for e in ev[-25:]] + [""]
    else:
        L += ["_no errors or warnings in the window_", ""]
    if checks:
        L += ["<details><summary>All health checks</summary>", ""] + [f"- {c.status} {c.name}: {c.detail}" for c in checks] + ["", "</details>", ""]
    # ---------------------------------------------------------------- 7 forward progress
    days = (pd.Timestamp(now_utc.astimezone(timezone.utc).date()) - FORWARD_START).days + 1
    rows = []
    for s in STRATS:
        n_closed = int((r["strategy"] == s).sum()) if len(res) and "strategy" in r else 0
        n_valid = int(((r["strategy"] == s) & (r["signal_class"] == "VALID")).sum()) if len(res) and "strategy" in r else 0
        n_sig = int(((sig["strategy"] == s) & (sig["status"] != "blocked")).sum()) if len(sig) else 0
        rows.append(dict(strategy=s, tracked_signals=n_sig, closed=n_closed, closed_valid=n_valid, trades_needed=MIN_TRADES, days=f"{days}/{MIN_DAYS}",
                         state="COLLECTING" if not (n_valid >= MIN_TRADES and days >= MIN_DAYS) else "MINIMUM SAMPLE REACHED"))
    L += ["## 7. Forward-test progress (start 2026-11-23; need 100 closed VALID trades and 182 days)", "", _md(pd.DataFrame(rows)), "",
          "No conclusion is allowed before the minimum sample. Nothing is promoted automatically: tier changes need your written decision.", ""]
    info.update(new_signals=len(tracked), valid=valid_n, blocked=len(blocked), open=len(openp), closed_total=len(res), errors=len(ev), checks_bad=len(bad))
    return "\n".join(L), info
