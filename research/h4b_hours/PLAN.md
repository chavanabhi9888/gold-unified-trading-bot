# h4b trading hours: old against new (owner's request, 3 Dec 2026). Rules fixed before the first run.

Question: does a longer breakout window help forward_h4b?

| | London range 07:00-08:00 UTC | New York range 13:30-14:30 UTC |
|---|---|---|
| OLD (frozen) | breakouts 3 hours after the range (to 11:00 UTC) | to 17:30 UTC |
| NEW | until the New York range starts (to 13:30 UTC) | until the New York session ends (16:00 New York time) |

Everything else is the frozen strategy: range, volume filter, stop, 1:3 target, one trade per session and direction, H1 range filter, 15% cost filter, rollover / time / max-hold exits.
Signals come from the frozen code (legacy/h4b, unchanged on disk; only its hour settings are replaced in memory). Trades are settled by gold_unified.native_shadow.replay (reproduces the frozen engine).
Data: 2015-2022 gold M1 resampled to M5 and H1. 0.01 lot. Each signal alone. 2023-2026 is NOT used.
Costs: (A) recorded historical spread; (B) a constant 0.26 spread (about today's Ultra Low). Both with 0.10 slippage at entry and at stop.

NEW passes only if, with costs A: the ADDED trades (those OLD would not take) have a positive average AND are positive in at least 5 of the 8 years, AND the NEW total is above the OLD total.
No parameter is changed after seeing the result.
