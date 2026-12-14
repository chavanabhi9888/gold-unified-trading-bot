"""P6 / P9b signals with ONE computation shared by the demo tick and the shadow hourly run.

Before: both took work/p6.lock with wait 0, so whoever came second failed (the shadow run logged SKIP and did no work; the demo collection raised and the bar was still marked processed).
Now: the second caller waits for the lock holder and, when the holder computed the same gold-store content, reuses its result (no second multi-minute replay). If the content differs it computes itself.
If the lock cannot be obtained within wait_s the call RAISES LockBusy: it never returns an empty answer, so work can never be skipped silently.
The frozen strategy is untouched; this only decides who runs the frozen adapter and when."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import pandas as pd

from .lock import FileLock, LockBusy

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "work" / "p6_result.json"
STORE = ROOT / "data" / "gold" / "M15.parquet"
MAX_CACHE_AGE_S = 3600.0


def _read_store(path: Path, tries: int = 15, pause_s: float = 2.0) -> pd.DataFrame:
    """The store is rewritten by the data-update steps (under mt5.lock); a read during the rewrite sees a torn file. Retry briefly instead of failing the whole step."""
    for i in range(tries):
        try:
            return pd.read_parquet(path)
        except (OSError, ValueError):                   # pyarrow ArrowInvalid is a ValueError
            if i == tries - 1:
                raise
            time.sleep(pause_s)


def store_key(store: Path | None = None) -> str:
    """Content fingerprint of the M15 gold store the P6 adapter reads (row count + last two bar times + last close)."""
    d = _read_store(store or STORE)
    t = d["time"].iloc[-2:].astype(str).tolist()
    last_close = float(d["close"].iloc[-1]) if "close" in d.columns else 0.0
    return f"{len(d)}|{'|'.join(t)}|{last_close}"


def _read_cache(key: str, cache: Path) -> dict | None:
    try:
        c = json.loads(cache.read_text(encoding="utf-8"))
        if c.get("key") == key and time.time() - float(c.get("written", 0)) <= MAX_CACHE_AGE_S:
            return c["result"]
    except (OSError, ValueError, KeyError):
        pass
    return None


def _write_cache(key: str, result: dict, cache: Path) -> None:
    tmp = cache.with_suffix(".tmp")
    tmp.write_text(json.dumps({"key": key, "written": time.time(), "result": result}, default=str), encoding="utf-8")
    os.replace(tmp, cache)


def p6_result(compute, wait_s: float = 900.0, lock_path: Path | None = None, cache_path: Path | None = None, store: Path | None = None,
              ttl_s: float = 3 * 3600, poll_s: float = 2.0) -> tuple[dict, str]:
    """Return (adapter result, 'computed' | 'shared'). compute() runs the frozen P6 adapter and returns its result dict.
    Raises LockBusy if the lock holder does not finish within wait_s."""
    lock_path = lock_path or ROOT / "work" / "p6.lock"
    cache = cache_path or CACHE
    deadline = time.time() + wait_s
    while True:
        key = store_key(store)
        hit = _read_cache(key, cache)
        if hit is not None:
            return hit, "shared"
        try:
            with FileLock(lock_path, wait_s=0, ttl_s=ttl_s):
                key = store_key(store)
                hit = _read_cache(key, cache)               # the previous holder may have just computed this very content
                if hit is not None:
                    return hit, "shared"
                res = compute()
                _write_cache(key, res, cache)
                return res, "computed"
        except LockBusy:
            if time.time() >= deadline:
                raise
            time.sleep(poll_s)
