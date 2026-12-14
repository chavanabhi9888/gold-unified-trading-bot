"""READ-ONLY download of BTCUSD candle history from the Standard terminal into data/btc (new folder; nothing existing is touched). Places no order.
Chunked: every chunk takes mt5.lock only while it talks to the terminal, so the trading ticks and shadow runs are never blocked for more than a moment. Resumable: finished chunks are skipped.
Times are the terminal's server time stored as naive timestamps (same convention as data/gold). The still-forming bar is never stored.
Usage: python download_btcusd.py"""
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(r"C:\GOLD_UNIFIED")
sys.path.insert(0, str(ROOT))
import MetaTrader5 as mt5  # noqa: E402

from gold_unified.guard import load_env_file  # noqa: E402
from gold_unified.lock import FileLock  # noqa: E402

SYM = "BTCUSD"
OUT = ROOT / "data" / "btc"
CH = OUT / "chunks"
CH.mkdir(parents=True, exist_ok=True)
LOG = ROOT / "reports" / "btc" / "download.log"
TFS = {"D1": "Y", "H4": "Y", "H1": "Y", "M15": "Y", "M5": "M", "M1": "M"}          # timeframe -> chunk size (year / month)
FIRST_YEAR = 2013
env = load_env_file(ROOT / ".env")
path = dict(x.split("=", 1) for x in env.get("GOLD_WATCH_TERMINALS", "").split(";") if "=" in x).get("standard_622", "C:/Program Files/XMTrading MT5/terminal64.exe")


def log(msg: str) -> None:
    line = f"{datetime.now():%Y-%m-%d %H:%M:%S} {msg}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def chunks(tf: str):
    now = datetime.now(timezone.utc)
    for y in range(FIRST_YEAR, now.year + 1):
        if TFS[tf] == "Y":
            yield f"{y}", datetime(y, 1, 1, tzinfo=timezone.utc), datetime(y + 1, 1, 1, tzinfo=timezone.utc)
        else:
            for m in range(1, 13):
                a = datetime(y, m, 1, tzinfo=timezone.utc)
                b = datetime(y + (m == 12), 1 if m == 12 else m + 1, 1, tzinfo=timezone.utc)
                if a <= now:
                    yield f"{y}-{m:02d}", a, b


def fetch(tf: str, a: datetime, b: datetime):
    with FileLock(ROOT / "work" / "mt5.lock", wait_s=240, ttl_s=1200):
        if not mt5.initialize(path=path):
            raise RuntimeError(f"initialize failed {mt5.last_error()}")
        try:
            mt5.symbol_select(SYM, True)
            return mt5.copy_rates_range(SYM, getattr(mt5, f"TIMEFRAME_{tf}"), a, b)
        finally:
            mt5.shutdown()


def main() -> None:
    with FileLock(ROOT / "work" / "mt5.lock", wait_s=240, ttl_s=1200):
        if not mt5.initialize(path=path):
            raise SystemExit(f"initialize failed {mt5.last_error()}")
        try:
            i = mt5.symbol_info(SYM)
            spec = {k: getattr(i, k) for k in ("name", "path", "description", "digits", "point", "trade_contract_size", "trade_tick_size", "trade_tick_value", "volume_min", "volume_step", "volume_max",
                                                "trade_mode", "spread", "spread_float", "trade_stops_level", "trade_freeze_level", "swap_mode", "swap_long", "swap_short", "currency_base", "currency_profit")}
            (OUT / "BTCUSD_spec.json").write_text(json.dumps(spec, indent=1, default=str), encoding="utf-8")
        finally:
            mt5.shutdown()
    for tf in TFS:
        empty_run, got_any = 0, False
        for label, a, b in chunks(tf):
            f = CH / f"{tf}_{label}.parquet"
            closing = b > datetime.now(timezone.utc)                       # the chunk that contains "now" is always refreshed
            if f.exists() and not closing:
                got_any = got_any or len(pd.read_parquet(f, columns=["time"])) > 0
                continue
            r = None
            for attempt in range(3):
                try:
                    r = fetch(tf, a, b)
                    break
                except Exception as e:                                      # lock busy or terminal hiccup: wait and retry
                    log(f"{tf} {label}: attempt {attempt + 1} failed: {type(e).__name__}: {e}")
                    time.sleep(20)
            n = 0 if r is None else len(r)
            if n:
                d = pd.DataFrame(r)
                d["time"] = pd.to_datetime(d["time"], unit="s")
                if closing:
                    d = d.iloc[:-1]                                          # forming bar
                d.to_parquet(f)
                got_any, empty_run = True, 0
            else:
                pd.DataFrame(columns=["time"]).to_parquet(f)
                empty_run += 1
            log(f"{tf} {label}: {n} bars")
            time.sleep(0.5)                                                  # yield the terminal to everyone else
            if not got_any and TFS[tf] == "M" and empty_run >= 36:
                log(f"{tf}: no data for 36 months from {FIRST_YEAR}; skipping ahead")
        parts = sorted(CH.glob(f"{tf}_*.parquet"))
        frames = [pd.read_parquet(p) for p in parts]
        frames = [x for x in frames if len(x)]
        if frames:
            d = pd.concat(frames).drop_duplicates("time").sort_values("time").reset_index(drop=True)
            d.to_parquet(OUT / f"BTCUSD_{tf}.parquet")
            log(f"{tf}: merged {len(d)} bars, {d['time'].iloc[0]} .. {d['time'].iloc[-1]}")
    log("DONE")


if __name__ == "__main__":
    main()
