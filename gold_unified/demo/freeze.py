"""Trailing-stop FREEZE switch (owner, 11 Dec 2026: "freeze all bots' trailing stop-loss rules, not removed; apply them again per bot whenever we want").

config/TRAILING_FREEZE.txt lists the bots whose stop-moving rules are paused, one strategy name per line (# starts a comment).
A listed bot keeps its first stop and target exactly as placed: no trailing stop, no profit lock / ladder / half lock, no stop to break-even, no target extension.
Everything else is unchanged (entries, quick exit, time limits, opposite-crossover exit, kill switch, sync).
The rules stay in the code: deleting a name from the file switches that bot's trailing back on at its next check.
The file is not part of any approval, like the kill files: it can only stop stops from moving, never loosen a stop or add risk beyond the first stop.
No file, or an unreadable file: nothing is frozen."""
from pathlib import Path

FREEZE_FILE = Path(__file__).resolve().parents[2] / "config" / "TRAILING_FREEZE.txt"


def frozen_names(path: Path | None = None) -> set[str]:
    try:
        text = Path(path or FREEZE_FILE).read_text(encoding="utf-8-sig")
    except OSError:
        return set()
    return {line.split("#", 1)[0].strip() for line in text.splitlines()} - {""}


def frozen(strategy: str, path: Path | None = None) -> bool:
    """True when this strategy's trailing / stop-moving rules are paused by the owner."""
    return strategy in frozen_names(path)
