"""Open-risk caps for the shadow book (pre-declared, rule-based, not fitted to any result). The project trades gold (XAUUSD) only, so there is a single correlation group."""
from __future__ import annotations

GROUP_OPEN_RISK_CAP_PCT = 1.5     # of equity, sum of initial risk of open positions in one group
TOTAL_OPEN_RISK_CAP_PCT = 5.0     # of equity, all groups
MAX_OPEN_POSITIONS = 12
MAX_POSITIONS_PER_MARKET = 1
# DEMO PHASE (owner's decision 2026-11-26): the caps below are still computed but do NOT block any shadow signal, so every strategy can be tested at the same time. Set True before live trading.
ENFORCE_CAPS = False


def group_of(name: str = "GOLD", broker_class: str = "") -> str:
    """Gold is the only instrument: every position belongs to the METALS group."""
    return "METALS"


def check_open_risk(open_positions: list[dict], new: dict, equity_risk_pct: dict | None = None, enforce: bool | None = None) -> tuple[bool, str]:
    """open_positions/new: {market, group, risk_pct}. Returns (allowed, reason). Pure function, unit-tested.
    enforce=None uses ENFORCE_CAPS; when caps are not enforced the answer is always allowed (the reason names what would have blocked)."""
    ok, why = _caps(open_positions, new)
    if ok or (ENFORCE_CAPS if enforce is None else enforce):
        return ok, why
    return True, f"caps not enforced (demo phase); would have blocked: {why}"


def _caps(open_positions: list[dict], new: dict) -> tuple[bool, str]:
    if len(open_positions) >= MAX_OPEN_POSITIONS:
        return False, f"max open positions ({MAX_OPEN_POSITIONS}) reached"
    if any(p["market"] == new["market"] for p in open_positions):
        return False, "already one position in this market"
    g = sum(p["risk_pct"] for p in open_positions if p["group"] == new["group"]) + new["risk_pct"]
    if g > GROUP_OPEN_RISK_CAP_PCT + 1e-9:
        return False, f"group {new['group']} open risk {g:.2f}% would exceed cap {GROUP_OPEN_RISK_CAP_PCT}%"
    t = sum(p["risk_pct"] for p in open_positions) + new["risk_pct"]
    if t > TOTAL_OPEN_RISK_CAP_PCT + 1e-9:
        return False, f"total open risk {t:.2f}% would exceed cap {TOTAL_OPEN_RISK_CAP_PCT}%"
    return True, "ok"
