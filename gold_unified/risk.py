"""Position sizing: lot rounded DOWN to the broker step, real risk recomputed, refuse when the minimum lot already exceeds the cap."""
from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Sizing:
    lots: float
    risk_usd: float          # real risk of the rounded lot
    reason: str              # "" when accepted, else why refused


def size_lots(equity: float, risk_pct: float, risk_per_lot_usd: float, vmin: float, vstep: float, vmax: float) -> Sizing:
    if equity <= 0 or risk_per_lot_usd <= 0:
        return Sizing(0.0, 0.0, "invalid equity or stop distance")
    cap = equity * risk_pct / 100.0
    steps = math.floor(cap / risk_per_lot_usd / vstep + 1e-9)
    lots = steps * vstep
    decimals = max(0, -int(math.floor(math.log10(vstep)))) + 1 if vstep < 1 else 0
    lots = round(min(lots, vmax), decimals)
    if lots < vmin - 1e-12:
        need = vmin * risk_per_lot_usd
        return Sizing(0.0, 0.0, f"not tradable on this account: minimum lot risks ${need:.2f} > cap ${cap:.2f}")
    return Sizing(lots, lots * risk_per_lot_usd, "")
