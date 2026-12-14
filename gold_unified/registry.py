"""Strategy registry: tier, version, magic number. Only Tier B strategies may ever reach the execution gateway."""
from __future__ import annotations

from dataclasses import dataclass

TIERS = {"B": "demo-trade", "C": "shadow only (no orders)", "X": "excluded"}


@dataclass(frozen=True)
class StrategyEntry:
    strategy: str
    version: str
    tier: str
    magic: int
    note: str = ""


# Tiers as of 2026-11-24 (owner decisions recorded in docs/PROJECT_REVIEW.md). Gold (XAUUSD) is the only instrument.
REGISTRY = {
    "P6": StrategyEntry("P6", "legacy", "C", 26110102, "in-sample positive; negative 2014-2018-06"),
    "P9b": StrategyEntry("P9b", "legacy", "C", 26110103, "in-sample positive; zero 2014-2018-06"),
    "S4": StrategyEntry("S4", "v1.0", "C", 26110104, "H4 Donchian N=80; OOS +0.233R p~0.10; long-biased"),
    "S4N": StrategyEntry("S4N", "v1.1.0-news", "C", 26110105, "S4 with news gate; inconclusive"),
    "forward_h4b": StrategyEntry("forward_h4b", "legacy", "C", 26110106, "session ORB; dev +0.045R / lockbox +0.058R; not significant"),
    "forward_h4b_native": StrategyEntry("forward_h4b_native", "H4b-native", "C", 26110108, "native port of forward_h4b (vendored frozen code); same rules, own demo execution; not significant"),
    "forward_h4pb_native": StrategyEntry("forward_h4pb_native", "H4PB-native", "C", 26110109, "native port of forward_h4pb (vendored frozen code); pipeline-test hypothesis; entries show no edge over random in the MFE/MAE analysis"),
    "forward_h4pb": StrategyEntry("forward_h4pb", "legacy", "C", 26110107, "H4 EMA20/50 pullback with D1 trend, RR 3, 30-bar time stop; in-sample +0.061R n=400, not significant; pipeline test"),
}


def tier_of(strategy: str) -> str:
    e = REGISTRY.get(strategy)
    return e.tier if e else "X"


def magic_of(strategy: str) -> int:
    return REGISTRY[strategy].magic
