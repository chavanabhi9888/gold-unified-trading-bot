"""Logging with secret redaction."""
from __future__ import annotations

import logging
import os
import re
from logging.handlers import RotatingFileHandler
from pathlib import Path


class RedactFilter(logging.Filter):
    """Strip secrets (bot token, passwords) from any log record."""

    def __init__(self):
        super().__init__()
        self._pat = re.compile(r"bot\d+:[A-Za-z0-9_-]{20,}")

    def _secrets(self):
        return [v for k in ("TELEGRAM_BOT_TOKEN", "MT5_PASSWORD") if (v := os.getenv(k))]

    def filter(self, record: logging.LogRecord) -> bool:
        msg = record.getMessage()
        for s in self._secrets():
            msg = msg.replace(s, "***")
        msg = self._pat.sub("bot***", msg)
        record.msg, record.args = msg, ()
        return True


def setup_logging(log_dir: Path | None = None, level: int = logging.INFO) -> None:
    root = logging.getLogger()
    if getattr(root, "_xau_configured", False):
        return
    root.setLevel(level)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    flt = RedactFilter()
    sh = logging.StreamHandler()
    sh.setFormatter(fmt)
    sh.addFilter(flt)
    root.addHandler(sh)
    if log_dir:
        log_dir.mkdir(parents=True, exist_ok=True)
        fh = RotatingFileHandler(log_dir / "xauusd.log", maxBytes=5_000_000, backupCount=5, encoding="utf-8")
        fh.setFormatter(fmt)
        fh.addFilter(flt)
        root.addHandler(fh)
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    root._xau_configured = True  # type: ignore[attr-defined]
