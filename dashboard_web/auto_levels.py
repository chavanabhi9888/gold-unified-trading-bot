"""Automatic extra level (owner, 14 Dec 2026): "if I forgot to update the levels, after they broke change them from your side".

WHEN: the last closed 15-minute candle (closed after the levels were saved) closes above the highest typed level, or below the lowest.
      A break of a middle level changes nothing.
WHAT: ONE level is added on that side: the nearest 15-minute swing high / low of the last 5 broker days at least 20.00 beyond that close;
      if there is none, the nearest daily pivot (P, R1-R3, S1-S3 of yesterday) at least 20.00 beyond it; if there is none, nothing is added.
The owner's levels all stay. Added ones are listed under "auto" in data/manual_levels.json; the owner's next save replaces everything.
TELEGRAM (owner, 14 Dec 2026): every change of the levels (the owner's save, an added one, or removal) is sent with a 15-minute chart, within 5 minutes.
NOT TESTED ON HISTORY. These levels are read by Level bounce (trades) and MA 1m / MA 5m / P6 / P9b / h4b (entry blocks).

Run by charts.py every 5 minutes. Reads the Standard terminal (read-only, under mt5.lock); writes only the levels file, its history and its own
state files; sends one Telegram message per change. OFF (adding only, messages stay): create the file config/AUTO_LEVELS_OFF.   python auto_levels.py --dry  shows, changes nothing."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

FILE = ROOT / "data" / "manual_levels.json"
FOLDER = ROOT / "data" / "manual_levels"
STATE = FOLDER / "auto_state.json"
SENT = FOLDER / "sent_state.json"
CHART_CANDLES = 192                                                             # two days of 15-minute candles
OFF = ROOT / "config" / "AUTO_LEVELS_OFF"
PAUSED = ROOT / "work" / "BOTS_PAUSED.txt"
MIN_GAP, SWING_N, DAYS, MAX_LEVELS = 20.0, 3, 5, 12


def broken_side(levels: list[float], close: float) -> int:
    """+1: closed above the highest level, -1: below the lowest, 0: still between them."""
    if not levels:
        return 0
    return 1 if close > max(levels) else -1 if close < min(levels) else 0


def swings(m15: pd.DataFrame) -> list[float]:
    """Turning points of the last DAYS broker days: a high (low) not beaten by the SWING_N candles on each side."""
    days = sorted(m15.time.dt.normalize().unique())[-DAYS:]
    d = m15[m15.time.dt.normalize().isin(days)].reset_index(drop=True)
    h, l, out = d.high.to_numpy(float), d.low.to_numpy(float), []
    for i in range(SWING_N, len(d) - SWING_N):
        if h[i] >= h[i - SWING_N:i].max() and h[i] > h[i + 1:i + SWING_N + 1].max():
            out.append(float(h[i]))
        if l[i] <= l[i - SWING_N:i].min() and l[i] < l[i + 1:i + SWING_N + 1].min():
            out.append(float(l[i]))
    return out


def pivots(d1: pd.DataFrame) -> list[float]:
    """Daily pivots of the last closed daily candle."""
    if d1 is None or not len(d1):
        return []
    h, l, c = (float(d1[k].iat[-1]) for k in ("high", "low", "close"))
    p = (h + l + c) / 3
    return [p, 2 * p - l, p + (h - l), h + 2 * (p - l), 2 * p - h, p - (h - l), l - 2 * (h - p)]


def propose(side: int, close: float, m15: pd.DataFrame, d1: pd.DataFrame) -> tuple[float, str] | None:
    """(new level, where it came from) beyond the close on the broken side, or None."""
    for found, source in ((swings(m15), "15m swing of the last 5 days"), (pivots(d1), "daily pivot")):
        far = [v for v in found if side * (v - close) >= MIN_GAP]
        if far:
            return round(min(far, key=lambda v: abs(v - close)), 2), source
    return None


def updated_record(record: dict, side: int, level: float, source: str, close: float, now: datetime) -> dict | None:
    """The saved record with the new level added. The owner's saved time and picture stay. None when the list is full of the owner's own levels."""
    levels = [float(v) for v in record["levels"]]
    auto = list(record.get("auto") or [])
    if len(levels) >= MAX_LEVELS:
        if not auto:
            return None
        drop = max(auto, key=lambda a: abs(a["level"] - close))
        auto.remove(drop)
        levels.remove(drop["level"])
    auto.append(dict(level=level, added_utc=now.isoformat(timespec="seconds"), source=source, broke="above" if side > 0 else "below", close=round(close, 2)))
    return dict(record, levels=sorted(set(levels + [level])), auto=auto)


def read(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def run(m15: pd.DataFrame, d1: pd.DataFrame, closed_utc: datetime, now: datetime, notify, dry: bool = False) -> str:
    """One check. m15 / d1: CLOSED candles only; closed_utc: when the last 15-minute candle closed. Returns what happened."""
    record = read(FILE)
    if not record or not record.get("levels"):
        return "no typed levels"
    if not len(m15) or closed_utc <= datetime.fromisoformat(record["saved_utc"]):
        return "no 15m candle closed since the levels were saved"
    levels, close = [float(v) for v in record["levels"]], float(m15.close.iat[-1])
    side = broken_side(levels, close)
    if not side:
        return f"close {close:.2f} is between the levels {min(levels):g} and {max(levels):g}: nothing to do"
    edge = max(levels) if side > 0 else min(levels)
    broke = f"15m close {close:.2f} is {'above your highest' if side > 0 else 'below your lowest'} level {edge:g}"
    found = propose(side, close, m15, d1)
    new = found and updated_record(record, side, found[0], found[1], close, now)
    if not new:
        key = f"{record['saved_utc']}:{side}"
        if not dry and (read(STATE) or {}).get("told") != key:                  # say it once, not every 5 minutes
            STATE.parent.mkdir(parents=True, exist_ok=True)
            STATE.write_text(json.dumps(dict(told=key)), encoding="utf-8")
            notify(f"LEVELS: {broke}. I found no new level to add. Please update your levels on the dashboard.")
        return broke + ": no new level found"
    text = f"LEVELS: {broke}. I added {found[0]:,.2f} ({found[1]}). Your levels are kept; save new ones on the dashboard to replace all."
    if dry:
        return "DRY RUN: " + text
    if read(FILE) != record:                                                    # the owner saved in the meantime: theirs wins
        return "levels changed while checking: nothing written"
    tmp = FILE.with_suffix(".auto.tmp")
    tmp.write_text(json.dumps(new), encoding="utf-8")
    tmp.replace(FILE)
    FOLDER.mkdir(parents=True, exist_ok=True)
    with (FOLDER / "history.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(dict(new, saved_utc=now.isoformat(timespec="seconds"), auto_added=found[0])) + "\n")
    return text                                                                 # announce() sends it, with the chart


def picture(m15: pd.DataFrame, levels: list[float], added: list[float]) -> bytes:
    """PNG: the last two days of 15-minute candles (times in IST) with every level as a line; automatic ones dashed."""
    import io
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from ma_demo.tick import to_utc
    d = m15.iloc[-CHART_CANDLES:].reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(10, 5.6), dpi=110)
    fig.patch.set_facecolor("#0f1420")
    ax.set_facecolor("#161d2c")
    try:
        for i, r in enumerate(d.itertuples()):
            colour = "#2fbf71" if r.close >= r.open else "#e5534b"
            ax.vlines(i, r.low, r.high, color=colour, linewidth=0.8)
            ax.add_patch(plt.Rectangle((i - 0.32, min(r.open, r.close)), 0.64, max(abs(r.close - r.open), 0.05), color=colour))
        price, n = float(d.close.iat[-1]), len(d)
        for v in levels:
            colour = "#f2b134" if v in added else "#4ea1ff"
            ax.hlines(v, -1, n, color=colour, linewidth=1.3, linestyle="--" if v in added else "-")     # stops before its label
            word = "resistance" if v > price else "support"
            ax.text(n + 1, v, f"{v:,.2f}  {word}{' (auto)' if v in added else ''}", color=colour, va="center", fontsize=9)
        shown = list(levels) + [float(d.low.min()), float(d.high.max())]
        pad = (max(shown) - min(shown)) * 0.06 + 1
        ax.set_ylim(min(shown) - pad, max(shown) + pad)
        ax.set_xlim(-1, n + 38)                                                   # room for the labels
        ticks = sorted({round(k * (n - 1) / 5) for k in range(6)})            # first and latest candle included
        ist = [to_utc(d.time.iat[i].to_pydatetime()) + timedelta(hours=5, minutes=30) for i in ticks]
        ax.set_xticks(ticks, [t.strftime("%d %b %H:%M") for t in ist])
        ax.tick_params(colors="#c9d1e0", labelsize=8)
        ax.set_title(f"GOLD 15 minute · last closed price {price:,.2f} · times IST", color="#ffffff", fontsize=11)
        buf = io.BytesIO()
        fig.savefig(buf, format="png", facecolor=fig.get_facecolor(), bbox_inches="tight")
        return buf.getvalue()
    finally:
        plt.close(fig)


def caption(record: dict, price: float) -> str:
    auto = {a["level"]: a for a in record.get("auto") or []}
    levels = sorted((float(v) for v in record["levels"]), reverse=True)
    rows = [f"{v:,.2f}  {'resistance' if v > price else 'support'}{'  (added automatically)' if v in auto else ''}" for v in levels]
    if auto:
        a = max(auto.values(), key=lambda x: x["added_utc"])
        head = f"<b>Gold levels: {a['level']:,.2f} added automatically</b>\n15m close {a['close']:,.2f} broke {a['broke']} your levels ({a['source']})."
    else:
        head = "<b>Gold levels updated</b>"
    return head + "\n\n" + "\n".join(rows) + f"\n\nLast 15m close {price:,.2f}"


def announce(m15: pd.DataFrame, send, chats: list) -> str:
    """Send the levels with a chart when they differ from what each chat last got. send(text, png, chat) -> True when delivered."""
    import hashlib
    record = read(FILE)
    levels = [float(v) for v in (record or {}).get("levels") or []]
    key = f"{record['saved_utc']}|{sorted(levels)}" if levels else "none"
    state = read(SENT) or {}
    done = state.get("done", []) if state.get("key") == key else []
    ids = {c: hashlib.sha256(str(c).encode()).hexdigest()[:10] for c in chats}          # never the chat id itself
    todo = [c for c in chats if ids[c] not in done]
    if not todo or (not levels and not state):                                  # nothing new, or never had levels
        return "telegram: nothing new"
    if levels and not len(m15):
        return "telegram: no candles for the chart yet"
    if levels:
        text, png = caption(record, float(m15.close.iat[-1])), picture(m15, sorted(levels), [a["level"] for a in record.get("auto") or []])
    else:
        text, png = "<b>Gold levels removed.</b> The bots use their own levels again.", None
    for c in todo:
        if send(text, png, c):
            done.append(ids[c])
    FOLDER.mkdir(parents=True, exist_ok=True)
    SENT.write_text(json.dumps(dict(key=key, done=done)), encoding="utf-8")
    return f"telegram: sent to {sum(ids[c] in done for c in todo)} of {len(todo)} chat(s)"


def main(dry: bool = False) -> str:
    if PAUSED.exists():
        return "bots paused"
    import MetaTrader5 as mt5
    from gold_unified.guard import load_env_file
    from gold_unified.lock import FileLock
    from gold_unified.demo.telegram_trade import Notifier
    from ma_demo.tick import STD_TERMINAL, frame, to_server, to_utc
    now = datetime.now(timezone.utc)
    with FileLock(ROOT / "work" / "mt5.lock", wait_s=20, ttl_s=120):
        if not mt5.initialize(path=STD_TERMINAL, timeout=15000):
            return "Standard terminal not reachable"
        try:
            mt5.symbol_select("GOLD", True)
            r15 = mt5.copy_rates_from_pos("GOLD", mt5.TIMEFRAME_M15, 0, 700)     # noqa: bar-limit (5 broker days of 15-minute candles)
            rd = mt5.copy_rates_from_pos("GOLD", mt5.TIMEFRAME_D1, 0, 10)        # noqa: bar-limit (yesterday only, for the pivots)
        finally:
            mt5.shutdown()
    if r15 is None or rd is None or not len(r15):
        return "no candles"
    srv = to_server(now)
    m15, d1 = frame(r15, 15, srv), frame(rd, 1440, srv)
    if not len(m15):
        return "no closed candles"
    closed = to_utc(m15.time.iat[-1].to_pydatetime() + timedelta(minutes=15))
    n = Notifier(load_env_file(ROOT / ".env"))
    result = "adding is switched off" if OFF.exists() else run(m15, d1, closed, now, lambda t: n.send(t), dry)
    if dry:
        return result
    return result + " | " + announce(m15, lambda text, png, chat: bool(n.send(text, png, chats=[chat])), n.chats)


if __name__ == "__main__":
    print(main("--dry" in sys.argv))
