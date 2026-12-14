"""BTC demo kill switch: the manual kill file, the tripped state, and an automatic stop on the BTC demo's OWN losses.
The shared demo engine measures the drawdown on the whole account's equity, which also moves with the gold demo: a gold loss could trip (and flatten) the BTC positions. Here the loss is the BTC ledger's
closed P&L plus the open BTC positions' P&L, as a percentage of the account balance seen at the BTC ledger's first tick, against the configured `kill_on_drawdown_pct`. The kill file, the tripped
state and the flattening reuse the engine's own functions."""
from __future__ import annotations


def btc_loss_pct(mt5, cfg, led) -> float | None:
    """Percent change of the BTC demo's own result against the starting balance (negative = loss); None until the starting balance is known."""
    from gold_unified.demo import executor as ex
    start = led.get_state("start_balance")
    if not start:
        return None
    closed = sum(float(t["net_pnl"] or 0.0) for t in led.closed_trades())
    open_pl = sum(float(p.profit) + float(getattr(p, "swap", 0.0) or 0.0) for p in ex._positions(mt5, cfg))
    return 100.0 * (closed + open_pl) / float(start)


def enforce_kill(mt5, cfg, led) -> dict:
    """Same contract as gold_unified.demo.executor.enforce_kill ({killed, reason, flattened}), with the BTC-only loss rule."""
    from gold_unified.demo import executor as ex
    from gold_unified.demo.safety import kill_status, trip_kill
    a = mt5.account_info()
    if led.get_state("start_balance") is None and a is not None:
        led.set_state("start_balance", a.balance)
    pct = btc_loss_pct(mt5, cfg, led)
    if pct is not None and pct <= -cfg.risk["kill_on_drawdown_pct"] and not led.get_state("kill"):
        trip_kill(led, f"BTC demo loss {pct:.1f}% of the starting balance reached the limit -{cfg.risk['kill_on_drawdown_pct']}%")
    killed, why = kill_status(cfg, led)
    closed = ex.flatten_all(mt5, cfg, led, f"emergency kill switch: {why}") if killed else 0
    return {"killed": killed, "reason": why, "flattened": closed}
