# M5 EMA 20/50 demo candidate: rules fixed before its one history check (29 Nov 2026)

Owner: add M1 9/21 (from the pattern study) and M5 20/50, demo only.
M5 rules, taken from what the study used, nothing tuned:
- EMA 20 / EMA 50 on M5 (`adjust=False`). BUY when 20 crosses above 50, SELL when it crosses below.
- Skip a cross candle that closes at or after 23:12 server time (a losing group in both periods of the M1 study; not shown on M5).
- Entry next candle open. Stop 3 x ATR(14) of the cross candle (Wilder), target 3 x ATR. Close after 60 M5 candles. One trade at a time.
One run on 2015-2022 only (2023-2026 stays closed). The result informs the owner; it does not change the rules.
