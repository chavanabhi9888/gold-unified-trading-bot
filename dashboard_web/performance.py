"""Bot performance (owner's request, 4 Dec 2026). READ-ONLY toward the bots: no order, no ledger write. Run with the trade charts (every 5 minutes);
writes reports/trade_charts/performance.json, which the dashboard joins to the demo orders.

For every demo order, from 1-minute candles of the trading account (starting with the first full candle after the entry):
  first hour        the best price reached in the 60 minutes after the entry with the FIRST stop left where it was (a candle that touches that stop ends the window and does not count),
                    even if the real order was already closed. The target is ignored: this is what was on offer.
  without trailing  the result with the first stop and first target left where they were. Stop and target in one candle counts as the stop. The strategy's own non-trailing exits
                    stay: MA 1m after 60 candles, MA 5m at the opposite crossover, holding-time limits, and the h4b close before the daily break.
No commission, swap or slippage is replayed. A SELL leaves at the Ask (candle price + that candle's spread).

MA 1m orders also get the two trends at entry (owner, 4 Dec 2026), RECORD ONLY: no order is blocked. 15m = EMA 9 against EMA 21 of the last M15 candle closed before the entry;
1h = close of the last closed H1 candle against its EMA 50. True = the order points the same way. The same rules as research/ma_entry_filters (2015-2022: neither was profitable)."""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = ROOT / "reports" / "trade_charts" / "performance.json"
SERVER_TZ = ZoneInfo("Europe/Athens")
HOUR = 60                                                  # minutes
FLATTEN = {"forward_h4b_native", "forward_h4b", "H4B_BTC"}  # these close before the daily break (23:55 server time)
TREND_BOTS, TREND_WARMUP = {"MA_M1"}, 200                  # which orders get the trends; closed candles needed before the entry
SET_UP = "actual-fill protection"                          # the first stop being put on, not a trailing move
BY_HAND = "outside the bot"


def trail_counts(sl_first, tp_first, sl_now, tp_now, mods: list) -> dict:
    """mods: (old stop, new stop, reason) of the accepted changes, oldest first. The ledger keeps only the stop's values; a target is read from the reason when it names one."""
    sl_moves = tp_moves = by_hand = 0
    target = tp_first
    for old, new, reason in mods:
        reason = reason or ""
        if SET_UP in reason:
            continue
        by_hand += BY_HAND in reason
        if old is not None and new is not None and abs(new - old) > 0.005:
            sl_moves += 1
        named = re.search(r"(?:target|TP) (\d+(?:\.\d+)?)", reason)
        if named and target is not None and abs(float(named.group(1)) - target) > 0.005:
            tp_moves += 1
            target = float(named.group(1))
    if tp_now is not None and target is not None and abs(tp_now - target) > 0.02:   # changed without the reason saying so (for example by hand)
        tp_moves += 1
    return dict(sl_moves=sl_moves, tp_moves=tp_moves, by_hand=by_hand)


def first_hour(side: int, entry: float, sl: float, candles: list) -> dict:
    """candles: (minutes after the entry at the candle's open, open, high, low, close, spread in price), only candles that opened after the entry."""
    best, worst, at, stopped = 0.0, 0.0, None, False
    for minutes, _o, high, low, _c, spread in candles:
        if minutes >= HOUR:
            break
        good = high - entry if side > 0 else entry - (low + spread)
        bad = low - entry if side > 0 else entry - (high + spread)
        if sl is not None and side * (entry - sl) + bad <= 0:   # the first stop was touched
            worst, stopped = min(worst, side * (sl - entry)), True
            break
        worst = min(worst, bad)
        if good > best:
            best, at = good, int(minutes) + 1
    return dict(best=best, worst=worst, minutes=at, stopped=stopped)


def no_trail(side: int, entry: float, sl: float, tp: float, candles: list, deadline: float | None = None, forced: tuple | None = None) -> dict | None:
    """None while neither the first stop, the first target nor another exit has been reached. deadline: minutes after the entry; forced: (minutes, price, rule) of an exit that is not trailing."""
    for minutes, opened, high, low, close, spread in candles:
        if forced and minutes >= forced[0]:
            return dict(exit=forced[1], minutes=forced[0], rule=forced[2])
        add = 0.0 if side > 0 else spread
        first = opened + add
        against, for_ = (low, high) if side > 0 else (high + spread, low + spread)
        if sl is not None and side * (against - sl) <= 0:
            return dict(exit=first if side * (first - sl) < 0 else sl, minutes=minutes, rule="first stop")
        if tp is not None and side * (for_ - tp) >= 0:
            return dict(exit=tp, minutes=minutes, rule="first target")
        if deadline is not None and minutes >= deadline - 1:
            return dict(exit=close + add, minutes=minutes + 1, rule="time limit")
    return None


def opposite_cross(side: int, entry_utc: datetime, m5) -> tuple | None:
    """MA 5m's own exit: the close of the first closed M5 candle after the entry with the opposite 20/50 cross -> (minutes after entry, close, rule). m5: DataFrame with utc, close."""
    sys.path.insert(0, str(ROOT))
    from ma_demo import rules
    cross = rules.averages(m5, 20, 50)[2]
    for i in range(len(m5)):
        closed = m5.utc.iat[i] + timedelta(minutes=5)
        if closed > entry_utc + timedelta(minutes=1) and int(cross[i]) == -side:
            return ((closed - entry_utc).total_seconds() / 60, float(m5.close.iat[i]), "opposite crossover")
    return None


def trends(side: int, entry_utc: datetime, m15, h1) -> dict:
    """{trend_15m, trend_1h}: True = with the order, False = against (or flat), None = not enough candles. m15, h1: DataFrames with utc (candle open), close."""
    def closes(d, minutes):
        if d is None:
            return None
        done = d.close[d.utc + timedelta(minutes=minutes) <= entry_utc].astype(float)
        return done if len(done) >= TREND_WARMUP else None

    ema = lambda c, span: float(c.ewm(span=span, adjust=False).mean().iat[-1])
    q, h = closes(m15, 15), closes(h1, 60)
    return dict(trend_15m=None if q is None else bool(side * (ema(q, 9) - ema(q, 21)) > 0),
                trend_1h=None if h is None else bool(side * (float(h.iat[-1]) - ema(h, 50)) > 0))


def calculate(trade: dict, candles: list, forced: tuple | None, now: datetime) -> dict:
    """One order. trade: the dashboard's demo record. candles: as for first_hour."""
    side, ex = (1 if trade["side"] == "BUY" else -1), trade.get("extra") or {}
    entry, sl, tp = trade["entry"], trade.get("sl"), trade.get("tp")
    entry_utc = datetime.fromisoformat(trade["open"]).astimezone(timezone.utc)
    per = (ex.get("usd_per_unit") or (1.0 if trade["market"] == "BTCUSD" else 100.0)) * (trade.get("lots") or 0.01)
    risk = abs(entry - sl) if sl is not None else None
    hold = ex.get("hold_hours")
    deadline = 60 * hold if hold else 60 if trade.get("strategy_raw") == "MA_M1" else None
    if trade.get("strategy_raw") in FLATTEN:
        local = entry_utc.astimezone(SERVER_TZ)
        flat = (local.replace(hour=23, minute=55, second=0, microsecond=0) - local).total_seconds() / 60
        if flat > 0 and (deadline is None or flat < deadline):
            deadline = flat
    out: dict = dict(per=per)
    if candles:
        h = first_hour(side, entry, sl, candles)
        out.update(best_price=round(entry + side * h["best"], 2), best_usd=round(h["best"] * per, 2), best_r=round(h["best"] / risk, 2) if risk else None, best_min=h["minutes"],
                   worst_usd=round(h["worst"] * per, 2), stopped_in_hour=h["stopped"], hour_done=h["stopped"] or now >= entry_utc + timedelta(minutes=HOUR + 1))
        end = no_trail(side, entry, sl, tp, candles, deadline, forced)
        if end:
            move = side * (end["exit"] - entry)
            out.update(nt_status="closed", nt_exit=round(end["exit"], 2), nt_usd=round(move * per, 2), nt_r=round(move / risk, 2) if risk else None, nt_rule=end["rule"])
        else:
            out.update(nt_status="open", nt_exit=None, nt_usd=None, nt_r=None, nt_rule=None)
    return out


def open_best(mt5, symbol: str, trade: dict, entry_utc: datetime, now: datetime, server_label) -> dict | None:
    """Owner, 11 Dec 2026: the highest profit the order reached WHILE IT WAS OPEN (entry to its real close, or to now), from real ticks.
    BUY: best bid above the entry; SELL: best ask below the entry. Never negative (0 = never in profit). None when no tick is readable."""
    end = datetime.fromisoformat(trade["close"]).astimezone(timezone.utc) if trade.get("close") and trade["status"] == "closed" else now
    if (end - entry_utc) > timedelta(hours=12):                   # long trades: 1-minute candles are enough and far lighter than ticks
        rates = mt5.copy_rates_range(symbol, mt5.TIMEFRAME_M1, server_label(entry_utc), server_label(end))
        if rates is None or not len(rates):
            return None
        hi, lo = max(float(r["high"]) for r in rates), min(float(r["low"]) for r in rates)
    else:
        ticks = mt5.copy_ticks_range(symbol, server_label(entry_utc), server_label(end) + timedelta(seconds=1), mt5.COPY_TICKS_ALL)
        if ticks is None or not len(ticks):
            return None
        bids, asks = [float(x) for x in ticks["bid"] if x > 0], [float(x) for x in ticks["ask"] if x > 0]
        if not bids or not asks:
            return None
        hi, lo = max(bids), min(asks)
    side = 1 if trade["side"] == "BUY" else -1
    move = max(0.0, (hi - trade["entry"]) if side > 0 else (trade["entry"] - lo))
    return dict(move=move, done=trade["status"] == "closed")


def finished(trade: dict, calc: dict) -> bool:
    return trade["status"] == "closed" and bool(calc.get("hour_done")) and calc.get("nt_status") == "closed"


def load() -> dict:
    try:
        return json.loads(OUT.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"updated": None, "orders": {}}


def main() -> dict:
    sys.path[:0] = [str(ROOT), str(HERE)]
    import MetaTrader5 as mt5
    import pandas as pd
    import server as S
    from extras import DEMO_SYMBOL, DEMO_TERMINAL
    from gold_unified import atomic
    from gold_unified.lock import FileLock

    saved = load()
    orders = saved.get("orders", {})
    def wanted(t: dict) -> bool:                                  # not finished yet, or an MA 1m order whose trends are not recorded yet, or no "highest while open" yet
        old = orders.get(t["id"]) or {}
        return not old.get("final") or (t.get("strategy_raw") in TREND_BOTS and "trend_15m" not in old) or not old.get("open_best_done")

    todo = [t for t in S.demo_trades("ALL") + S.demo_trades("CRYPTO") if t.get("entry") is not None and t.get("open") and t["market"] in DEMO_SYMBOL and wanted(t)]
    now = datetime.now(timezone.utc)

    def server_label(t: datetime) -> datetime:                    # the broker's wall clock labelled UTC: how the MT5 range functions want it
        return t.astimezone(SERVER_TZ).replace(tzinfo=timezone.utc)

    def frame(rates) -> "pd.DataFrame":
        d = pd.DataFrame(rates)
        d["utc"] = pd.to_datetime(d["time"], unit="s").dt.tz_localize(SERVER_TZ, ambiguous="NaT", nonexistent="NaT").dt.tz_convert("UTC")
        return d.dropna(subset=["utc"]).reset_index(drop=True)

    done = 0
    with FileLock(ROOT / "work" / "mt5.lock", wait_s=30, ttl_s=200):
        if not mt5.initialize(path=DEMO_TERMINAL, timeout=15000):
            raise RuntimeError(f"demo terminal not reachable: {mt5.last_error()}")
        try:
            points, m5, higher = {}, {}, {}
            for t in todo:
                symbol = DEMO_SYMBOL[t["market"]]
                if symbol not in points:
                    mt5.symbol_select(symbol, True)
                    info = mt5.symbol_info(symbol)
                    points[symbol] = info.point if info else 0.01
                entry_utc = datetime.fromisoformat(t["open"]).astimezone(timezone.utc)
                old = orders.get(t["id"]) or {}
                if old.get("final") and not (t.get("strategy_raw") in TREND_BOTS and "trend_15m" not in old):     # only the "highest while open" is missing: the light way
                    ob = open_best(mt5, symbol, t, entry_utc, now, server_label)
                    if ob is not None:
                        per, risk = old.get("per") or 1.0, abs(t["entry"] - t["sl"]) if t.get("sl") is not None else None
                        old.update(open_best_usd=round(ob["move"] * per, 2), open_best_r=round(ob["move"] / risk, 2) if risk else None, open_best_done=ob["done"])
                        orders[t["id"]] = old
                        done += 1
                    continue
                end = min(now, entry_utc + timedelta(days=45))
                rates = mt5.copy_rates_range(symbol, mt5.TIMEFRAME_M1, server_label(entry_utc), server_label(end) + timedelta(minutes=1))
                candles = []
                if rates is not None and len(rates):
                    d = frame(rates)
                    d = d[(d.utc > entry_utc) & (d.utc + pd.Timedelta(minutes=1) <= now)]          # full, closed candles after the entry
                    candles = [((u - entry_utc).total_seconds() / 60, o, h, lo, c, s * points[symbol]) for u, o, h, lo, c, s in zip(d.utc, d.open, d.high, d.low, d.close, d.spread)]
                if not candles:
                    continue
                side = 1 if t["side"] == "BUY" else -1
                forced = None
                if t.get("strategy_raw") == "MA_M5":
                    if symbol not in m5:
                        r5 = mt5.copy_rates_from_pos(symbol, mt5.TIMEFRAME_M5, 1, 5000)           # noqa: bar-limit (warm-up of the averages)
                        m5[symbol] = frame(r5) if r5 is not None and len(r5) else None
                    if m5[symbol] is not None:
                        forced = opposite_cross(side, entry_utc, m5[symbol])
                        if forced and side < 0:                                                     # a SELL closes at the Ask
                            forced = (forced[0], forced[1] + candles[0][5], forced[2])
                calc = calculate(t, candles, forced, now)
                calc["final"] = finished(t, calc)
                ob = open_best(mt5, symbol, t, entry_utc, now, server_label)
                if ob is not None:
                    risk = abs(t["entry"] - t["sl"]) if t.get("sl") is not None else None
                    calc.update(open_best_usd=round(ob["move"] * calc["per"], 2), open_best_r=round(ob["move"] / risk, 2) if risk else None, open_best_done=ob["done"])
                if t.get("strategy_raw") in TREND_BOTS:
                    if symbol not in higher:
                        got = [mt5.copy_rates_from_pos(symbol, tf, 0, 5000) for tf in (mt5.TIMEFRAME_M15, mt5.TIMEFRAME_H1)]   # noqa: bar-limit (warm-up of the averages)
                        higher[symbol] = [frame(r) if r is not None and len(r) else None for r in got]
                    calc.update(trends(side, entry_utc, *higher[symbol]))
                orders[t["id"]] = calc
                done += 1
        finally:
            mt5.shutdown()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    atomic.write_text(OUT, json.dumps(dict(updated=now.isoformat(timespec="seconds"), orders=orders)))
    return dict(calculated=done, kept=len(orders))


if __name__ == "__main__":
    print(main())
