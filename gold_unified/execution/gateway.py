"""Execution gateway (demo only). The ONLY place that may call order_send in this project.

Order of checks before any order: registry tier must be B -> demo + expected-account guard -> signal not seen before (idempotent id)
-> order claimed in the ledger BEFORE sending -> send -> record the result. A claimed-but-unconfirmed order is reconciled by `recover`
after a restart by looking for a position with the strategy's magic number and signal id in the comment (never by re-sending).
"""
from __future__ import annotations

from datetime import datetime, timezone

from ..guard import require_demo_account
from ..registry import REGISTRY, tier_of
from ..store import Ledger


class OrderRefused(Exception):
    pass


def place_market_order(mt5, ledger: Ledger, bot_id: str, strategy: str, sig: dict, env: dict | None = None, notify=lambda t: None) -> dict:
    """sig needs: signal_id, symbol, direction (+1/-1), lots, stop, comment. Raises OrderRefused with the reason; never sends twice."""
    if tier_of(strategy) != "B":
        ledger.set_status(sig["signal_id"], "shadow", f"strategy tier is {tier_of(strategy)}: no orders")
        raise OrderRefused(f"{strategy} is tier {tier_of(strategy)}; only tier B may trade")
    require_demo_account(mt5, bot_id, env, notify, where="before order")
    acct = str(mt5.account_info().login)[-3:]
    magic = REGISTRY[strategy].magic
    if not ledger.claim_order(sig["signal_id"], f"{magic}:{sig['signal_id']}", datetime.now(timezone.utc).isoformat(), acct, magic):
        raise OrderRefused("duplicate signal: an order was already claimed for this signal id")
    tick = mt5.symbol_info_tick(sig["symbol"])
    price = tick.ask if sig["direction"] > 0 else tick.bid
    req = dict(action=mt5.TRADE_ACTION_DEAL, symbol=sig["symbol"], volume=sig["lots"],
               type=mt5.ORDER_TYPE_BUY if sig["direction"] > 0 else mt5.ORDER_TYPE_SELL, price=price, sl=sig["stop"], deviation=20,
               magic=magic, comment=sig["signal_id"][:24], type_time=mt5.ORDER_TIME_GTC, type_filling=mt5.ORDER_FILLING_IOC)
    res = mt5.order_send(req)
    ok = res is not None and res.retcode == mt5.TRADE_RETCODE_DONE
    ledger.finish_order(sig["signal_id"], getattr(res, "order", None) if res else None, getattr(res, "retcode", -1) if res else -1, "filled" if ok else "rejected")
    ledger.set_status(sig["signal_id"], "filled" if ok else "rejected", "" if ok else f"retcode {getattr(res, 'retcode', None)}")
    return dict(ok=ok, retcode=getattr(res, "retcode", None))


def recover(mt5, ledger: Ledger) -> dict:
    """After a restart: reconcile 'claimed' orders with live positions (matched by magic + signal id in the comment). Never re-sends."""
    out = {"confirmed": 0, "unconfirmed": 0}
    for o in ledger.orders_in_state("claimed"):
        found = [p for p in (mt5.positions_get() or []) if p.magic == o["magic"] and p.comment.startswith(o["signal_id"][:24])]
        if found:
            ledger.finish_order(o["signal_id"], found[0].ticket, mt5.TRADE_RETCODE_DONE, "filled")
            ledger.set_status(o["signal_id"], "filled", "recovered after restart")
            out["confirmed"] += 1
        else:
            ledger.finish_order(o["signal_id"], None, -1, "unconfirmed")
            ledger.set_status(o["signal_id"], "unconfirmed", "no matching position after restart: needs manual check, NOT re-sent")
            out["unconfirmed"] += 1
    return out
