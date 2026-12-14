"""Protected files (frozen strategies, vendored legacy copies, adapters, every earlier research experiment and report, the old frozen bots read by the parity tests, the demo engine and shadow engine)
must be byte-identical to the snapshot retaken after the gold-only removal of 2026-11-26 (docs/PROTECTED_SNAPSHOT_20261126.json). The demo configuration is excluded here: its own SHA-256 approval gate protects it.
A deliberate change to a protected file means retaking the snapshot in the same commit and saying so in the report."""
import hashlib
import json
from pathlib import Path

ROOT = Path(r"C:\GOLD_UNIFIED")
SNAPSHOT = ROOT / "docs" / "PROTECTED_SNAPSHOT_20261126.json"


def test_protected_files_match_the_snapshot_exactly():
    snap = json.loads(SNAPSHOT.read_text())
    changed, missing = [], []
    for k, v in snap.items():
        p = Path(k)
        if not p.exists():
            missing.append(k)
        elif hashlib.sha256(p.read_bytes()).hexdigest() != v:
            changed.append(k)
    assert missing == [] and changed == [], f"missing: {missing}; changed: {changed}"


def test_vendored_frozen_copies_have_manifests_and_the_old_frozen_sources_are_unchanged():
    for name in ("p6", "s4", "h4pb", "h4b"):
        man = json.loads((ROOT / "legacy" / name / "MANIFEST.json").read_text())["files"]
        assert man and all(hashlib.sha256((ROOT / "legacy" / name / rel).read_bytes()).hexdigest() == h for rel, h in man.items())
