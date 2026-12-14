"""Telegram notifications for demo execution: entry / exit messages with a candlestick chart (strategy timeframe, entry, SL, TP).
Credentials come from .env only (TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_IDS = comma separated). The token is never printed or logged; failures report only the error type."""
from __future__ import annotations

import html
import io
import json
import urllib.request
import uuid
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")
TF_NAME = {"M15": "15-minute", "H4": "4-hour", "D1": "daily"}


BG, PANEL, GRID, INK, MUTE = "#0b1118", "#0f1620", "#1d2733", "#d7dde6", "#7b8794"
UP, DOWN, BLUE, AMBER = "#22c55e", "#ef4444", "#38bdf8", "#f59e0b"


def _style(ax, fig):
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(PANEL)
    ax.tick_params(colors=MUTE, labelsize=8)
    ax.grid(color=GRID, alpha=0.6, linewidth=0.6)
    for sp in ax.spines.values():
        sp.set_color(GRID)


def _candles(ax, d):
    from matplotlib.patches import Rectangle
    for i, r in d.iterrows():
        col = UP if r["close"] >= r["open"] else DOWN
        ax.vlines(i, r["low"], r["high"], color=col, linewidth=0.9)
        ax.add_patch(Rectangle((i - 0.32, min(r["open"], r["close"])), 0.64, max(abs(r["close"] - r["open"]), 1e-12), color=col))


def _png(fig) -> bytes:
    buf = io.BytesIO()
    fig.tight_layout()
    fig.savefig(buf, format="png", facecolor=BG)
    return buf.getvalue()


def candle_chart(df, entry: float, sl: float, tp: float, title: str, direction: int, signal_time=None, tp_label: str = "TP", bars: int = 70) -> bytes:
    """PNG candlestick chart of the last `bars` bars (df columns: time, open, high, low, close) with entry, SL and TP lines, in the dashboard's dark style. Memory-light (Agg backend, closed after use)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import pandas as pd
    d = df.iloc[-bars:].reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(9, 5), dpi=105)
    try:
        _style(ax, fig)
        _candles(ax, d)
        n = len(d)
        for y, c, lab in ((entry, BLUE, "ENTRY"), (sl, DOWN, "SL"), (tp, UP, tp_label)):
            ax.hlines(y, -1, n + 1, colors=c, linestyles="--" if lab != "ENTRY" else "-", linewidth=1.1)
            ax.text(n + 1.6, y, f"{lab} {y:,.6g}", color=c, va="center", fontsize=8, clip_on=False)
        if signal_time is not None:
            m = d.index[pd.to_datetime(d["time"]) <= pd.Timestamp(signal_time)]
            if len(m):
                ax.axvline(m[-1], color=BLUE, alpha=0.35, linewidth=0.8)
                ax.scatter(m[-1], entry, marker="^" if direction > 0 else "v", s=90, color=BLUE, zorder=5, edgecolors="white", linewidths=0.6)
        lo, hi = min(d["low"].min(), sl, entry, tp), max(d["high"].max(), sl, entry, tp)
        pad = (hi - lo) * 0.06 or 1
        ax.set_ylim(lo - pad, hi + pad)
        ax.set_xlim(-1, n + 11)
        step = max(1, n // 6)
        ax.set_xticks(range(0, n, step))
        ax.set_xticklabels([str(t)[5:16] for t in d["time"].iloc[::step]], fontsize=8, color=MUTE)
        ax.set_title(title, fontsize=11, loc="left", color=INK, pad=10)
        return _png(fig)
    finally:
        plt.close(fig)


def exit_chart(df, t: dict, title: str, bars: int = 90) -> bytes:
    """Chart screenshot of a FINISHED trade for the exit message: candles with the entry, the initial stop, the target (when it is a real strategy target), the exit and the result.
    df columns: time (broker server time), open, high, low, close; t is a ledger trade row (times in UTC)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import pandas as pd
    from ..timezone import utc_to_server
    d = df.iloc[-bars:].reset_index(drop=True)
    times = pd.to_datetime(d["time"])
    fig, ax = plt.subplots(figsize=(9, 5), dpi=105)
    try:
        _style(ax, fig)
        _candles(ax, d)
        n = len(d)
        buy = t["direction"] > 0

        def idx(utc_iso):
            s = utc_to_server(pd.DatetimeIndex([pd.Timestamp(utc_iso)]))[0].tz_localize(None) if pd.Timestamp(utc_iso).tzinfo else pd.Timestamp(utc_iso)
            return min(max(int(times.searchsorted(s, side="right")) - 1, 0), n - 1)
        i_in, i_out = idx(t["open_time"]), idx(t["close_time"])
        levels = [(t["open_price"], BLUE, "-", "ENTRY"), (t["sl_initial"], DOWN, "--", "SL")]
        if t.get("tp_initial") and not t.get("protective_tp"):
            levels.append((t["tp_initial"], UP, "--", "TP"))
        shown = [d["low"].min(), d["high"].max(), t["close_price"]]
        for y, c, ls, lab in levels:
            ax.hlines(y, 0, n + 1, colors=c, linestyles=ls, linewidth=1.1)
            ax.text(n + 1.6, y, f"{lab} {y:,.6g}", color=c, va="center", fontsize=8, clip_on=False)
            shown.append(y)
        win = (t.get("net_pnl") or 0) > 0
        ax.axvspan(i_in, i_out, color=BLUE, alpha=0.07)
        ax.scatter(i_in, t["open_price"], marker="^" if buy else "v", s=90, color=BLUE, zorder=5, edgecolors="white", linewidths=0.6)
        ax.scatter(i_out, t["close_price"], marker="X", s=90, color=UP if win else DOWN, zorder=5, edgecolors="white", linewidths=0.6)
        ax.text(n + 1.6, t["close_price"], f"EXIT {t['close_price']:,.6g}", color=UP if win else DOWN, va="center", fontsize=8, clip_on=False)
        lo, hi = min(shown), max(shown)
        pad = (hi - lo) * 0.07 or 1
        ax.set_ylim(lo - pad, hi + pad)
        ax.set_xlim(-1, n + 11)
        step = max(1, n // 6)
        ax.set_xticks(range(0, n, step))
        ax.set_xticklabels([str(x)[5:16] for x in times.iloc[::step]], fontsize=8, color=MUTE)
        r = t.get("net_r")
        ax.set_title(f"{title}  ·  {'WIN' if win else 'LOSS'}  {t.get('net_pnl') or 0:+.2f} USD" + (f"  ·  {r:+.2f}R" if r is not None else ""), fontsize=11, loc="left", color=INK, pad=10)
        return _png(fig)
    finally:
        plt.close(fig)


def _e(x) -> str:
    return html.escape(str(x), quote=False)


def entry_messages(*, strategy: str, version: str, symbol: str, timeframe: str, direction: int, reason: str, signal_bar: str, signal_closed_ist: str, fill: float, sl: float, tp: float,
                   protective_tp: bool, lots: float, risk_usd: float, risk_price_usd: float, risk_costs_usd: float, conversion_rate: float, reference_equity: float, real_equity: float, spread: float, slippage: float, account_last3: str, checks_passed: int,
                   experimental: bool = False, test: bool = False, now_ist: str = "", feed_offset=None) -> tuple[str, str]:
    """(caption, details), both Telegram-HTML. The caption (photo, max 1024 characters) is a compact trade card; the details message holds the reason, the aligned table, the timing and the checks."""
    side = "BUY" if direction > 0 else "SELL"
    dot = "\U0001F7E2" if direction > 0 else "\U0001F534"
    risk_dist = abs(fill - sl)
    rr = abs(tp - fill) / risk_dist if risk_dist else 0.0
    head = "\U0001F9EA <b>TEST MESSAGE: SAMPLE ONLY, NOT A REAL TRADE</b>\n<i>no order was sent</i>\n\n" if test else ""
    target = f"<code>{tp:.6g}</code>  <i>trailing exit · safety TP</i>" if protective_tp else f"<code>{tp:.6g}</code>  <i>R:R 1:{rr:.2f}</i>"
    caption = (f"{head}{dot} <b>{side}</b>  ·  <b>{_e(strategy)}</b>  <i>{_e(version)}</i>\n"
               f"<b>{_e(symbol)}</b>  ·  {_e(timeframe)}  ·  {lots} lot  ·  <i>DEMO ORDER OPENED</i>\n\n"
               f"Entry   <code>{fill:.6g}</code>\nStop    <code>{sl:.6g}</code>  <i>({sl - fill:+.5g} · risk <b>${risk_usd:,.2f}</b>)</i>\nTarget  {target}")
    rows = [("Strategy", f"{strategy} ({version})"), ("Instrument", f"{symbol}   {timeframe} ({TF_NAME.get(timeframe, timeframe)})"), ("Direction", side),
            ("Entry (fill)", f"{fill:.6g}"), ("Stop loss", f"{sl:.6g}   ({sl - fill:+.5g})"),
            ("Take profit", f"{tp:.6g}   ({tp - fill:+.5g}, {'PROTECTIVE safety net' if protective_tp else 'strategy target'})"), ("Reward : risk", "trailing stop, no fixed target" if protective_tp else f"1 : {rr:.2f}"),
            ("Lots", f"{lots}  (fixed, never resized)"), ("Risk (all-in)", f"${risk_usd:,.2f}"), ("  stop distance", f"${risk_price_usd:,.2f}"), ("  slippage + comm.", f"${risk_costs_usd:,.2f}"),
            ("  vs real equity", f"{100 * risk_usd / real_equity:.3f}% of ${real_equity:,.0f}"), ("  vs reference", f"{100 * risk_usd / reference_equity:.3f}% of ${reference_equity:,.0f} (reporting only)"),
            ("USD conversion", f"{conversion_rate:.6g} per unit of quote currency"), ("Spread", f"{spread:.5g}"), ("Slippage", f"{slippage:+.5g}"),
            ("Feed offset", "n/a (copied price)" if feed_offset is None else f"{feed_offset:+.5g} (Standard vs Ultra Low)")]
    table = "\n".join(f"{k:<14}{v}" for k, v in rows)
    exp = "\n⚠️ <b>EXPERIMENTAL, DEMO ONLY.</b> Historically rejected by its frozen test.\n" if experimental else ""
    timing = "\n".join(f"{k:<14}{v}" for k, v in (("Signal bar", signal_bar + " (server time)"), ("Bar closed", signal_closed_ist + " IST"), ("Sent", now_ist + " IST")))
    details = (f"<b>WHY THIS TRADE, AND WHY NOW</b>\n{_e(reason)}\n{exp}\n<b>TRADE DETAILS</b>\n<pre>{_e(table)}</pre>\n"
               f"<b>TIMING</b>\n<pre>{_e(timing)}</pre>\n"
               f"<b>CHECKS</b>  {checks_passed} pre-trade checks passed\n<b>ACCOUNT</b>  demo ...{_e(account_last3)} (demo only)")
    return caption, details


def _held(t: dict) -> str:
    """How long the trade was open, from the ledger's UTC times; '' when they cannot be read."""
    try:
        import pandas as pd
        h = (pd.Timestamp(t["close_time"]) - pd.Timestamp(t["open_time"])).total_seconds() / 3600
        return f"{h * 60:.0f} min" if h < 2 else (f"{h:.1f} h" if h < 48 else f"{h / 24:.1f} days")
    except Exception:
        return ""


def exit_messages(t: dict, account_last3: str) -> tuple[str, str]:
    """(caption, details) of the closing message. The caption is the result card (it goes under the trade's chart screenshot); the details hold why it exited and the cost breakdown."""
    side = "BUY" if t["direction"] > 0 else "SELL"
    pnl = t["net_pnl"] or 0.0
    res, dot = ("WIN", "✅") if pnl > 0 else ("LOSS", "\U0001F534") if pnl < 0 else ("FLAT", "⚪")
    prot = "\nℹ️ <b>Protective exit</b>: the artificial safety-net target, not a strategy exit." if t.get("exit_type") == "protective_tp" else ""
    held = _held(t)
    caption = (f"{dot} <b>{res}</b>  <b>{pnl:+,.2f} USD</b>  ·  <b>{(t['net_r'] or 0):+.2f}R</b>\n"
               f"<b>{_e(t['strategy'])}</b>  ·  {side}  ·  {_e(t['symbol'])}  ·  {t['lots']} lot" + (f"  ·  held {held}" if held else "") + "\n\n"
               f"Entry  <code>{t['open_price']:.6g}</code>\nExit   <code>{t['close_price']:.6g}</code>  <i>({_e(t.get('exit_type') or 'n/a')})</i>\n\n"
               f"<i>{_e(str(t['exit_reason'])[:300])}</i>{prot}")
    rows = [("Strategy", f"{t['strategy']} {t['version'] or ''}"), ("Instrument", f"{t['symbol']}   {side}   {t['lots']} lots"), ("Entry", f"{t['open_price']:.6g}   {t['open_time']} UTC"),
            ("Exit", f"{t['close_price']:.6g}   {t['close_time']} UTC"), ("Profit", f"{t['profit']:+.2f}"), ("Commission", f"{t['commission']:+.2f}"), ("Swap", f"{t['swap']:+.2f}"),
            ("Net P&L", f"{pnl:+.2f}"), ("Net R", f"{(t['net_r'] or 0):+.2f}"), ("Exit type", f"{t.get('exit_type') or 'n/a'}")]
    table = "\n".join(f"{k:<12}{v}" for k, v in rows)
    details = f"<b>RESULT</b>\n<pre>{_e(table)}</pre>\n<b>ACCOUNT</b>  demo ...{_e(account_last3)} (demo only)"
    return caption, details


def exit_message(t: dict, account_last3: str) -> str:
    """The whole closing message as one text (no chart)."""
    cap, det = exit_messages(t, account_last3)
    return f"{cap}\n\n<b>WHY IT EXITED</b>\n{_e(t['exit_reason'])}\n\n{det}"


def cut_html(text: str, limit: int = 1000) -> str:
    """Shorten Telegram-HTML to at most `limit` characters without breaking it: never inside a tag or an entity, and every tag that was open is closed (a cut like '<b>Entry <co' is rejected by Telegram)."""
    import re
    if len(text) <= limit:
        return text
    t = text[: limit - 3 - 24]                                          # room for '...' and up to a few closing tags
    if t.rfind("<") > t.rfind(">"):
        t = t[: t.rfind("<")]
    amp = t.rfind("&")
    if amp > t.rfind(";") and len(t) - amp <= 8:
        t = t[:amp]
    stack = []
    for m in re.finditer(r"<(/?)(b|i|u|s|code|pre|a)\b[^>]*>", t):
        if m.group(1):
            if stack and stack[-1] == m.group(2):
                stack.pop()
        else:
            stack.append(m.group(2))
    return t + "..." + "".join(f"</{x}>" for x in reversed(stack))


def send_once_per_chat(notifier, led, key: str, text: str, png: bytes | None = None, details: str | None = None) -> bool:
    """Send to every chat that has not received this message yet and remember it PER CHAT (a hash of the chat id, never the id itself), so a failure for one chat never repeats the message to the others
    and never marks it as delivered to a chat it did not reach. True once every configured chat has it."""
    import hashlib
    mark = lambda c: f"{key}:{hashlib.sha256(str(c).encode()).hexdigest()[:10]}"
    for c in notifier.chats:
        if led.get_state(mark(c)) is None and notifier.send(text, png, details=details, chats=[c]):
            led.set_state(mark(c), "1")
    return all(led.get_state(mark(c)) is not None for c in notifier.chats)


class Notifier:
    def __init__(self, env: dict):
        self.token = env.get("TELEGRAM_BOT_TOKEN", "")
        self.chats = [c.strip() for c in env.get("TELEGRAM_CHAT_IDS", env.get("TELEGRAM_CHAT_ID", "")).split(",") if c.strip()]

    @property
    def configured(self) -> bool:
        return bool(self.token and self.chats)

    def _post(self, method: str, fields: dict, files: dict | None = None) -> bool:
        url = f"https://api.telegram.org/bot{self.token}/{method}"
        try:
            if files:
                b = uuid.uuid4().hex
                body = b""
                for k, v in fields.items():
                    body += f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
                for k, (fn, data) in files.items():
                    body += f'--{b}\r\nContent-Disposition: form-data; name="{k}"; filename="{fn}"\r\nContent-Type: image/png\r\n\r\n'.encode() + data + b"\r\n"
                body += f"--{b}--\r\n".encode()
                req = urllib.request.Request(url, data=body, headers={"Content-Type": f"multipart/form-data; boundary={b}"})
            else:
                req = urllib.request.Request(url, data=json.dumps(fields).encode(), headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return bool(json.loads(r.read().decode()).get("ok"))
        except Exception as e:                                          # never include the URL (it contains the token)
            print(f"telegram send failed: {type(e).__name__}", flush=True)
            return False

    def send(self, text: str, png: bytes | None = None, only_first: bool = False, details: str | None = None, chats: list | None = None) -> int:
        """HTML-formatted message. With a chart: the chart carries `text` as its caption (max 1024 characters) and `details` follows as a second message.
        Returns how many chats received it."""
        if not self.configured:
            return 0
        sent = 0
        for chat in (chats if chats is not None else (self.chats[:1] if only_first else self.chats)):
            ok = False
            if png:
                cap = cut_html(text, 1000)
                ok = self._post("sendPhoto", {"chat_id": chat, "caption": cap, "parse_mode": "HTML"}, {"photo": ("chart.png", png)})
                if ok and details:
                    self._post("sendMessage", {"chat_id": chat, "text": details, "parse_mode": "HTML"})
            else:
                ok = self._post("sendMessage", {"chat_id": chat, "text": text, "parse_mode": "HTML"})
            sent += int(ok)
        return sent


def ist_now() -> str:
    return datetime.now(timezone.utc).astimezone(IST).strftime("%Y-%m-%d %H:%M")
