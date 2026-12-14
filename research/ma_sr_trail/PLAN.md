# Stop and target from 5m / 15m support and resistance, for 1m and 5m entries (owner, 4 Dec 2026). Written before running.
Data 2015-2022 only. Entries, cost, intrabar order and hold limits as research/ma_trail_all_tf/PLAN.md (M1: 60 candles; M5: 240 and opposite cross).
Level = a confirmed swing high or low (beyond 2 candles on each side) on M5 or M15, usable only after the 2 later candles closed; the last 30 are kept.
Grid (144 per entry timeframe):
- first stop: 2 ATR, 4 ATR, or beyond the nearest level (+0.25 ATR, kept between 1.5 and 4 ATR);
- stop trail, after 0.5R or 1R (floor +0.1R): none, once to +0.1R, behind the nearest level, beyond the low/high of the last 3 source candles;
- target: none, fixed at the nearest level at least 1 ATR away, or moving (within 0.5 ATR of it with close still beyond EMA9: next level);
- source candles: M5 or M15.
Choose the best average per trade on 2015-2019, report 2020-2022. PASS: positive in both periods and in 6 of 8 years.
