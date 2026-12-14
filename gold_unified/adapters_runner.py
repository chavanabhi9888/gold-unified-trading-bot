"""Runs the legacy adapters (separate processes) and turns their JSON into engine candidates and ledger results.
Frozen strategy code is never imported here; the adapters verify their own hash manifests before running."""
from __future__ import annotations

import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from .lock import run_child
from .shadow_engine import Candidate, record_blocked
from .store import Ledger

ROOT = Path(__file__).resolve().parent.parent
GOLD_CONTRACT = 100.0            # USD per 1.0 lot per 1.00 price move
GOLD_LOT = (0.01, 0.01, 50.0)    # vmin, vstep, vmax


class AdapterError(RuntimeError):
    pass


def run_adapter(script: str, mode: str, payload=None, args: tuple = (), timeout: int = 3600, env: dict | None = None) -> dict:
    with tempfile.TemporaryDirectory(dir=str(ROOT / "work")) as td:
        out = Path(td) / "out.json"
        cmd = [sys.executable, "-I", str(ROOT / "adapters" / script), mode, "--out", str(out), *args]
        if payload is not None:
            inp = Path(td) / "in.json"
            inp.write_text(json.dumps(payload, default=str), encoding="utf-8")
            cmd += ["--in", str(inp)]
        r = run_child(cmd, timeout=timeout, env={**os.environ, **(env or {})})      # killed with this process if it dies; recorded in the held locks
        if r.returncode != 0 or not out.exists():
            raise AdapterError(f"{script} {mode} failed (exit {r.returncode}): {(r.stderr or r.stdout)[-400:].strip()}")
        return json.loads(out.read_text(encoding="utf-8"))


# ------------------------------------------------------------------------------------------------ P6 / P9b
def p6_candidates(timeout: int = 3600, args: tuple = ()) -> tuple[list[Candidate], dict]:
    res = run_adapter("p6_adapter.py", "signals", timeout=timeout, args=args)
    return p6_candidates_from_result(res), res


def p6_candidates_from_result(res: dict) -> list[Candidate]:
    out = []
    for c in res["candidates"]:
        s = c["sig"]
        bar = pd.Timestamp(c["bar_time"])
        d = 1 if s["side"] == "BUY" else -1
        out.append(Candidate(c["version_key"], "legacy", "GOLD", "METALS", d, str(bar), bar + pd.Timedelta(minutes=15), float(s["entry"]), float(s["sl"]),
                             float(s["risk"]) * GOLD_CONTRACT, *GOLD_LOT, payload=dict(sig=s, version_key=c["version_key"]), note=f"{s.get('mode')} {s.get('tf')} level {s.get('level')}"))
    return out


# ------------------------------------------------------------------------------------------------ S4 / S4N
def s4_candidates(timeout: int = 1800, args: tuple = (), env: dict | None = None, script: str = "s4_adapter.py") -> tuple[list[Candidate], list[tuple[Candidate, str]], dict]:
    res = run_adapter(script, "signals", timeout=timeout, args=args, env=env)
    s4, gated = [], []
    for c in res["candidates"]:
        s = c["sig"]
        open_srv = pd.Timestamp(c["bar_open_server"])
        d = int(s["dir"])
        base = dict(market="GOLD", group="METALS", direction=d, bar_time=str(open_srv), entry_server=open_srv + pd.Timedelta(minutes=240), entry_ref=float(s["entry_price"]),
                    stop=float(s["sl"]), risk_per_lot_usd=abs(float(s["entry_price"]) - float(s["sl"])) * GOLD_CONTRACT, vmin=GOLD_LOT[0], vstep=GOLD_LOT[1], vmax=GOLD_LOT[2],
                    payload=dict(sig=s, signal_time_utc=c["signal_time_utc"]), note=str(s.get("setup", "")))
        s4.append(Candidate(strategy="S4", version="v1.0", **base))
        n = Candidate(strategy="S4N", version="v1.1.0-news", **base)
        if c["s4n_passes_frozen_gate"]:
            s4.append(n)
        else:
            gated.append((n, "S4N frozen NewsGuard blocked this S4 signal"))
    return s4, gated, res


# ------------------------------------------------------------------------------------------------ native ports of forward_h4b / forward_h4pb
def native_signals(strategy: str, lookback: int = 1, timeout: int = 600) -> dict:
    """Signals of the last `lookback` closed bars from the vendored FROZEN code of forward_h4b ('h4b', M5, via adapters/h4b_live_adapter.py) or forward_h4pb ('h4pb', H4), computed on closed candles read (read-only) from the Standard terminal.
    The caller holds work/mt5.lock. Returns the adapter's JSON: server_now, last_closed_bar, candidates[]. Nothing here places an order."""
    script = {"h4b": "h4b_live_adapter.py", "h4b_long": "h4b_long_live_adapter.py", "h4b_trail": "h4b_trail_live_adapter.py", "h4pb_simple": "h4pb_simple_adapter.py", "h4pb": "h4pb_adapter.py"}[strategy]       # h4b: the live wrapper around the frozen adapter, so a breakout is seen on the candle that just closed
    return run_adapter(script, "signals", args=("--lookback", str(lookback)), timeout=timeout)


# ------------------------------------------------------------------------------------------------ settlement
def _save(ledger: Ledger, sid: str, sig_row: dict, **r) -> bool:
    ok = ledger.save_shadow_result(signal_id=sid, market=sig_row["market"], direction=sig_row["direction"], risk_usd=sig_row["risk_usd"], pnl_usd=r["r_net"] * (sig_row["risk_usd"] or 0.0),
                                   recorded_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"), **r)
    ledger.set_status(sid, "closed")
    return ok


def settle_p6(ledger: Ledger) -> dict:
    items, rows = [], {}
    for strat in ("P6", "P9b"):
        for s in ledger.shadow_signals(strat):
            rows[s["signal_id"]] = s
            items.append(dict(signal_id=s["signal_id"], sig=json.loads(s["payload"])["sig"]))
    out = {"closed": 0, "open": 0, "missing": 0}
    if not items:
        return out
    for r in run_adapter("p6_adapter.py", "settle", items, timeout=600)["results"]:
        row = rows[r["signal_id"]]
        if r["state"] == "closed":
            out["closed"] += _save(ledger, r["signal_id"], row, entry_time=row["bar_time"], exit_time=r["exit_time"], entry_fill=r["entry_fill"], exit_fill=r["exit_fill"],
                                   bars_held=r["bars_held"], r_price=r["r_net"], r_swap=0.0, r_net=r["r_net"])
        elif r["state"] == "open":
            ledger.set_status(r["signal_id"], "open")
            out["open"] += 1
        else:
            out["missing"] += 1
            ledger.log_event("settle_p6", "WARN", f"signal bar missing in store for {r['signal_id']}")
    return out


def settle_s4(ledger: Ledger) -> dict:
    items, rows = [], {}
    for strat in ("S4", "S4N"):
        for s in ledger.shadow_signals(strat):
            rows[s["signal_id"]] = s
            items.append(dict(signal_id=s["signal_id"], sig=json.loads(s["payload"])["sig"]))
    out = {"closed": 0, "open": 0, "unfilled": 0, "open_detail": []}
    if not items:
        return out
    for r in run_adapter("s4_adapter.py", "settle", items, timeout=1200)["results"]:
        row = rows[r["signal_id"]]
        if r["state"] == "closed":
            out["closed"] += _save(ledger, r["signal_id"], row, entry_time=r["entry_time"], exit_time=r["exit_time"], entry_fill=r["entry_fill"], exit_fill=None,
                                   bars_held=int(r["hold_min"] // 240), r_price=r["r_net"], r_swap=0.0, r_net=r["r_net"])
        elif r["state"] == "open":
            ledger.set_status(r["signal_id"], "open")
            out["open"] += 1
            out["open_detail"].append(dict(strategy=row.get("strategy"), signal_id=r["signal_id"], unrealised_r=r.get("unrealised_r")))
        else:
            out["unfilled"] += 1                 # no fill (limit never hit / stop too tight) or data not yet available: stays pending
    return out


def apply_gated(ledger: Ledger, gated: list[tuple[Candidate, str]]) -> int:
    return sum(record_blocked(ledger, c, "BLOCKED_NEWS", why) for c, why in gated)
