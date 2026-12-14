# Older-data check for the wide-stop scalp ideas (written BEFORE any result)

Owner request 7 Dec 2026. Read-only. Data: real broker ticks (bid/ask), M1 candles from 26 Aug 2026. Last-10-days period (27 Nov - 7 Dec) is already seen and is NOT used here.

Periods: DEV 27 Aug - 10 Oct 2026, OOS 11 Oct - 26 Nov 2026 (same split as the earlier early-exit study).

Rules tested (fixed now, no trail, no later additions): same replay as tune.py (EMA 9/21 cross on closed M1, fill 10 s after close at ask/bid, one side at a time, 40 trades/day, 60 candles, slip 0.12).
- A: stop 6, target 12
- B: stop 6, target 12, only 08-20 server hours
- C: stop 6, target 12, only M1 range-average(14) >= 1.88 (threshold came from the 10-day data; sensitivity 1.5 and 2.5 also reported)
- D: stop 4, target 8, only 08-20 server hours
- E: stop 4, target 6, only 08-20 server hours
- Reference: stop 6, target 6 (no filter)

Verdict per rule, on OOS only: PASS = OOS total > 0 and day-block bootstrap 95% lower bound of mean daily $ > 0 and DEV total > 0. INCONCLUSIVE = OOS total > 0 but the bound is <= 0. FAIL = OOS total <= 0.
Also report: weekly results, win rate vs break-even rate, slip 0.30 case. Failing is a valid result; nothing is deployed or changed.
