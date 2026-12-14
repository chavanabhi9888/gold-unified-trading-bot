"""Spike alerts and market headlines for the dashboard's "Market news" panel. ALERTS ONLY: it never moves a stop, never places or closes anything.
Spike: a 5-minute candle whose range (high - low) is MORE than SPIKE_X times the average range of the 20 candles before it. The candle still forming is checked too (shown as "forming").
Headlines: Economic Times public RSS (title, time and link only), every 10 minutes, kept when they match KEYWORDS. They are shown beside the alerts; nothing says a headline caused a move.
live_prices.py calls run() every minute. Writes only reports\\trade_charts\\news_panel.json and copies it into live.json as "news_panel". Standard library + MetaTrader5 (candles only, under mt5.lock).
Usage: python news_watch.py"""
from __future__ import annotations

import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from gold_unified import atomic  # noqa: E402

FOLDER = ROOT / "reports" / "trade_charts"
STORE, LIVE = "news_panel.json", "live.json"
STD_TERMINAL = "C:/Program Files/XMTrading MT5/terminal64.exe"
SERVER_TZ = ZoneInfo("Europe/Athens")
MARKETS = ("GOLD", "BTCUSD")
SPIKE_X, LOOKBACK = 3.0, 20
FIRST_BARS, BARS = 2040, 300                       # about 7 days the first time, about 25 hours afterwards
KEEP = timedelta(days=7)
FEEDS = ("https://economictimes.indiatimes.com/markets/commodities/rssfeeds/1808152121.cms", "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms")
SOURCE = "Economic Times"
HEADLINES_EVERY_S = 600
KEYWORDS = re.compile(r"\b(gold|silver|bullion|fed|federal reserve|powell|fomc|dollar|inflation|treasury yields?|rate[- ](cut|hike)s?|bitcoin|crypto\w*|crude|oil prices?)\b", re.I)


# ------------------------------------------------------------------------------------------------ spikes
def detect(market: str, bars: list, now: datetime) -> list[dict]:
    """bars: [(open time UTC, open, high, low, close)] ascending. One record per spike candle, dated by its CLOSE time."""
    out = []
    for i in range(LOOKBACK, len(bars)):
        t, o, h, l, c = bars[i][:5]
        average = sum(b[2] - b[3] for b in bars[i - LOOKBACK:i]) / LOOKBACK
        close_at = t + timedelta(minutes=5)
        forming = close_at > now
        if average <= 0 or (h - l) / average <= SPIKE_X or (forming and i != len(bars) - 1):
            continue
        out.append(dict(market=market, at=close_at.isoformat(timespec="seconds"), ratio=round((h - l) / average, 3), move=round(c - o, 2), range=round(h - l, 2),
                        direction="UP" if c > o else "DOWN" if c < o else "FLAT", forming=forming))
    return out


def merge_spikes(old: list, new: list, now: datetime) -> list:
    """A closed candle replaces its forming record; a forming record whose candle did not end as a spike is dropped; a week is kept."""
    rows = {(s["market"], s["at"]): s for s in old if not s.get("forming")}
    rows.update({(s["market"], s["at"]): s for s in new})
    cut = now - KEEP
    return sorted((s for s in rows.values() if datetime.fromisoformat(s["at"]) >= cut and s["ratio"] > SPIKE_X), key=lambda s: (s["at"], s["market"]))


def fetch_bars(mt5, symbol: str, n: int) -> list:
    mt5.symbol_select(symbol, True)
    rates = mt5.copy_rates_from_pos(symbol, mt5.TIMEFRAME_M5, 0, n)          # noqa: bar-limit (alert window only)
    out = []
    for r in (rates if rates is not None else []):                           # MT5 gives server wall-clock time written as if it were UTC
        t = datetime.fromtimestamp(int(r["time"]), timezone.utc).replace(tzinfo=SERVER_TZ).astimezone(timezone.utc)
        try:
            volume = float(r["tick_volume"])
        except (KeyError, ValueError, IndexError):
            volume = 0.0
        out.append((t, float(r["open"]), float(r["high"]), float(r["low"]), float(r["close"]), volume))
    return out


# ------------------------------------------------------------------------------------------------ headlines
def parse_feed(xml: bytes) -> list[dict]:
    out = []
    for item in ET.fromstring(xml).findall(".//item"):
        title, link, stamp = ((item.findtext(k) or "").strip() for k in ("title", "link", "pubDate"))
        if not title or not link.startswith("https://economictimes.indiatimes.com/") or not KEYWORDS.search(title):
            continue
        try:
            at = parsedate_to_datetime(stamp).astimezone(timezone.utc)
        except (TypeError, ValueError):
            continue
        out.append(dict(at=at.isoformat(timespec="seconds"), title=title[:240], url=link, source=SOURCE))
    return out


def _get(url: str) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "headline-reader/1.0"}), timeout=8) as r:
        return r.read(3_000_000)


def merge_headlines(old: list, new: list, now: datetime) -> list:
    rows = {h["url"]: h for h in old}
    rows.update({h["url"]: h for h in new})
    cut = now - KEEP
    return sorted((h for h in rows.values() if datetime.fromisoformat(h["at"]) >= cut), key=lambda h: h["at"])[-300:]


# ------------------------------------------------------------------------------------------------ store
def load(folder: Path | None = None) -> dict:
    try:
        return json.loads(((folder or FOLDER) / STORE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def run(now: datetime | None = None, folder: Path | None = None, mt5=None, get=_get) -> dict:
    now, folder = now or datetime.now(timezone.utc), folder or FOLDER
    state, report = load(folder), {}
    stamp = now.isoformat(timespec="seconds")
    try:
        from gold_unified.lock import FileLock
        if mt5 is None:
            import MetaTrader5 as mt5
        found, read, m5 = [], [], []
        with FileLock(ROOT / "work" / "mt5.lock", wait_s=10, ttl_s=120):
            if mt5.initialize(path=STD_TERMINAL, timeout=15000):
                try:
                    for m in MARKETS:
                        bars = fetch_bars(mt5, m, BARS if state.get("checked") else FIRST_BARS)
                        if len(bars) > LOOKBACK:
                            found += detect(m, bars, now)
                            if m == "GOLD":                          # closed candles with volume, for the h4b chart of the "Next trade" panel
                                m5 = [[b[0].isoformat(timespec="seconds"), b[1], b[2], b[3], b[4], int(b[5])] for b in bars if b[0] + timedelta(minutes=5) <= now][-320:]
                            read.append(m)
                finally:
                    mt5.shutdown()
        if read:
            state["spikes"] = merge_spikes([s for s in state.get("spikes", [])], found, now)
            state["checked"] = stamp
        report["markets"] = read
    except Exception as e:                                                   # the terminal or its lock is busy: try again next minute
        report["spikes"] = f"skipped: {type(e).__name__}"
    tried = state.get("headlines_tried")
    if not tried or (now - datetime.fromisoformat(tried)).total_seconds() >= HEADLINES_EVERY_S:
        state["headlines_tried"], got, ok = stamp, [], False
        for url in FEEDS:
            try:
                got += parse_feed(get(url))
                ok = True
            except Exception as e:
                report["headlines"] = f"a feed was not read: {type(e).__name__}"
        if ok:
            state["headlines"] = merge_headlines(state.get("headlines", []), got, now)
            state["headlines_checked"] = stamp
    if m5:
        folder.mkdir(parents=True, exist_ok=True)
        atomic.write_text(folder / "gold_m5.json", json.dumps(dict(bars=m5)))
    state["rule"] = f"5-minute candle range more than {SPIKE_X:g}x the average of the previous {LOOKBACK}"
    folder.mkdir(parents=True, exist_ok=True)
    atomic.write_text(folder / STORE, json.dumps(state))
    try:
        live = json.loads((folder / LIVE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        live = {"updated": None, "prices": {}}
    live["news_panel"] = state
    atomic.write_text(folder / LIVE, json.dumps(live))
    return dict(report, spike_count=len(state.get("spikes", [])), headline_count=len(state.get("headlines", [])))


if __name__ == "__main__":
    print(run())
