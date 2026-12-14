"""Followers for the frozen forward_h4b and forward_h4pb bots. Each frozen bot keeps running on its own (Standard) demo account and writes its own ledger. A follower READS that ledger
(read-only, nothing of the bot is touched) and, for every new ORDER row, offers the same trade to the demo-execution pipeline, which applies this account's own checks at the fixed lot.
It also reports the bot's own discretionary exits (time stop, max hold, flat before rollover) so that the copy is closed the same way. Standard library only, so the sleeping tick can poll it cheaply."""
from __future__ import annotations

import csv
import os
from pathlib import Path

LEDGER = Path(r"C:\scalp\scalp_system\reports\forward_h4b\ledger.csv")
LEDGERS = {
    "forward_h4b": LEDGER,
    "forward_h4pb": Path(r"C:\scalp\research_v2\results\forward\ledger.csv"),
}
TAGS = {"forward_h4b": "h4b", "forward_h4pb": "h4pb"}          # state-key prefixes ("h4b" keeps the keys used since the first version)
BOT_SL_TP_NOTES = ("SL", "TP")                                 # exits done by the broker's own stop/target: our copy has its own SL/TP, nothing to mirror


def pending_orders(led, ledger_path: Path = LEDGER, tag: str = "h4b") -> list[dict]:
    """ORDER rows of a frozen bot not yet followed. One os.stat() when nothing changed."""
    if not Path(ledger_path).exists():
        return []
    mtime = str(os.stat(ledger_path).st_mtime_ns)
    if led.get_state(f"{tag}_mtime") == mtime and led.get_state(f"{tag}_pending") == "0":
        return []
    out = []
    with open(ledger_path, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r.get("event") == "ORDER" and r.get("ticket") and led.get_state(f"{tag}_followed:{r['ticket']}") is None:
                out.append(r)
    led.set_state(f"{tag}_mtime", mtime)
    led.set_state(f"{tag}_pending", str(len(out)))
    return out


def mark_followed(led, ticket: str, tag: str = "h4b", signal_id: str | None = None) -> None:
    led.set_state(f"{tag}_followed:{ticket}", "1")
    if signal_id:
        led.set_state(f"{tag}_copy:{ticket}", signal_id)      # which of OUR signals is the copy of this bot ticket
    led.set_state(f"{tag}_pending", "1")                       # re-read once more on the next tick to refresh the pending count


def pending_exits(led, ledger_path: Path = LEDGER, tag: str = "h4b") -> list[dict]:
    """Exits the frozen bot made ITSELF for tickets we copied (time stop / max hold / rollover flat, or a close that was neither SL nor TP) and not yet mirrored.
    Returns dicts: ticket, reason, signal_id."""
    if not Path(ledger_path).exists():
        return []
    out, seen = [], set()
    with open(ledger_path, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            ev, t = str(r.get("event") or ""), str(r.get("ticket") or "")
            if not t or t in seen or led.get_state(f"{tag}_followed:{t}") is None or led.get_state(f"{tag}_exit_done:{t}") is not None:
                continue
            note = str(r.get("note") or "").strip()
            if ev.startswith("EXIT_") or (ev == "CLOSED" and note.upper() not in BOT_SL_TP_NOTES):
                seen.add(t)
                out.append(dict(ticket=t, reason=(ev[5:] if ev.startswith("EXIT_") else note) or "closed by the bot", signal_id=led.get_state(f"{tag}_copy:{t}")))
    return out


def mark_exit_done(led, ticket: str, tag: str = "h4b") -> None:
    led.set_state(f"{tag}_exit_done:{ticket}", "1")
