# MA scalp 1m (MA_S1): quick exit on or off, on real ticks (owner, 11 Dec 2026). Written BEFORE any result. Research only, nothing live changes.

Owner: "yes run the test for scalp bot" (same question as research/ma1_exit_4way, where MA 1m without the quick exit lost less).

## Trades
- The same entries as research/ma1_exit_4way: every EMA 9/21 crossover of reports/ma_any_of_three/ticks.csv passing the live
  15m ADX >= 25 rule (column A; MA_S1 uses the same entry and the same ADX rule since 11 Dec), inside the saved real ticks
  (work/ma_m5_3m_ticks_2026-09..12.parquet, XM GOLD.i#). Each trade judged on its own. 0.01 lot.
- Entry at the first tick at/after t0 (BUY ask, SELL bid); exits at the real bid (BUY) / ask (SELL).
- Halves: DEV 1 Sep - 10 Oct 2026, OOS 11 Oct - 29 Nov 2026.

## Versions (live scalp rules, profit lock frozen since 11 Dec: stop -2.50 and target +4.00 from the fill, closed after 60 minutes)
- A (live now): + quick exit: closed at 42 s if the best so far is under +1.00.
- B (owner's question): no quick exit; everything else the same.

## Pass rule (fixed now)
B beats A only if B's total $ is higher than A's in DEV AND in OOS.
Also reported: trades, win %, $ per trade, max drawdown, and how trades ended.
