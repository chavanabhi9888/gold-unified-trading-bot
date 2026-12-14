"""MA demo warnings: an outbox that keeps every warning until it is delivered, and detection of a terminal that cannot be used.

Everything is stored in the bot's ledger, so it survives restarts. Nothing here talks to MT5: delivery is a function given by the caller (Telegram over the internet).
A warning that cannot be delivered stays recorded as undelivered and is tried again. Nothing here can open, change or close a position."""
from __future__ import annotations

import json
from datetime import datetime
from zoneinfo import ZoneInfo

from . import NAMES, reliability

BOT = "MA demo bot (MA 1m, MA 5m)"
RETRY_S = 55.0              # an undelivered warning is tried again at most about once a minute
EARLY_S = 5.0               # the ticks are a minute apart and jitter: a threshold is reached a few seconds early rather than a minute late
OUTBOX_MAX = 40
IST = ZoneInfo("Asia/Kolkata")


def _get(led, key: str, default):
    raw = led.get_state(key)
    return json.loads(raw) if raw else default


def _put(led, key: str, value) -> None:
    led.set_state(key, json.dumps(value) if value else "")


def _at(ts: float | None) -> str:
    return "never recorded" if not ts else datetime.fromtimestamp(ts, IST).strftime("%d %b %H:%M:%S IST")


# ------------------------------------------------------------------ outbox
def undelivered(led) -> list[dict]:
    return _get(led, "alert_outbox", [])


def queue(led, key: str, text: str, now: float) -> None:
    """Record a warning for delivery. A warning with the same key that is still undelivered is not added twice."""
    box = undelivered(led)
    if any(x["key"] == key for x in box):
        return
    box.append(dict(id=f"{key}:{int(now)}", key=key, text=text, created=now, attempts=0, last_try=0.0))
    for old in box[:-OUTBOX_MAX]:
        led.log("ERROR", "alert_dropped", f"too many undelivered warnings; dropped: {old['text'][:300]}")
    _put(led, "alert_outbox", box[-OUTBOX_MAX:])
    led.log("CRITICAL", "alert", text)


def flush(led, deliver, now: float, new_only: bool = False) -> int:
    """Try to deliver. deliver(id, text) -> True only when it really arrived. After one failure the rest wait for the next call (a dead network must not stall the tick)."""
    sent = 0
    for item in undelivered(led):
        if (new_only and item["attempts"]) or (item["attempts"] and now - item["last_try"] < RETRY_S):
            continue
        late = f"\n(raised {_at(item['created'])}, delivered late)" if item["attempts"] else ""
        try:
            ok = bool(deliver(item["id"], item["text"] + late))
        except Exception:
            ok = False
        box = undelivered(led)
        if ok:
            _put(led, "alert_outbox", [x for x in box if x["id"] != item["id"]])
            led.log("INFO", "alert_delivered", f"{item['id']} after {item['attempts'] + 1} attempt(s)")
            sent += 1
            continue
        if not item["attempts"]:
            led.log("WARN", "alert_undelivered", f"{item['id']}: could not be delivered; kept and retried")
        _put(led, "alert_outbox", [dict(x, attempts=x["attempts"] + 1, last_try=now) if x["id"] == item["id"] else x for x in box])
        break
    return sent


# ------------------------------------------------------------------ what is at risk
def status_text(led) -> str:
    lines, pending = [], []
    for t in led.open_trades():
        side = "BUY" if t["direction"] > 0 else "SELL"
        stop = f"{t['sl_current']:.2f}" if t["sl_current"] else "NONE"
        lines.append(f"- {t['ticket']} {NAMES.get(t['strategy'], t['strategy'])} {side}, entry {t['open_price']:.2f}, stop on record {stop}")
        waiting = reliability.pending_close(led, t["ticket"])
        if waiting:
            pending.append(f"- close {t['ticket']}: {waiting['reason']} (waiting since {_at(waiting['since'])})")
        elif reliability.requests(led, t["ticket"]):
            want = reliability.requests(led, t["ticket"])[-1]
            pending.append(f"- stop of {t['ticket']} to {want['sl']:.2f}: not confirmed")
    return "\n".join(["Affected positions:"] + (lines or ["- none on record"]) + ["Pending safety actions:"] + (pending or ["- none"]))


# ------------------------------------------------------------------ the terminal cannot be used
def is_down(led) -> bool:
    return bool(_get(led, "link", None))


def link_down(led, why: str, f: dict, now: float) -> None:
    """Call on every failed attempt to use the demo terminal. Warns when the outage reaches each threshold, then every disconnect_repeat_s."""
    if not f["link_alerts"]:
        return
    state = _get(led, "link", None) or dict(since=now, fired=[], last_alert=0.0)
    elapsed = now - state["since"]
    marks = sorted(float(t) for t in f["disconnect_alert_s"])
    due = [t for t in marks if elapsed >= t - EARLY_S and t not in state["fired"]]
    repeat = not due and elapsed >= marks[-1] and now - state["last_alert"] >= f["disconnect_repeat_s"] - EARLY_S
    if due or repeat:
        queue(led, f"link:{int(state['since'])}:{int(due[-1]) if due else int(elapsed)}",
              f"MA DEMO ALERT - {BOT}\nThe demo terminal cannot be used for {elapsed / 60:.0f} min: {why}\nLast successful check: {_at(_get(led, 'link_last_ok', None))}\n{status_text(led)}\n"
              "While this lasts only the stop and target held by the broker protect the positions. Check MT5.", now)
        state.update(fired=state["fired"] + due, last_alert=now)
    _put(led, "link", state)


def link_ok(led, now: float) -> None:
    """Call after the terminal was verified (connected, the approved demo account, trading allowed)."""
    state = _get(led, "link", None)
    if state and state["fired"]:
        queue(led, f"link_back:{int(state['since'])}", f"MA DEMO - {BOT}\nThe demo terminal works again after {(now - state['since']) / 60:.0f} min. Check the positions in MT5.\n{status_text(led)}", now)
    _put(led, "link", None)
    _put(led, "link_last_ok", now)
