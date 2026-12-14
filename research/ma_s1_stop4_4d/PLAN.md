# MA 1m scalp (MA_S1): stop 4.00 and no trailing stop, last 4 days (written BEFORE any result)

Owner request 11 Dec 2026: "make stoploss 4 dollar and remove trailing sl, backtest on 4 days". Owner exception to the scalping stop, this test only.
READ-ONLY replay on real MT5 ticks, trades filled 7-10 Dec 2026 (IST days). Same entry rules as live (EMA 9/21 cross, trend + pattern check, quiet check, one side at a time, 40 a day), fill 10 s after the candle close, slippage 0.12 and 0.30 on stop-outs, 60-minute limit.
Cases (only the exit changes):
- NOW: live exits (stop 2.50, target 4.00, quick exit 42 s if never +1, no stop move for 8 min unless +3, then profit lock / trend lock).
- ASKED: stop 4.00, target 4.00, no stop moving at all, quick exit kept (it is a time exit, not a trailing stop).
- ASKED, no quick exit: stop 4.00, target 4.00, nothing else (only stop, target or 60-minute limit).
Report: trades, win %, avg $, total $, each day, worst day, max drawdown, how trades ended. Check: NOW replay vs the real ledger (-47.04 over 83 trades).
Verdict rule: an ASKED case is BETTER only if its total beats NOW at BOTH slippages and its worst day is not worse by more than $10. 4 days is a very small sample: even BETTER is weak evidence. No number is changed after the result.
