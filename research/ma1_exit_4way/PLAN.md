# MA 1m: four exits on real ticks (owner, 11 Dec 2026). Written BEFORE any result. Research only, nothing live changes.

Owner's idea: drop the quick exit, close at 60 minutes. Today's 9 quick-exit trades replayed: quick exit -5.39, 60-min close -12.22,
but 6 of 9 trades were +6 or more at some point. One day is too few, so this test.

## Trades
- Every MA_M1 entry of reports/ma_any_of_three/ticks.csv that passes today's live ADX rule (column A = 15m ADX >= 25),
  with an entry time t0 inside the saved real ticks (work/ma_m5_3m_ticks_2026-09..12.parquet, XM Global GOLD.i#, from 1 Sep 2026).
- Entry at the first tick at or after t0: BUY at the ask, SELL at the bid. Exit prices: BUY at the bid, SELL at the ask (real spread).
- Every trade judged on its own (as in research/ma_tick_test). 0.01 lot ($1 per $1).
- Halves: DEV = 1 Sep - 10 Oct 2026, OOS = 11 Oct - 29 Nov 2026 (the same split as ticks.csv).

## Exits (all: initial stop -6.00 from the entry; anything open after 60 minutes is closed at that tick)
- A  (live now): quick exit (closed at 90 s if the best so far is under +1.00); nothing else (profit ladder frozen since 11 Dec).
- B  (owner): no quick exit; stop -6; closed at 60 minutes.
- C  : B + profit ladder: best +3 / +5 / +7 / +10 -> stop at least +0.3 / +1.5 / +3.5 / +6.0; above +10 the stop is at least 60% of the best. Never moves back.
- D  : B + take profit at +5.00.
- Reference only (not judged): A2 = the bot before the freeze (quick exit + ladder + the +5 lock and EMA/trend exit step), research/ma_tick_test sim().

## Pass rule (fixed now)
A version beats A only if its total $ is higher than A's in DEV AND in OOS. If more than one beats A, the one with the higher total over both halves is preferred.
Also reported: trades, win %, $ per trade, worst trade, max drawdown (trades in time order), and how trades ended.
