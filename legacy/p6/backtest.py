"""
Backtest the strategy on past XAUUSD data from your MT5 terminal.
Run:  python backtest.py
"""
import pandas as pd

import config
import strategy


def simulate(df, signals, spread):
    """One trade at a time. If SL and TP are both touched in the same candle,
    it is counted as a LOSS (worst case)."""
    h, l = df["high"].to_numpy(), df["low"].to_numpy()
    trades, busy_until = [], -1
    for s in signals:
        i = s["index"]
        if i <= busy_until:
            continue                      # already in a trade
        result, exit_i = None, None
        for k in range(i + 1, len(df)):
            if s["side"] == "BUY":       # buy closes at bid (chart price)
                sl_hit, tp_hit = l[k] <= s["sl"], h[k] >= s["tp"]
            else:                         # sell closes at ask = bid + spread
                sl_hit, tp_hit = h[k] + spread >= s["sl"], l[k] + spread <= s["tp"]
            if sl_hit:
                result, exit_i = "LOSS", k
                break
            if tp_hit:
                result, exit_i = "WIN", k
                break
        if result is None:
            break                         # still open at end of data
        busy_until = exit_i
        r = s["rr"] if result == "WIN" else -1.0
        trades.append({**{k: s[k] for k in ("time", "side", "mode", "tf", "level", "touches", "vol_x", "target_tf", "entry", "sl", "tp", "risk", "rr")},
                       "exit_time": df["time"].iloc[exit_i], "bars_held": exit_i - i, "result": result, "R": r,
                       "pnl_usd_per_oz": round(r * s["risk"], 2)})
    return pd.DataFrame(trades)


def report(trades):
    if trades.empty:
        print("No trades found. Try more BACKTEST_BARS or a wider MAX_SL.")
        return
    wins = (trades["result"] == "WIN").sum()
    losses = len(trades) - wins
    gross_win = trades.loc[trades["R"] > 0, "R"].sum()
    gross_loss = -trades.loc[trades["R"] < 0, "R"].sum()
    streak = max_streak = 0
    for res in trades["result"]:
        streak = streak + 1 if res == "LOSS" else 0
        max_streak = max(max_streak, streak)
    avg_rr = trades["rr"].mean()
    be = 100 / (1 + avg_rr)

    print("=" * 52)
    print(f" Period      : {trades['time'].iloc[0]}  ->  {trades['exit_time'].iloc[-1]}")
    print(f" Trades      : {len(trades)}   (wins {wins} / losses {losses})")
    print(f" Win rate    : {100 * wins / len(trades):.1f} %   (break-even at avg 1:{avg_rr:.2f} = {be:.1f} %)")
    print(f" Total R     : {trades['R'].sum():+.1f} R")
    print(f" Profit factor: {gross_win / gross_loss if gross_loss else float('inf'):.2f}")
    print(f" Max losing streak: {max_streak}")
    print("-" * 52)
    by = trades.groupby(["mode", "tf"]).agg(
        trades=("R", "size"), win_rate=("result", lambda x: round(100 * (x == "WIN").mean(), 1)),
        total_R=("R", "sum"))
    print(by.to_string())
    print("=" * 52)
    print("1 R = the money you risk per trade. E.g. risking $10 per trade, +20R = +$200.")


def main():
    import mt5_data
    symbol = mt5_data.connect()
    spread = mt5_data.get_spread(symbol)
    print(f"Symbol: {symbol}   spread: {spread:.2f}   downloading data...")

    candles = mt5_data.load_candles(symbol, config.BACKTEST_BARS)
    mt5_data.shutdown()

    df = candles[config.ENTRY_TF]
    levels = strategy.build_levels(candles)
    signals = strategy.find_signals(df, levels, spread, candles.get(config.TREND_TF), candles.get(config.HTF_TF))
    trades = simulate(df, signals, spread)
    report(trades)
    if not trades.empty:
        trades.to_csv("backtest_trades.csv", index=False)
        print("All trades saved to backtest_trades.csv")


if __name__ == "__main__":
    main()
