# MA 5m without the daily pivot rule: 2015-2022 (owner, 14 Dec 2026). Written BEFORE any result. Research only, nothing live changes.

The owner asked for this named test after the 14 Dec SELL (07:15 IST) was refused by the pivot rule. The 11 Dec real-tick test
(reports/ma_m5_pivot_test) said NOT BETTER on 3 months with trailing on; this one is long, and uses today's live setup.

- Engine: research/ma_reel_m5_10d (live MA_M5 rules from C:\GOLD_UNIFIED\ma_demo), XM M1 2015-2022, one trade at a time, 10 a day, run month by month.
- Prices x (3650 / median close 2015-22), so the fixed-dollar rules ($4 level block, $10 trail) meet price swings of today's size. Spread 0.26, stop slippage 0.12 and 0.30.
- Cases: A = pivot rule on, B = pivot rule off (pivots stay as target levels). Each with trailing FROZEN (today's live: no candle trail, half lock or target extension)
  and with trailing ON (the normal rules).
- Periods: 2015-19, 2020-22; also the 11 Dec real-tick periods (5 Sep-31 Oct, 2 Nov-10 Dec 2026) for the frozen case.
- Judgment (frozen case): B is BETTER only if its total $ beats A in 2015-19, 2020-22 AND both 2026 periods, at both slippages. Otherwise keep the rule.
  Also reported: $ per trade, win %, and the trades only B takes. Nothing is changed after seeing results.
- Not simulated: owner's typed levels, daily loss stop, health and drift checks, broker minimum stop. Price path inside a minute: adverse extreme first.
