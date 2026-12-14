"""Atomic file writes for files that other processes read while they are being rewritten (candle stores, heartbeats, live prices, status files).
Write to a temporary file in the same folder, then os.replace: a reader sees either the old complete file or the new complete file, never a half-written one, and a crash or a killed task
leaves the old file intact instead of a truncated one. On Windows os.replace can fail for a moment while a reader has the target open, so it is retried briefly."""
from __future__ import annotations

import os
import time
from pathlib import Path


def _replace(tmp: Path, path: Path, retries: int = 40, delay: float = 0.1) -> None:
    for i in range(retries):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if i == retries - 1:
                tmp.unlink(missing_ok=True)
                raise
            time.sleep(delay)


def _tmp(path: Path) -> Path:
    return path.with_name(f".{path.name}.{os.getpid()}.tmp")


def write_bytes(path, data: bytes) -> None:
    path = Path(path)
    tmp = _tmp(path)
    try:
        tmp.write_bytes(data)
        _replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def write_text(path, text: str, encoding: str = "utf-8") -> None:
    write_bytes(path, text.encode(encoding))


def to_parquet(df, path, **kw) -> None:
    path = Path(path)
    tmp = _tmp(path)
    try:
        df.to_parquet(tmp, **kw)
        _replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def read_parquet(path, retries: int = 30, delay: float = 0.1, **kw):
    """pd.read_parquet that survives the instant in which a writer swaps the file (Windows can briefly refuse to open it): transient OSError / ArrowInvalid are retried, a persistent one is raised."""
    import pandas as pd
    for i in range(retries):
        try:
            return pd.read_parquet(path, **kw)
        except Exception as e:
            transient = isinstance(e, OSError) or type(e).__name__ in ("ArrowInvalid", "ArrowIOError")
            if not transient or i == retries - 1:
                raise
            time.sleep(delay)
