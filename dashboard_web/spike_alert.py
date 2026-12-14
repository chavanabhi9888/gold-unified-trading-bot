"""Telegram message when a spike (news_watch.py: more than 3x) happens while a demo trade of that market is open. ALERT ONLY: it never moves a stop, never places or closes anything.
Reads the saved spikes, the demo ledgers (read-only) and the saved prices. Each spike is sent once to each chat; a failed send is retried while the spike is still recent.
live_prices.py calls run() every minute, after news_watch. Credentials come from .env through the project's notifier and are never printed. Writes only reports\\trade_charts\\spike_sent.json."""
from __future__ import annotations

import hashlib
import html
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))
from gold_unified import atomic  # noqa: E402
import news_watch  # noqa: E402
import server as S  # noqa: E402

IST = ZoneInfo("Asia/Kolkata")
SENT = "spike_sent.json"
RECENT = timedelta(minutes=10)          # older spikes are history: never sent late (for example after the PC was asleep)
CANDLE = timedelta(minutes=5)


def open_trades() -> list[dict]:
    return [t for t in S.demo_trades("ALL") + S.demo_trades("CRYPTO") if t["status"] == "open"]


def due(spikes: list, trades: list, now: datetime) -> list[tuple[str, dict, list]]:
    """(key, spike, open trades of its market that were opened before the spike candle closed) for the recent spikes."""
    out = []
    for s in spikes:
        at = datetime.fromisoformat(s["at"])                                 # the candle CLOSE time (in the future while it is forming)
        if not (-CANDLE <= now - at <= RECENT) or s["ratio"] <= news_watch.SPIKE_X:
            continue
        mine = [t for t in trades if t["market"] == s["market"] and t["open"] and datetime.fromisoformat(t["open"]) < at]
        if mine:
            out.append((f"{s['market']}|{s['at']}", s, mine))
    return out


def message(spike: dict, trades: list, price: dict | None) -> str:
    at = datetime.fromisoformat(spike["at"]).astimezone(IST)
    lines = [f"⚠️ <b>SPIKE ALERT · {html.escape(spike['market'])}</b>",
             f"5-min candle <b>{spike['ratio']:.2f}x</b> normal ({spike['direction']} {abs(spike['move']):,.2f})",
             f"Candle {at - CANDLE:%H:%M}-{at:%H:%M} IST" + (" · still forming: size and direction can change" if spike.get("forming") else ""), "", f"<b>Open demo trades: {len(trades)}</b>"]
    for t in trades:
        d = 1 if t["side"] == "BUY" else -1
        move = {"UP": 1, "DOWN": -1}.get(spike["direction"], 0)
        tag = "🔴 AGAINST" if move == -d else "🟢 in favour" if move == d else "⚪ flat"
        stop = t.get("sl_now") or t.get("sl")
        line = f"{tag} · {html.escape(str(t['strategy']))} {t['side']} @ {t['entry']:,.2f}" + (f" | stop {stop:,.2f}" if stop else "")
        if price:
            now_px = price["bid"] if d > 0 else price["ask"]
            line += f" | now {now_px:,.2f}" + (f" ({(now_px - stop) * d:,.2f} from stop)" if stop else "")
        lines.append(line)
    lines += ["", "Alert only: the bot did not move a stop or close a trade."]
    return "\n".join(lines)


def _notifier():
    from gold_unified.demo.telegram_trade import Notifier
    from gold_unified.guard import load_env_file
    return Notifier(load_env_file(ROOT / ".env"))


def run(now: datetime | None = None, folder: Path | None = None, notifier=None, trades: list | None = None) -> dict:
    now, folder = now or datetime.now(timezone.utc), folder or news_watch.FOLDER
    trades = open_trades() if trades is None else trades
    todo = due(news_watch.load(folder).get("spikes", []), trades, now) if trades else []
    if not todo:
        return dict(open_trades=len(trades), sent=0)
    notifier = notifier or _notifier()
    if not notifier.configured:
        return dict(open_trades=len(trades), sent=0, note="Telegram is not configured")
    try:
        sent = json.loads((folder / SENT).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        sent = {}
    sent = {k: v for k, v in sent.items() if now - datetime.fromisoformat(k.split("|")[1]) < timedelta(days=2)}
    try:
        prices = json.loads((folder / "live.json").read_text(encoding="utf-8")).get("prices", {})
    except (OSError, ValueError):
        prices = {}
    count = 0
    for key, spike, mine in todo:
        p = prices.get(spike["market"])
        if p:
            try:
                if now - datetime.fromisoformat(p["time"]) > timedelta(minutes=3):
                    p = None                                                 # an old price is left out of the message
            except (KeyError, TypeError, ValueError):
                p = None
        text = message(spike, mine, p)
        for chat in notifier.chats:
            who = hashlib.sha256(str(chat).encode()).hexdigest()[:10]        # the chat id itself is not saved
            if who not in sent.get(key, []) and notifier.send(text, chats=[chat]):
                sent.setdefault(key, []).append(who)
                atomic.write_text(folder / SENT, json.dumps(sent))           # saved after every send, so a crash cannot repeat it
                count += 1
    return dict(open_trades=len(trades), sent=count)


if __name__ == "__main__":
    print(run())
