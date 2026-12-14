"""HTML building blocks for the static dashboards. Every dynamic value is escaped. No external resources."""
from __future__ import annotations

import html
import json
from collections.abc import Sequence
from datetime import datetime, timezone

from .theme import CSS, JS

E = html.escape

# fixed categorical slot per strategy (never repainted); native ports use the colour of the strategy they replace
SLOTS = ["", "P6", "P9b", "S4", "S4N", "forward_h4b", "forward_h4pb"]
ALIAS = {"forward_h4b_native": "forward_h4b", "forward_h4pb_native": "forward_h4pb"}


def dot(strategy: str) -> str:
    s = ALIAS.get(strategy, strategy)
    if s not in SLOTS:
        return ""
    return f"<span class='dot' style='background:var(--s{SLOTS.index(s) + 1})' aria-hidden='true'></span>"


def tag(text, kind: str = "") -> str:
    return f"<span class='tag {kind}'>{E(str(text))}</span>"


def pill(text: str, kind: str = "") -> str:
    """text may contain simple markup written by this module (never user data)."""
    return f"<span class='pill {kind}'>{text}</span>"


def kpi(label: str, value: str, sub: str = "", cls: str = "") -> str:
    return f"<div class='kpi'><span>{label}</span><b class='{cls}'>{value}</b>" + (f"<i>{sub}</i>" if sub else "") + "</div>"


def callout(title: str, body: str, kind: str = "", icon: str = "i") -> str:
    return f"<div class='callout {kind}' role='note'><div class='ic' aria-hidden='true'>{icon}</div><div><b>{title}</b>{body}</div></div>"


def card(sec_id: str, title: str, body: str, sub: str = "", right: str = "") -> str:
    return (f"<section class='card' id='{sec_id}' aria-labelledby='{sec_id}-h'><header><h2 id='{sec_id}-h'>{title}</h2>{right}"
            + (f"<p class='sub'>{sub}</p>" if sub else "") + f"</header>{body}</section>")


def empty(text: str) -> str:
    return f"<div class='empty'>{text}</div>"


def money(x, nd: int = 2, signed: bool = False) -> str:
    if x is None or (isinstance(x, float) and x != x):
        return "n/a"
    sign = ("+" if x > 0 else "-" if x < 0 else "") if signed else ("-" if x < 0 else "")
    return f"{sign}${abs(x):,.{nd}f}"


def num(x, nd: int = 2, suf: str = "") -> str:
    return "n/a" if x is None or (isinstance(x, float) and x != x) else f"{x:,.{nd}f}{suf}"


def cls_sign(x) -> str:
    return "pos" if isinstance(x, (int, float)) and x > 0 else "neg" if isinstance(x, (int, float)) and x < 0 else ""


def chart(kind: str, points: list[dict], label: str, unit: str = "$", base=None, h: int = 230) -> str:
    """kind: line | bars | hbars. points: [{x, v, n?, c?}]. Drawn in the browser; the tables next to each chart are the text alternative."""
    if kind == "line" and len(points) < 2:
        return empty("Not enough snapshots yet: the line appears after the second equity snapshot.")
    if not points:
        return empty("Nothing to chart yet.")
    return (f"<div class='chart' data-kind='{kind}' data-h='{h}' data-unit='{E(unit)}' data-label='{E(label)}' data-base='{'' if base is None else base}' "
            f"data-points='{E(json.dumps(points), quote=True)}'></div>")


def table(tid: str, cols: Sequence[tuple], rows: Sequence[dict], caption: str = "", filterable: bool = True, empty_text: str = "Nothing here yet.") -> str:
    """cols: (key, header, kind) with kind in text|num|wrap|html. Cells of kind 'html' are inserted as given (the caller escapes); everything else is escaped.
    A row value may be a (display, sortvalue) tuple."""
    if not rows:
        return empty(empty_text)
    th = "".join(f"<th scope='col' class='{'num' if k == 'num' else ''}'>{E(h)}</th>" for _, h, k in cols)
    body = ""
    for r in rows:
        tds = ""
        for key, _, k in cols:
            v = r.get(key, "")
            sv = None
            if isinstance(v, tuple):
                v, sv = v
            cell = v if k == "html" else E("" if v is None else str(v))
            c = ("num " if k == "num" else "") + ("wrapcell " if k == "wrap" else "") + (r.get("_cls", {}).get(key, ""))
            tds += f"<td class='{c.strip()}'" + (f" data-v='{E(str(sv))}'" if sv is not None else "") + f">{cell}</td>"
        body += f"<tr>{tds}</tr>"
    flt = f"<div class='tools-row'><input class='filter' type='search' placeholder='Filter rows' aria-label='Filter {E(caption or tid)}' data-for='{tid}'></div>" if filterable and len(rows) > 6 else ""
    cap = f"<caption>{E(caption)}</caption>" if caption else ""
    return f"{flt}<div class='scroll'><table id='{tid}' data-sort>{cap}<thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div>"


def mini(title: str, items: Sequence[tuple], badge: str = "") -> str:
    dl = "".join(f"<dt>{E(k)}</dt><dd>{v}</dd>" for k, v in items)
    return f"<div class='mini'><h3>{title}{badge}</h3><dl>{dl}</dl></div>"


def timeline(items: Sequence[tuple]) -> str:
    lis = "".join(f"<li><time>{E(d)}</time><b>{E(t)}</b><span>{E(x)}</span></li>" for d, t, x in items)
    return f"<ol class='timeline'>{lis}</ol>"


def page(title: str, subtitle: str, badge: str, sections: Sequence[tuple], body: str, generated: datetime, warn_min: int, regen_cmd: str, other: tuple[str, str], reload_min: int = 5) -> str:
    """sections: (id, label) for the sticky navigation; other: (href, label) of the sibling dashboard."""
    gen = generated.astimezone(timezone.utc).isoformat(timespec="seconds")
    nav = "".join(f"<a href='#{i}'>{E(lbl)}</a>" for i, lbl in sections)
    return (
        "<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
        f"<meta name='color-scheme' content='light dark'><title>{E(title)}</title><style>{CSS}</style></head><body><a class='skip' href='#main'>Skip to content</a>"
        f"<header class='top'><div class='wrap bar'><div class='brand'><div class='logo' aria-hidden='true'>GU</div><h1>{E(title)}<small>{subtitle}</small></h1></div>"
        f"<div class='tools'>{badge}<span class='fresh' id='fresh' data-generated='{gen}' data-warn-min='{warn_min}' data-reload-min='{reload_min}' data-cmd='{E(regen_cmd)}' role='status'><i></i>Updated <b>now</b></span>"
        f"<a class='btn' href='{E(other[0])}'>{E(other[1])}</a><button class='btn' id='themebtn' type='button' aria-label='Toggle light or dark theme'>Light / Dark</button></div></div>"
        f"<nav class='sec' aria-label='Sections'><div class='wrap'>{nav}</div></nav></header>"
        f"<main id='main'><div class='wrap'>{body}</div></main>"
        f"<footer class='foot'><div class='wrap'>Static page generated {generated.strftime('%d %b %Y %H:%M')} local time. Read-only view: it places no orders and holds no secrets. "
        f"Rebuild with <code>{E(regen_cmd)}</code> <button class='btn' type='button' data-copy='{E(regen_cmd)}'>Copy</button></div></footer><script>{JS}</script></body></html>")
