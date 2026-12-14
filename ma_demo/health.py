"""Is each strategy's signal evaluation working? Separate from the tick heartbeat, which only says that the program ran.

One counter per strategy, kept in the bot's ledger so it survives restarts. Warnings go through the alerts outbox (saved first, delivered and retried without MT5).
  first failure          warning at once
  3 in a row             CRITICAL (health_critical_after)
  same error again       nothing new until health_repeat_s has passed (also when it comes and goes); a different error is reported at once
  all strategies failing CRITICAL system warning
  working again          recovery notice, when a failure of that episode was reported
Only a candle that was really judged counts. Nothing new to judge (or MA_M5 waiting while its position is open) is neither success nor failure.
A missing support / resistance level, no signal, a stale signal or a refused plan are normal results, not failures. Nothing here can open, change or close a position."""
from __future__ import annotations

import json
import re

from . import NAMES, alerts

NEVER = -1e18


def state(led, name: str) -> dict:
    raw = led.get_state(f"health:{name}")
    return json.loads(raw) if raw else dict(fails=0, since=0.0, last_ok=None, error="", told=False, critical=False, sent={})


def _put(led, name: str, value: dict) -> None:
    led.set_state(f"health:{name}", json.dumps(value))


def _signature(error: Exception) -> str:
    return f"{type(error).__name__}: {re.sub(r'[0-9]+', '#', str(error))[:120]}"          # numbers (times, prices) do not make an error "different"


def record(led, results: dict, f: dict, now: float) -> None:
    """results: strategy -> True (judged), an Exception (the evaluation failed) or None (nothing to judge). One call per evaluation, with every enabled strategy."""
    states = {name: state(led, name) for name in results}
    messages = []
    for name, result in results.items():
        s = states[name]
        if isinstance(result, Exception):
            _failed(s, name, result, f, now, messages)
        elif result:
            if s["fails"] and s["told"]:
                messages.append((f"health:{name}:ok", name, f"MA DEMO RECOVERED - {NAMES.get(name, name)}\nStrategy evaluation works again at {alerts._at(now)}.\n"
                                 f"It failed {s['fails']} time(s) in a row since {alerts._at(s['since'])}; last error: {s['error']}"))
            s.update(fails=0, since=0.0, error="", told=False, critical=False, last_ok=now)
    down = len(states) > 1 and all(s["fails"] for s in states.values())
    _system(led, states, down, f, now, messages)
    for name, s in states.items():
        _put(led, name, s)
    if f["health_alerts"]:
        for key, name, text in messages:
            if name:
                others = ", ".join(f"{NAMES.get(n, n)} {'FAILING' if o['fails'] else 'not failing'}" for n, o in states.items() if n != name)
                text += (f"\nOther strategy: {others}" if others else "") + "\nThis is about new signals; open trades are handled by a separate step."
            alerts.queue(led, f"{key}:{int(now)}", text, now)


def _failed(s: dict, name: str, error: Exception, f: dict, now: float, messages: list) -> None:
    sig = _signature(error)
    s["fails"] += 1
    if s["fails"] == 1:
        s["since"] = now
    s["error"] = f"{type(error).__name__}: {str(error)[:200]}"
    critical = s["fails"] >= f["health_critical_after"]
    escalate = critical and not s["critical"]
    s["sent"] = {k: t for k, t in s["sent"].items() if now - t < f["health_repeat_s"]}
    if not (escalate or sig not in s["sent"]):
        return
    s["sent"][sig] = now
    s["told"] = True
    s["critical"] = critical
    title = "CRITICAL" if critical else "WARNING"
    messages.append((f"health:{name}:fail:{s['fails']}", name, f"MA DEMO {title} - {NAMES.get(name, name)} evaluation is failing\nTime: {alerts._at(now)}\nError: {s['error']}\n"
                     f"Failures in a row: {s['fails']} (since {alerts._at(s['since'])})\nLast successful evaluation: {alerts._at(s['last_ok'])}\nNo new {NAMES.get(name, name)} entries while this lasts."))


def _system(led, states: dict, down: bool, f: dict, now: float, messages: list) -> None:
    raw = led.get_state("health:system")
    s = json.loads(raw) if raw else dict(active=False, since=0.0, last_alert=NEVER, told=False)
    if down:
        if not s["active"]:
            s.update(active=True, since=now, told=False)
        if now - s["last_alert"] >= f["health_repeat_s"]:
            lines = "\n".join(f"- {NAMES.get(n, n)}: {x['error']} ({x['fails']} in a row, last success {alerts._at(x['last_ok'])})" for n, x in states.items())
            messages.append(("health:system", "", f"MA DEMO CRITICAL SYSTEM ALERT - every strategy evaluation is failing\nTime: {alerts._at(now)}\n{lines}\n"
                             f"No new entries. This is about new signals; check the open positions in MT5.\n{alerts.status_text(led)}"))
            s.update(last_alert=now, told=True)
    elif s["active"]:
        if s["told"]:
            messages.append(("health:system:ok", "", f"MA DEMO - strategy evaluation is no longer failing everywhere\nTime: {alerts._at(now)}\n"
                             + "\n".join(f"- {NAMES.get(n, n)}: {'still failing' if x['fails'] else 'not failing'}" for n, x in states.items())))
        s.update(active=False, told=False)
    led.set_state("health:system", json.dumps(s))
