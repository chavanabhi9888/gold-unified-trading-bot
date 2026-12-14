"""Chart screenshots and live prices for the dashboard. A SEPARATE process from the web server (the server stays standard-library only and read-only).
Reads the ledgers (read-only, through server.py's loaders), the candle stores and, for open trades only, the current bid/ask of the Standard terminal (read-only: symbol_info_tick, under mt5.lock, short wait).
Writes ONLY into reports\\trade_charts\\: <bot id>\\<ticket or signal id>.png and live.json. Never places or changes anything.
Usage: python charts.py [--force]      (scheduled every 5 minutes by GOLD_UNIFIED_Trade_Charts; closed trades are drawn once, open trades every run)"""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))
from gold_unified import atomic  # noqa: E402
import server as S  # noqa: E402  (BOTS, trade loaders, IMAGE_ROOT; no side effects on import)

OUT = S.IMAGE_ROOT
STD_TERMINAL = "C:/Program Files/XMTrading MT5/terminal64.exe"
# raw strategy name -> (store, timeframe minutes)
SOURCE = {"P6": ("gold", 15), "P9b": ("gold", 15), "S4": ("gold", 240), "S4N": ("gold", 240), "forward_h4pb_native": ("gold", 240), "forward_h4pb": ("gold", 240),
          "forward_h4b_native": ("gold", 15), "forward_h4b": ("gold", 15), "S4_BTC": ("btc", 240), "H4B_BTC": ("btc", 240), "GB4_C": ("gold", 60),
          "SR_M15": ("gold", 15), "LIQ_M5": ("gold", 15), "MA_M1": ("gold", 15), "MA_S1": ("gold", 15), "MA_M5": ("gold", 15), "MA15_CARRY": ("gold", 15), "MA15_ONCE": ("gold", 15), "MA30_ONCE": ("gold", 15)}          # no M1 / M5 candle store: trade pictures use M15, like h4b
PRICE_SYMBOL = {"GOLD": "GOLD", "BTCUSD": "BTCUSD"}
BG, PANEL, GRID, INK, MUTE = "#0b1118", "#0f1620", "#1d2733", "#d7dde6", "#7b8794"
UP, DOWN, BLUE, AMBER = "#22c55e", "#ef4444", "#38bdf8", "#f59e0b"


def utc_naive(iso: str | None) -> pd.Timestamp | None:
    return pd.Timestamp(iso).tz_convert("UTC").tz_localize(None) if iso else None


_cache: dict = {}


def candles(store: str, tf: int) -> pd.DataFrame:
    """Closed candles with a naive UTC `t` column (candle OPEN)."""
    k = (store, tf)
    if k in _cache:
        return _cache[k]
    if store == "btc":
        d = atomic.read_parquet(ROOT / "data" / "btc_live" / "BTC_H4_utc.parquet")
        d = d.assign(t=pd.DatetimeIndex(d["time"]).tz_convert("UTC").tz_localize(None))
    else:
        from gold_unified.timezone import server_to_utc
        d = atomic.read_parquet(ROOT / "data" / "gold" / ({15: "M15", 60: "H1", 240: "H4"}[tf] + ".parquet"))
        d = d.assign(t=server_to_utc(pd.DatetimeIndex(d["time"])).tz_localize(None))
    _cache[k] = d.sort_values("t").reset_index(drop=True)
    return _cache[k]


def window(df: pd.DataFrame, t_in: pd.Timestamp, t_out: pd.Timestamp | None, tf: int, before: int = 45, after: int = 18, max_bars: int = 170) -> pd.DataFrame:
    """The candles shown: `before` bars ahead of the entry through `after` bars past the exit (or the latest candle for an open trade), capped at max_bars."""
    step = pd.Timedelta(minutes=tf)
    end = (t_out + after * step) if t_out is not None else df["t"].iloc[-1] + step
    d = df[(df["t"] >= t_in - before * step) & (df["t"] <= end)]
    if len(d) > max_bars:
        d = d.iloc[-max_bars:]
    return d.reset_index(drop=True)


def render(trade: dict, d: pd.DataFrame, tf: int, live_price: float | None = None) -> bytes:
    """One PNG for one trade: candles, entry, stop, target (when it is real), exit, and the result in the title. Dark theme to match the dashboard."""
    import io
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    buy = trade["side"] == "BUY"
    entry, sl, tp, exit_ = trade.get("entry"), trade.get("sl"), trade.get("tp"), trade.get("exit")
    t_in, t_out = utc_naive(trade.get("open")), utc_naive(trade.get("close")) if trade["src"] == "demo" else None
    fig, ax = plt.subplots(figsize=(10, 5.2), dpi=100)
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(PANEL)
    try:
        for i, r in d.iterrows():
            col = UP if r.close >= r.open else DOWN
            ax.vlines(i, r.low, r.high, color=col, linewidth=0.9)
            ax.add_patch(plt.Rectangle((i - 0.32, min(r.open, r.close)), 0.64, max(abs(r.close - r.open), 1e-9), color=col))
        n = len(d)

        def idx(t):
            if t is None:
                return None
            k = int(np.searchsorted(d["t"].to_numpy(), np.datetime64(t), side="right")) - 1
            return min(max(k, 0), n - 1)
        i_in, i_out = idx(t_in), idx(t_out)
        levels = [(entry, BLUE, "-", "ENTRY"), (sl, DOWN, "--", "SL")]
        if tp is not None and not (trade.get("extra") or {}).get("protective"):
            levels.append((tp, UP, "--", "TP"))
        if trade.get("sl_now") and sl and abs(trade["sl_now"] - sl) > 1e-9:
            levels.append((trade["sl_now"], AMBER, ":", "SL now"))
        shown = [d["low"].min(), d["high"].max()]
        for y, c, ls, lab in levels:
            if y is None:
                continue
            ax.hlines(y, 0, n + 7, colors=c, linestyles=ls, linewidth=1.1)
            ax.text(n + 7.4, y, f"{lab} {y:,.2f}", color=c, va="center", fontsize=8, clip_on=False)
            shown.append(y)
        if tp is not None and (trade.get("extra") or {}).get("protective"):
            ax.text(0.5, 0.97, "TP = far safety-net (not shown)", transform=ax.transAxes, color=MUTE, fontsize=8, va="top")
        if i_in is not None and entry is not None:
            ax.scatter(i_in, entry, marker="^" if buy else "v", s=90, color=BLUE, zorder=5, edgecolors="white", linewidths=0.6)
            ax.axvline(i_in, color=BLUE, alpha=0.25, linewidth=0.8)
        if i_out is not None and exit_ is not None:
            ax.scatter(i_out, exit_, marker="X", s=80, color=UP if (trade.get("pnl") or 0) > 0 else DOWN, zorder=5, edgecolors="white", linewidths=0.6)
            if i_in is not None:
                ax.axvspan(i_in, i_out, color=BLUE, alpha=0.06)
        elif trade["status"] == "open" and live_price is not None and i_in is not None:
            ax.axhline(live_price, color=MUTE, linestyle=":", linewidth=0.9)
            ax.text(0.5, live_price, f"now {live_price:,.2f}", color=INK, fontsize=8, va="bottom")
            ax.axvspan(i_in, n - 1, color=BLUE, alpha=0.06)
            shown.append(live_price)
        lo, hi = min(shown), max(shown)
        pad = (hi - lo) * 0.07 or 1
        ax.set_ylim(lo - pad, hi + pad)
        ax.set_xlim(-1, n + 6)
        step = max(1, n // 7)
        ax.set_xticks(range(0, n, step))
        ist = d["t"].dt.tz_localize("UTC").dt.tz_convert("Asia/Kolkata")
        ax.set_xticklabels([f"{x:%d %b %H:%M}" for x in ist.iloc[::step]], fontsize=8, color=MUTE)
        ax.tick_params(colors=MUTE, labelsize=8)
        ax.grid(color=GRID, alpha=0.6, linewidth=0.6)
        for sp in ax.spines.values():
            sp.set_color(GRID)
        r_txt = f"{trade['r']:+.2f}R" if trade.get("r") is not None else ("open" if trade["status"] == "open" else trade["status"])
        pnl = f"  ·  {trade['pnl']:+,.2f} USD" if trade.get("pnl") is not None and trade["src"] == "demo" else ""
        tfname = {1: "M1", 5: "M5", 15: "M15", 60: "H1", 240: "H4"}.get(tf, f"{tf}m")
        ax.set_title(f"{trade['strategy']}  {trade['side']}  {trade['market']}  ·  {tfname}  ·  {r_txt}{pnl}  ·  {trade['src'].upper()}", color=INK, fontsize=11, loc="left", pad=10)
        fig.tight_layout()
        buf = io.BytesIO()
        fig.savefig(buf, format="png", facecolor=BG)
        return buf.getvalue()
    finally:
        plt.close(fig)


def raw_strategy(trade: dict) -> str:
    return trade.get("strategy_raw") or trade["strategy"]


def needs_render(trade: dict, png: Path, force: bool) -> bool:
    if force or not png.exists():
        return True
    if trade["status"] == "open":
        return True
    close = trade.get("close")
    return bool(close and png.stat().st_mtime < pd.Timestamp(close).timestamp())      # drawn while it was still open: draw the final picture once


def fetch_prices(markets: set) -> dict:
    """Current bid/ask of the Standard terminal for the markets of open trades (read-only). Falls back to the last stored close when the terminal or its lock is busy."""
    out = {}
    if not markets:
        return out
    try:
        import MetaTrader5 as mt5
        from gold_unified.lock import FileLock
        with FileLock(ROOT / "work" / "mt5.lock", wait_s=20, ttl_s=120):
            if mt5.initialize(path=STD_TERMINAL, timeout=15000):
                try:
                    for m in markets:
                        mt5.symbol_select(PRICE_SYMBOL[m], True)
                        t = mt5.symbol_info_tick(PRICE_SYMBOL[m])
                        if t is not None and t.bid > 0:
                            out[m] = dict(bid=float(t.bid), ask=float(t.ask), time=datetime.now(timezone.utc).isoformat(timespec="seconds"), source="terminal")
                finally:
                    mt5.shutdown()
    except Exception:
        pass
    for m in markets - set(out):
        try:
            d = candles("btc" if m == "BTCUSD" else "gold", 240 if m == "BTCUSD" else 15)
            out[m] = dict(bid=float(d["close"].iloc[-1]), ask=float(d["close"].iloc[-1]), time=str(d["t"].iloc[-1]) + "Z", source="last candle close")
        except Exception:
            pass
    return out


def merge_prices(f: Path, new: dict) -> dict:
    """Per market keep whichever price is NEWER: live_prices.py refreshes the file every minute with terminal quotes, so this slower run must never overwrite them with an older candle-close fallback."""
    try:
        old = json.loads(f.read_text(encoding="utf-8")).get("prices", {})
    except Exception:
        old = {}
    out = dict(old)
    for m, p in new.items():
        try:
            if m not in old or pd.Timestamp(p["time"]).tz_convert("UTC") >= pd.Timestamp(old[m]["time"]).tz_convert("UTC"):
                out[m] = p
        except Exception:
            out[m] = p
    return out


def live_candles(markets: set, bars: int = 96) -> dict:
    """The latest stored candles of each market with an open trade, for the live cards of the web page: [open time (UTC ISO), open, high, low, close]."""
    out = {}
    for m in markets:
        try:
            tf = 240 if m == "BTCUSD" else 15
            d = candles("btc" if m == "BTCUSD" else "gold", tf).tail(bars)
            out[m] = dict(tf=tf, bars=[[r.t.isoformat() + "Z", round(float(r.open), 2), round(float(r.high), 2), round(float(r.low), 2), round(float(r.close), 2)] for r in d.itertuples()])
        except Exception:
            pass
    return out


def excursions(trades: list) -> dict:
    """For each closed demo trade: how far (in price) it went in its favour and against it while open, from the whole M15 (gold) or H4 (BTC) candles inside the trade plus its entry and exit prices.
    Approximate: bid candles of the Standard terminal, and the part-candles around entry and exit are left out, so the real extremes can be larger."""
    out = {}
    for t in trades:
        if t["src"] != "demo" or t["status"] != "closed" or t["id"] in out or t.get("entry") is None or t.get("exit") is None:
            continue
        try:
            tf = 240 if t["market"] == "BTCUSD" else 15
            d = candles("btc" if t["market"] == "BTCUSD" else "gold", tf)
            t_in, t_out, step = utc_naive(t["open"]), utc_naive(t["close"]), pd.Timedelta(minutes=tf)
            if d["t"].iloc[0] > t_in or d["t"].iloc[-1] + step < t_out - step:
                continue                                                      # the stored candles do not cover the whole trade (yet)
            w = d[(d["t"] >= t_in) & (d["t"] + step <= t_out)]
            side = 1 if t["side"] == "BUY" else -1
            moves = [0.0, side * (t["exit"] - t["entry"])]
            for col in ("high", "low"):
                moves += [side * (float(x) - t["entry"]) for x in w[col]]
            out[t["id"]] = dict(best=round(max(moves), 2), worst=round(min(moves), 2), tf=tf, candles=len(w))
        except Exception:
            pass
    return out


def next_trade_watch() -> dict:
    """The "Next trade" panel (watch.py). A problem there never stops the charts or the prices."""
    try:
        import watch
        return watch.build()
    except Exception as e:
        print(f"next-trade panel skipped: {type(e).__name__}: {e}")
        return {}


def saved_news_panel() -> dict:
    """The spike alerts and headlines saved by news_watch.py, carried over when this run rewrites live.json."""
    try:
        import news_watch
        return news_watch.load(OUT)
    except Exception:
        return {}


def main(force: bool = False) -> dict:
    done = skipped = failed = 0
    trades = []
    for b in S.BOTS:
        if b["id"] in ("ALL",):
            continue
        for src in ("demo", "shadow"):
            trades += (S.demo_trades if src == "demo" else S.shadow_trades)(b["id"])
    seen, open_markets = set(), set()
    for t in trades:
        if t["id"] in seen or t["status"] not in ("open", "closed"):
            continue
        seen.add(t["id"])
        if t["status"] == "open" and t["src"] == "demo":
            open_markets.add(t["market"])
    prices = fetch_prices(open_markets)
    seen.clear()
    for t in trades:
        if t["id"] in seen or t["status"] not in ("open", "closed") or t.get("entry") is None:
            continue
        seen.add(t["id"])
        key = (t["extra"] or {}).get("ticket") if t["src"] == "demo" else (t["extra"] or {}).get("signal_id")        # the key server.images_for globs: <key>*.png
        png = OUT / t["bot"] / f"{key}.png"
        if not needs_render(t, png, force):
            skipped += 1
            continue
        try:
            store, tf = SOURCE[raw_strategy(t)]
            d = window(candles(store, tf), utc_naive(t["open"]), utc_naive(t["close"]) if t["src"] == "demo" else None, tf)
            if len(d) < 5:
                raise ValueError("no candles around the trade")
            lp = None
            if t["status"] == "open" and t["market"] in prices:
                p = prices[t["market"]]
                lp = p["bid"] if t["side"] == "BUY" else p["ask"]
            png.parent.mkdir(parents=True, exist_ok=True)
            atomic.write_bytes(png, render(t, d, tf, lp))
            done += 1
        except Exception as e:
            failed += 1
            print(f"chart failed for {t['id']}: {type(e).__name__}: {e}")
    OUT.mkdir(parents=True, exist_ok=True)
    atomic.write_text(OUT / "live.json", json.dumps(dict(updated=datetime.now(timezone.utc).isoformat(timespec="seconds"), prices=merge_prices(OUT / "live.json", prices), candles=live_candles(open_markets), excursions=excursions(trades), watch=next_trade_watch(), news_panel=saved_news_panel())))
    return dict(drawn=done, skipped=skipped, failed=failed, prices=sorted(prices))


def check_missed() -> None:
    """Signals the bots missed while offline (missed.py, read-only toward the bots). Its own process with a time limit: a problem there never stops the charts or the prices."""
    try:
        r = subprocess.run([sys.executable, "-I", str(HERE / "missed.py")], capture_output=True, text=True, timeout=150, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        print("missed signals:", (r.stdout or r.stderr).strip()[-400:])
    except Exception as e:
        print(f"missed-signal check skipped: {type(e).__name__}: {e}")


def record_carry() -> None:
    """MA 15m carry, record only (m15_carry.py), in its own process with a time limit."""
    try:
        r = subprocess.run([sys.executable, "-I", str(HERE / "m15_carry.py")], capture_output=True, text=True, timeout=90, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        print("15m carry (record only):", (r.stdout or r.stderr).strip()[-300:])
    except Exception as e:
        print(f"15m carry skipped: {type(e).__name__}: {e}")


def record_once() -> None:
    """MA 15m / 30m protect-once, record only (once_shadow.py), in its own process with a time limit."""
    try:
        r = subprocess.run([sys.executable, "-I", str(HERE / "once_shadow.py")], capture_output=True, text=True, timeout=90, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        print("protect-once (record only):", (r.stdout or r.stderr).strip()[-300:])
    except Exception as e:
        print(f"protect-once skipped: {type(e).__name__}: {e}")


def record_performance() -> None:
    """Bot performance page (performance.py), in its own process with a time limit."""
    try:
        r = subprocess.run([sys.executable, "-I", str(HERE / "performance.py")], capture_output=True, text=True, timeout=120, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        print("bot performance:", (r.stdout or r.stderr).strip()[-300:])
    except Exception as e:
        print(f"bot performance skipped: {type(e).__name__}: {e}")


def add_broken_levels() -> None:
    """Owner's typed levels: one more when the outermost one breaks (auto_levels.py), in its own process with a time limit."""
    try:
        r = subprocess.run([sys.executable, "-I", str(HERE / "auto_levels.py")], capture_output=True, text=True, timeout=90, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        print("auto levels:", (r.stdout or r.stderr).strip()[-300:])
    except Exception as e:
        print(f"auto levels skipped: {type(e).__name__}: {e}")


def extras() -> None:
    """Highest profit per trade and the missed-signal pictures (extras.py), in its own process with a time limit."""
    try:
        r = subprocess.run([sys.executable, "-I", str(HERE / "extras.py")], capture_output=True, text=True, timeout=70, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        print("extras:", (r.stdout or r.stderr).strip()[-300:])
    except Exception as e:
        print(f"extras skipped: {type(e).__name__}: {e}")


if __name__ == "__main__":
    add_broken_levels()                       # first: the charts below then show the new level
    print(main("--force" in sys.argv))
    check_missed()
    record_carry()
    record_once()
    extras()
    record_performance()
