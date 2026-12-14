"""Closes ONE open demo-bot trade at the market, at the owner's click in the dashboard (owner's request, 4 Dec 2026). Run by actions.py in its own process.

It only closes (never opens, never changes a stop or target), only a trade that is OPEN in a demo bot's own ledger, only a position carrying that bot's magic number, and only on the verified DEMO
account of that bot's configuration. The close is recorded as exit type "manual".
  python close_trade.py <demo|gb4_demo|ma_demo|btc_demo> <ticket>        -> one line of JSON: {"ok": bool, "message": str}"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
BOOKS = {"demo": "demo_execution.toml", "gb4_demo": "gb4_demo_execution.toml", "ma_demo": "ma_demo_execution.toml", "btc_demo": "btc_demo_execution.toml"}


def close(book: str, ticket: int, mt5, cfg, led) -> dict:
    """The checks and the close, with a connected terminal."""
    from gold_unified.demo import executor as ex
    trade = next((t for t in led.open_trades() if int(t["ticket"]) == ticket), None)
    if trade is None:
        return dict(ok=False, message="This trade is not open in the bot's records (it may have closed already).")
    pos = (mt5.positions_get(ticket=ticket) or [None])[0]
    if pos is None:
        ex.sync_trades(mt5, cfg, led)
        return dict(ok=False, message="The broker has no open position with this number: it has already closed.")
    if pos.magic not in {s.magic for s in cfg.strategies.values()}:
        return dict(ok=False, message="This position does not belong to this bot. Nothing was done.")
    done = ex.close_position(mt5, cfg, led, pos, "closed manually from the dashboard", exit_type="manual")     # refuses any account that is not the verified demo account
    ex.sync_trades(mt5, cfg, led)
    return dict(ok=bool(done), message=f"{trade['strategy']} trade {ticket} closed at the market." if done else "The broker refused the close. Check MT5 and close it there if needed.")


def main(book: str, ticket: int) -> dict:
    if book not in BOOKS:
        return dict(ok=False, message="Unknown bot.")
    import MetaTrader5 as mt5
    from gold_unified.demo.config import load_config
    from gold_unified.demo.ledger import DemoLedger
    from gold_unified.lock import FileLock, LockBusy
    cfg = load_config(ROOT / "config" / BOOKS[book])
    led = DemoLedger(ROOT / "data" / f"{book}_ledger.db")
    try:
        with FileLock(ROOT / "work" / "mt5.lock", wait_s=60, ttl_s=120):
            if not mt5.initialize(path=cfg.terminal_path, timeout=20000):
                return dict(ok=False, message=f"MT5 is not reachable: {mt5.last_error()}. Close the trade in MT5.")
            try:
                out = close(book, ticket, mt5, cfg, led)
            finally:
                mt5.shutdown()
    except LockBusy:
        return dict(ok=False, message="A bot is using MT5 right now. Try again in a minute, or close the trade in MT5.")
    led.log("INFO" if out["ok"] else "WARN", "dashboard_close", f"ticket {ticket}: {out['message']}")
    return out


if __name__ == "__main__":
    try:
        result = main(sys.argv[1], int(sys.argv[2]))
    except Exception as e:
        result = dict(ok=False, message=f"{type(e).__name__}: {str(e)[:160]}. Check MT5.")
    print(json.dumps(result))
