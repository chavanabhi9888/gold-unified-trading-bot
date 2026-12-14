"""Frozen-plan hashing: a plan file is hashed (SHA-256, LF-normalised) and the hash is stored beside it.
Any later change to the plan changes the hash, so edits after seeing results are detectable."""
from __future__ import annotations

import hashlib
from pathlib import Path


def plan_hash(path: str | Path) -> str:
    text = Path(path).read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(text).hexdigest()


def freeze(path: str | Path) -> str:
    p = Path(path)
    h = plan_hash(p)
    p.with_suffix(p.suffix + ".sha256").write_text(f"{h}  {p.name}\n", encoding="utf-8")
    return h


def verify(path: str | Path) -> bool:
    p = Path(path)
    f = p.with_suffix(p.suffix + ".sha256")
    if not f.exists():
        return False
    return f.read_text(encoding="utf-8").split()[0] == plan_hash(p)
