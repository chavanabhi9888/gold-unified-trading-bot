# MA 5m rules on the 15-minute timeframe (written 4 Dec 2026, before any result)

Owner's request. Research only, 2015-2022 only, one run, nothing tuned.
Rules = the live MA_M5 rules (ma_demo/sr.py functions): EMA 20/50 cross, entry at the next minute's open, no entry when the cross candle closes at or after 23:12 server time, one trade at a time,
S/R stop and target, +4 then trailing, target extension, close at the opposite cross. Run on M5 (reference) and M15 signals. Exits are followed on M1 candles, stop first.
The rules are in today's dollars; on old data every dollar amount is multiplied by (typical M5 ATR then / typical M5 ATR now), so they mean the same size.
Costs: none, and today-like (spread $0.26 on today's scale).
Pass: with today-like cost, average above 0 in 2015-2019 and in 2020-2022, and at least 6 of 8 years positive.

## Addendum: carry to the opposite cross (owner's request, written 4 Dec 2026 before its results)

Same data, entry and costs. Stop FIXED at 3 x ATR(14) of the signal timeframe from the entry. No target, no trailing. Close at the close of the next opposite cross candle (or at the stop). One run on M15; M5 shown beside it. Swap (overnight cost) not included. Pass as before.
