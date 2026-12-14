# Existing gold strategies: combined portfolio audit

Prepared 28 Nov 2026 from saved records only. No backtest, replay, simulation, parameter change or order. Dollar figures are for **0.01 lot (1 ounce)**. **R** means the result divided by that trade's planned risk.

## 1. Executive summary

1. **None of the six strategies has a proven edge.** The project registry (`gold_unified/registry.py`) lists all six as Tier C (not proven).
2. **A verified six-strategy portfolio cannot be built from the records.** S4N has no saved trade list; H4B has results in R only (no prices, so no dollars); the four with dollars use different cost assumptions; and their records take one trade at a time (except H4PB) while the demo settings allow several at once.
3. What can be added up is a **record combination of four** (P6, P9b without its identical copies, S4, H4PB), 2018-06-18 to 2026-11-19: **+4,651 dollars** on 1,686 trades, profit factor 1.34, largest closed-trade fall $843. It is a bookkeeping total, **not** a tested portfolio.
4. **The $10-a-day aim is not supported.** The four averaged **$2.13 per trading day**. No calendar year averaged $10 (best: 2025). 14.0% of days lost more than $10; the worst day lost $548.
5. Much of the profit comes from in-sample records (P6, P9b, H4PB) and from 2025-2026, when gold's price and daily moves were larger.
6. Real forward evidence is tiny: **3 actual demo trades, all losses, -$118.19**, all from H4PB.

Note on an earlier answer: the 5-year dollar table given in chat earlier on 28 Nov 2026 **replayed** the H4B and S4N rules and **added a spread charge** to P6/P9b BUY trades. This audit allows none of that, so its figures differ and should be preferred as the record-only view.

## 2. The six strategies

The six are those in the registry and the demo settings: the written `registry/STRATEGY_REGISTRY.md` lists five (P6, P9b, S4, S4N, forward_h4b); the sixth, forward_h4pb, is in the registry code `gold_unified/registry.py`. (GB4/GB4-C was created later and is not one of the six; it is left out. BTC is not gold.)

| Strategy | Candles | Frozen identity and main rules | Cost model inside its saved records | Trades per record |
|---|---|---|---|---|
| P6 | M15 (levels M15/H1/H4/D1) | legacy: S/R levels + tick volume, H1 EMA200 and daily EMA200 agreement, stop at least 1.5 ATR(14), next level capped at 3R; bull/bear flag, triple bottom, hammer; H1 entries blocked | flat $0.55 spread applied to SELL exits only; **BUY entry spread not charged**; no slippage, swap or commission | one at a time |
| P9b | same | P6 plus stop at least 2.5 ATR and the signal candle closing in its favourable half | same as P6 | one at a time |
| S4 (v1.0) | H4 | close beyond the 80-candle channel with EMA50 slope (6 bars); initial stop 2.5 ATR, trailing 3 ATR, no target, 40-day limit | recorded spread + $0.10 slippage per fill, 1-minute delay; no swap | frozen backtest |
| S4N (v1.1.0-news) | H4 | S4 plus the USD news entry gate (T1 30/90 min, T2 30/30 min) and market guards | as S4; the history used a proxy news calendar | summary only |
| H4B (forward_h4b) | M5 (H1 range filter) | London 07:00-08:00 and New York 13:30-14:30 UTC ranges; M5 close beyond with volume over 1.5 x 20-candle mean; stop = smaller of range side or 1.5 ATR; 15% cost filter; 3R; time, rollover and 96-candle exits | recorded spread + $0.10 slippage on entry and stop | one at a time (engine) |
| H4PB (forward_h4pb) | H4 + D1 | D1 EMA50/200 trend; H4 EMA20/50 pullback; stop beyond 3-bar extreme + 0.25 ATR, clipped 0.8-3.0 ATR; 3R; 30-bar limit; Amendment 1 (24 Nov 2026): several may be open | recorded spread on entry; no slippage, swap or commission | **several at once** (record used here) |

P6 has a second saved version using the recorded per-bar spread (716 trades, +107.8R for 2018-26; 288 trades, -31.0R for 2014-18). The reproduced flat-spread record is used below.
H4PB has a saved one-at-a-time version too: 392 trades, +44.6R (against 978 trades, +201.6R with several open), and its 95% range includes zero.

## 3. Individual results by period (development, validation, untouched)

| Strategy | Period | What the period is | Trades | BUY/SELL | Win % | Net R | Avg R | PF (R) | Fall R | Losses in a row | Net $ | Fall $ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| P6 | 2014-05 to 2018-05 | untouched earlier sample (same code, run after the rules were chosen) | 285 | 123/162 | 28.4 | -44.4 | -0.156 | 0.78 | 44.7 | 15 | -110 | 143 |
| P6 | 2018-06 to 2026-11 | IN-SAMPLE (rules tuned here); no separate validation | 718 | 580/138 | 37.3 | +81.9 | +0.114 | 1.18 | 26.0 | 9 | +769 | 170 |
| P9b | 2014-05 to 2018-05 | untouched earlier sample (same code, run after the rules were chosen) | 166 | 72/94 | 33.7 | +0.5 | +0.003 | 1.00 | 13.0 | 6 | +7 | 93 |
| P9b | 2018-06 to 2026-11 | IN-SAMPLE (rules tuned here); no separate validation | 361 | 290/71 | 41.8 | +91.1 | +0.252 | 1.43 | 10.9 | 7 | +670 | 114 |
| S4 | 2014-2019 | development | 125 | 70/55 | 40.0 | +16.8 | +0.134 | 1.30 | 7.5 | 9 | +216 | 110 |
| S4 | 2020-2022 | validation (informational, after amendment A1) | 73 | 42/31 | 37.0 | -0.2 | -0.003 | 0.99 | 9.0 | 7 | -148 | 214 |
| S4 | 2023-2026 | out of sample, single look | 93 | 55/38 | 44.1 | +21.7 | +0.233 | 1.61 | 6.4 | 8 | +1,309 | 333 |
| H4B | 2014-2024 | development | 76 | 30/46 | 31.6 | +3.4 | +0.045 | 1.07 | 12.1 | 7 | n/a | n/a |
| H4B | 2025-01 to 2026-11 | lockbox, run once ('semi-clean') | 182 | 85/97 | 30.8 | +10.6 | +0.058 | 1.09 | 20.7 | 12 | n/a | n/a |
| H4PB | 2014-04 to 2026-11 | IN-SAMPLE pipeline-test hypothesis; no development/validation split exists | 978 | 667/311 | 33.2 | +201.6 | +0.206 | 1.31 | 83.5 | 24 | +2,971 | 929 |
| S4N | 2014-2019 | development (SUMMARY ONLY, proxy news calendar) | 125 | n/a | 38.4 | +13.3 | +0.106 | 1.23 | n/a | 9 | n/a | n/a |
| S4N | 2020-2022 | validation (SUMMARY ONLY, proxy news calendar) | 72 | n/a | 37.5 | +1.4 | +0.020 | 1.05 | n/a | 8 | n/a | n/a |
| S4N | 2023-2026 | out of sample (SUMMARY ONLY, proxy news calendar) | 92 | n/a | 44.6 | +21.0 | +0.229 | 1.60 | n/a | 8 | n/a | n/a |
| S4N | full | full (SUMMARY ONLY, proxy news calendar) | 288 | n/a | 39.9 | +31.6 | +0.110 | 1.26 | n/a | 9 | n/a | n/a |

Two saved S4 validation results disagree and are **not reconciled**: the reproduced trade file gives 73 trades, -0.003R (as in PROJECT_REVIEW); the S4N comparison run reports its original S4 validation as 74 trades, +0.053R. S4's 2023-26 out-of-sample result has a saved p-value of about 0.10, and earlier documents call it optimistically biased (34+ development settings, one added validation run).

## 4. Individual comparison, full saved record

| Strategy | Unit | Record | Trades | BUY/SELL | Win % | Net | Avg/trade | PF | Largest fall | Losses in a row | Trades/day | Profitable days % (all days) | Avg/day | Median/day | Worst day |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| P6 | R | 2018-06-15 to 2026-11-14 | 718 | 580/138 | 37.3 | +81.9 | +0.114 | 1.18 | 26.0 | 9 | 0.33 | 10.3 | +0.038 | 0.00 | -3.0 |
| P6 | USD at 0.01 lot | 2018-06-15 to 2026-11-14 | 718 | 580/138 | 37.3 | +769.1 | +1.071 | 1.24 | 170.2 | 9 | 0.33 | 10.6 | +0.354 | 0.00 | -55.1 |
| P9b | R | 2018-06-18 to 2026-08-20 | 361 | 290/71 | 41.8 | +91.1 | +0.252 | 1.43 | 10.9 | 7 | 0.17 | 6.8 | +0.043 | 0.00 | -2.0 |
| P9b | USD at 0.01 lot | 2018-06-18 to 2026-08-20 | 361 | 290/71 | 41.8 | +669.8 | +1.855 | 1.38 | 114.2 | 7 | 0.17 | 6.8 | +0.317 | 0.00 | -55.1 |
| S4 | R | 2014-06-16 to 2026-11-23 | 291 | 167/124 | 40.5 | +38.2 | +0.131 | 1.32 | 11.0 | 9 | 0.09 | 3.7 | +0.012 | 0.00 | -1.0 |
| S4 | USD at 0.01 lot | 2014-06-16 to 2026-11-23 | 291 | 167/124 | 40.5 | +1,377.4 | +4.733 | 1.40 | 332.6 | 9 | 0.09 | 3.7 | +0.429 | 0.00 | -133.7 |
| H4B | R | 2014-12-16 to 2026-11-16 | 258 | 115/143 | 31.0 | +14.0 | +0.054 | 1.08 | 20.7 | 12 | 0.08 | 2.5 | +0.005 | 0.00 | -2.0 |
| H4PB | R | 2014-04-29 to 2026-11-18 | 978 | 667/311 | 33.2 | +201.6 | +0.206 | 1.31 | 83.5 | 24 | 0.30 | 6.3 | +0.062 | 0.00 | -9.0 |
| H4PB | USD at 0.01 lot | 2014-04-29 to 2026-11-18 | 978 | 667/311 | 33.2 | +2,970.6 | +3.037 | 1.34 | 929.3 | 24 | 0.30 | 6.3 | +0.914 | 0.00 | -548.0 |
| S4N | R | summary | 288 | n/a | 39.9 | +31.6 | +0.110 | 1.26 | n/a | 9 | n/a | n/a | n/a | n/a | n/a |

Gross profit, and the split into spread, commission and slippage, are **not available** for any historical record: the saved results are already net, and the cost parts were not stored per trade. Per-strategy monthly and yearly results are in `monthly.csv` and `yearly.csv`; the same figures limited to the common window are in `strategy_comparison.csv`.

**Yearly, dollars at 0.01 lot (full records; H4B in R):**

| Year | P6 $ | P9b $ | S4 $ | H4PB $ | H4B (R) |
|---|---|---|---|---|---|
| 2014 | - | - | -70 | +200 | +3.0R |
| 2015 | - | - | +74 | +93 | +0.0R |
| 2016 | - | - | +111 | +203 | +1.0R |
| 2017 | - | - | +1 | -28 | +0.0R |
| 2018 | +9 | +16 | +17 | +12 | +0.0R |
| 2019 | +90 | +63 | -7 | -93 | -3.1R |
| 2020 | +162 | +275 | +136 | -513 | +8.2R |
| 2021 | -138 | -65 | -129 | -34 | -0.7R |
| 2022 | +106 | -14 | -66 | +660 | +1.3R |
| 2023 | +40 | +32 | +58 | +199 | -2.3R |
| 2024 | +64 | +197 | +138 | +706 | -4.1R |
| 2025 | +462 | +184 | +128 | +1,252 | +5.5R |
| 2026 | -27 | -19 | +984 | +315 | +5.1R |

**Daily result distribution, common window, dollars (trading days):**

| daily net USD | P6 | P9b | S4 | H4PB | USD de-duplicated (P6, P9b, S4, H4PB) | USD every order (P9b copies kept) |
|---|---|---|---|---|---|---|
| below -100 | 0 | 0 | 3 | 13 | 19 | 20 |
| -100 to -50 | 1 | 1 | 12 | 20 | 30 | 34 |
| -50 to -20 | 7 | 2 | 34 | 83 | 109 | 137 |
| -20 to -10 | 82 | 52 | 75 | 101 | 148 | 153 |
| -10 to 0 | 205 | 125 | 48 | 125 | 211 | 175 |
| exactly 0 | 1649 | 1788 | 2921 | 2702 | 1322 | 1322 |
| 0 to +10 | 92 | 36 | 36 | 18 | 77 | 65 |
| +10 to +20 | 88 | 66 | 17 | 40 | 68 | 59 |
| +20 to +50 | 48 | 40 | 39 | 68 | 102 | 108 |
| +50 to +100 | 3 | 1 | 16 | 51 | 53 | 61 |
| over +100 | 0 | 0 | 10 | 28 | 44 | 49 |

## 5. Combined portfolio

Common window **2018-06-18 to 2026-11-19** (every file covers these days). Trades are ordered by their saved times (S4's UTC times converted to the server time the others use). A trade is counted in a day's result on the day it **closed**; trade counts use the day it **opened**. Days without a closed trade count as zero. The market calendar has 2,176 weekdays in the window; 7 further dates that carry a recorded entry or exit are added.
**Duplicates:** 245 of P9b's 361 trades are identical to a P6 trade (same time, side, entry, stop and target). The main combination counts them once. The second keeps them, because the demo settings would place both orders. Another 18 P9b trades share time and side with a P6 trade but differ in target or stop; they are kept as separate trades.
**Position limit:** the demo settings do not enforce their caps (limit written as 10). The recorded trades never exceed 10 open positions, so that limit would not have removed any. No margin or capital rule is applied: the records contain no account.

| Measure | $ de-duplicated (4) | $ every order (4) | R de-duplicated (5, adds H4B) |
|---|---|---|---|
| Trades | 1,686 | 1,931 | 1,940 |
| BUY | 1,327 | 1,520 | 1,441 |
| SELL | 359 | 411 | 499 |
| Win % | 36.7 | 37.1 | 35.9 |
| Net | +4,650.7 | +4,975.8 | +299.6 |
| Average per trade | +2.758 | +2.577 | +0.154 |
| Profit factor | 1.34 | 1.33 | 1.25 |
| Largest fall, closed trades | 842.7 | 832.1 | 61.2 |
| Losing trades in a row | 25 | 28 | 27 |
| Worst trade | -292.2 | -292.2 | -1.0 |
| Average daily net | +2.130 | +2.279 | +0.137 |
| Median daily net | 0.00 | 0.00 | 0.00 |
| Profitable days % (all days) | 15.8 | 15.7 | 17.9 |
| Losing days % | 23.7 | 23.8 | 27.9 |
| Flat days % | 60.6 | 60.6 | 54.2 |
| Days +$10 or more % | 12.2 | 12.7 | n/a |
| Days losing more than $10 | 306 | 344 | n/a |
| Days losing more than $10 % | 14.0 | 15.8 | n/a |
| Worst day | -548.0 | -548.0 | -9.7 |
| Best day | +594.7 | +594.7 | +22.0 |
| Average trades per day | 0.77 | 0.88 | 0.89 |
| Days with 0 trades | 1,263 | 1,263 | 1,134 |
| Days with 1 | 456 | 372 | 514 |
| Days with 2-5 | 458 | 533 | 527 |
| Days with over 5 | 6 | 15 | 8 |
| Losing days in a row (a flat day ends the run) | 5 | 5 | 5 |
| Losing result days in a row (flat days ignored) | 15 | 15 | 18 |

The R column gives each trade equal risk. That is **not** how 0.01-lot trading works and is shown only so H4B can be included.

### Combined exposure (recorded trades)

- Most positions open at once: **10** (0.10 lot gross; largest one-way exposure 0.10 lot).
- Largest total planned stop risk open at once: **$547.95**.
- Entries made while a BUY and a SELL were both open: 1.
- Losses while trades were still open are not in the files, so the combined open-position drawdown is **unavailable**. The only saved figure with open trades is H4PB alone: $1,146 largest fall over 2014-26 (H4PB concurrency report), against $929 on closed trades.

### Yearly, combined

| Year (2018 from 18 Jun; 2026 to 19 Nov, later for open S4 exits) | $ de-dup | $ per trading day | Trades | Worst day $ | $ every order | R (5) |
|---|---|---|---|---|---|---|
| 2018 | +39 | +0.28 | 106 | -26 | +52 | +5.2R |
| 2019 | -30 | -0.12 | 193 | -42 | +54 | -11.1R |
| 2020 | +14 | +0.06 | 261 | -101 | +60 | +48.1R |
| 2021 | -286 | -1.11 | 141 | -38 | -366 | -31.2R |
| 2022 | +704 | +2.71 | 195 | -56 | +686 | +66.9R |
| 2023 | +286 | +1.11 | 177 | -61 | +330 | +40.8R |
| 2024 | +977 | +3.77 | 239 | -190 | +1,105 | +51.2R |
| 2025 | +1,899 | +7.36 | 267 | -337 | +2,027 | +111.9R |
| 2026 | +1,047 | +4.51 | 107 | -548 | +1,028 | +17.9R |

### Monthly, $ de-duplicated

| Year | Jan | Feb | Mar | Apr | May | Jun | Jul | Aug | Sep | Oct | Nov | Dec |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2018 | - | - | - | - | - | +24 | -14 | +93 | -53 | +3 | +9 | -24 |
| 2019 | +0 | +17 | -29 | -19 | -43 | +234 | -122 | +39 | -67 | -59 | -42 | +59 |
| 2020 | +146 | -8 | -224 | -13 | +11 | -122 | +160 | +200 | -138 | -101 | +27 | +77 |
| 2021 | +219 | -103 | -81 | -24 | +8 | -27 | -84 | +24 | -94 | -53 | -2 | -69 |
| 2022 | -102 | +401 | +210 | -32 | +18 | -57 | +228 | -21 | +3 | +78 | +23 | -43 |
| 2023 | +111 | +9 | +144 | -111 | -148 | -83 | -11 | -3 | +48 | +84 | +43 | +203 |
| 2024 | -59 | -68 | +386 | +96 | +29 | -8 | +191 | -71 | +268 | +274 | -45 | -16 |
| 2025 | +220 | +33 | +204 | +13 | -65 | -128 | +100 | +11 | +1,076 | -63 | -126 | +625 |
| 2026 | -118 | +214 | +461 | +390 | -266 | +313 | -281 | +59 | -174 | +530 | -81 | - |

Profitable months: 52 of 102. All monthly series are in `monthly.csv`; the day-by-day series is `combined_daily.csv`.

### Who contributes

| Strategy | Trades counted | Net $ | Share of net % | Winners $ | Losers $ | Share of all losses % | In the largest fall $ | On the 20 worst days $ | On the 20 best days $ |
|---|---|---|---|---|---|---|---|---|---|
| P6 | 717 | +759 | 16.3 | +3,954 | -3,195 | 23.3 | -12 | -27 | +152 |
| P9b | 116 | +345 | 7.4 | +855 | -510 | 3.7 | +0 | +0 | +38 |
| S4 | 193 | +1,039 | 22.3 | +3,838 | -2,799 | 20.4 | -249 | -616 | +1,586 |
| H4PB | 660 | +2,509 | 53.9 | +9,732 | -7,223 | 52.6 | -581 | -2,577 | +3,311 |

**H4PB dominates:** about 54% of the net, 53% of all losing dollars, most of the 20 worst days, and most of the largest fall ($843, 2025-10-17 to 2025-12-11). P9b's share counts only its 116 trades that are not copies of P6 trades.
**P6/P9b cost warning (not applied):** their flat-spread records do not charge the spread on BUY entries. In the window P6 has 580 BUY trades; $0.55 on each would be about $319 against its $759 net. P9b has 290 (about $160 against $670). The combined dollar total is therefore too high by an amount these records do not state per trade.

## 6. Correlation and overlap

Correlation of daily results in R (1 = move together, 0 = unrelated). Most days are zero for each strategy, which pushes daily figures toward zero.

**Daily:**

|  | P6 | P9b | S4 | H4B | H4PB |
|---|---|---|---|---|---|
| P6 | 1 | 0.67 | 0.07 | 0.01 | 0.20 |
| P9b | 0.67 | 1 | 0.09 | -0.03 | 0.19 |
| S4 | 0.07 | 0.09 | 1 | -0.02 | 0.02 |
| H4B | 0.01 | -0.03 | -0.02 | 1 | 0.02 |
| H4PB | 0.20 | 0.19 | 0.02 | 0.02 | 1 |

**Monthly:**

|  | P6 | P9b | S4 | H4B | H4PB |
|---|---|---|---|---|---|
| P6 | 1 | 0.64 | 0.26 | -0.13 | 0.38 |
| P9b | 0.64 | 1 | 0.43 | -0.04 | 0.36 |
| S4 | 0.26 | 0.43 | 1 | -0.06 | 0.18 |
| H4B | -0.13 | -0.04 | -0.06 | 1 | -0.03 |
| H4PB | 0.38 | 0.36 | 0.18 | -0.03 | 1 |

**How often one strategy's trade meets another's** (read: share of A's trades). Dollar correlations are in `overlap_correlation.csv`.

| A → B | Same day, same side % | Same day, opposite % | Open together, same side % | Open together, opposite % | Same signal time and side (count) | Months both lost % | Expected if unrelated % |
|---|---|---|---|---|---|---|---|
| P6 → P9b | 60.7 | 0.0 | 51.9 | 0.0 | 263 | 25.5 | 14.5 |
| P6 → S4 | 19.8 | 0.0 | 55.5 | 0.1 | 1 | 24.5 | 19.8 |
| P6 → H4PB | 21.6 | 0.0 | 47.8 | 0.0 | 1 | 21.6 | 20.3 |
| P9b → P6 | 94.2 | 0.0 | 98.1 | 0.0 | 263 | 25.5 | 14.5 |
| P9b → H4PB | 23.3 | 0.0 | 49.3 | 0.0 | 0 | 16.7 | 16.5 |
| S4 → H4PB | 15.5 | 0.0 | 42.0 | 0.0 | 1 | 27.5 | 22.6 |
| H4B → P6 | 15.4 | 9.1 | 7.1 | 2.4 | 1 | 14.7 | 12.8 |
| H4B → S4 | 6.7 | 3.1 | 17.3 | 10.2 | 0 | 11.8 | 14.3 |
| H4B → H4PB | 9.1 | 10.6 | 11.0 | 13.8 | 0 | 13.7 | 14.6 |
| H4PB → S4 | 6.4 | 0.0 | 31.5 | 0.0 | 1 | 27.5 | 22.6 |

H4B's open times are derived from its saved candle count (`bars_held`), so its overlap figures are approximate.

- **Duplicates:** P9b is largely P6 (94% of P9b trades fall on a day with a same-side P6 trade; daily correlation 0.67). S4N is largely S4: its saved comparison blocked 18 of 806 signals (291 against 288 trades). No S4N trade list exists to measure it directly.
- **Others** have low daily correlation. Low correlation does not mean safe: trend strategies still hold the same side together (about half of P6 trades overlap a same-side S4 or H4PB position).
- **Shared losing months:** P6 and P9b lose together far more often than unrelated strategies would (25% against 14%). P6 with S4, and S4 with H4PB, lose together somewhat more often than chance (about 25-27% against 20-23%).

**Net R by year and side** (the only market conditions recorded consistently):

| Year | H4B BUY | H4B SELL | H4PB BUY | H4PB SELL | P6 BUY | P6 SELL | P9b BUY | P9b SELL | S4 BUY | S4 SELL |
|---|---|---|---|---|---|---|---|---|---|---|
| 2018 | - | - | - | +1.4 | +0.3 | +3.5 | +0.8 | +6.4 | +2.5 | +0.6 |
| 2019 | - | -3.1 | -14.7 | - | +13.4 | -4.0 | +6.5 | -0.3 | +10.9 | -2.7 |
| 2020 | +2.9 | +5.3 | -21.6 | - | +30.6 | -1.0 | +33.2 | - | +8.1 | -0.4 |
| 2021 | - | -0.7 | -15.6 | -10.2 | -6.6 | -11.8 | -1.2 | -2.7 | -5.7 | +0.1 |
| 2022 | -0.5 | +1.8 | +30.9 | +19.5 | +9.0 | +5.3 | -2.2 | +6.0 | -0.7 | -1.7 |
| 2023 | +0.4 | -2.7 | +29.7 | - | +3.8 | +6.8 | +2.6 | +1.0 | +5.8 | -2.9 |
| 2024 | -0.4 | -3.7 | +43.9 | - | -3.7 | - | +23.3 | - | +9.6 | -3.3 |
| 2025 | +23.6 | -18.1 | +61.8 | - | +36.5 | - | +18.2 | - | +7.1 | -3.6 |
| 2026 | +4.0 | +1.2 | +0.3 | +7.7 | -7.2 | +5.5 | -2.0 | +1.5 | +8.9 | -2.4 |

**2021 was a bad year for all five** with records (each had a losing total). 2019 hurt H4PB and H4B. Volatility or session regimes shared across strategies are **unavailable**: the files do not hold a common regime label.

## 7. Subsets and removing one strategy

**Selection bias warning:** every row below was chosen after seeing the results. The best row is expected to look better than it will be in future. No weights or parameters were changed. 'Net per fall' = net divided by the largest closed-trade fall.

**Dollars (all 15 subsets of the four):**

| Strategies | Trades | Net $ | PF | Largest fall $ | Net per fall | $ per day | Worst day $ |
|---|---|---|---|---|---|---|---|
| P6+P9b+S4 | 1026 | +2,142 | 1.33 | 322 | 6.65 | +0.98 | -134 |
| P6+P9b | 833 | +1,104 | 1.30 | 187 | 5.89 | +0.51 | -55 |
| P9b | 361 | +670 | 1.38 | 114 | 5.87 | +0.31 | -55 |
| P6+S4 | 910 | +1,797 | 1.30 | 309 | 5.81 | +0.83 | -134 |
| P6+P9b+S4+H4PB | 1686 | +4,651 | 1.34 | 843 | 5.52 | +2.13 | -548 |
| P9b+S4+H4PB | 1214 | +4,217 | 1.36 | 820 | 5.14 | +1.93 | -548 |
| P9b+S4 | 554 | +1,708 | 1.37 | 333 | 5.14 | +0.79 | -134 |
| P6+S4+H4PB | 1570 | +4,306 | 1.33 | 861 | 5.00 | +1.97 | -548 |
| P6 | 717 | +759 | 1.24 | 170 | 4.46 | +0.35 | -55 |
| S4+H4PB | 853 | +3,547 | 1.35 | 899 | 3.94 | +1.63 | -548 |
| P6+P9b+H4PB | 1493 | +3,612 | 1.33 | 1,043 | 3.46 | +1.65 | -548 |
| P9b+H4PB | 1021 | +3,178 | 1.35 | 984 | 3.23 | +1.46 | -548 |
| P6+H4PB | 1377 | +3,267 | 1.31 | 1,043 | 3.13 | +1.50 | -548 |
| S4 | 193 | +1,039 | 1.37 | 333 | 3.12 | +0.48 | -134 |
| H4PB | 660 | +2,509 | 1.35 | 929 | 2.70 | +1.15 | -548 |

**Removing one strategy from the full set:**

| Unit | Change | Net change | Fall change | Net per fall | Risk-adjusted |
|---|---|---|---|---|---|
| USD | without P6 | -433.7 | -22.6 | 5.52 → 5.14 | worse |
| USD | without P9b | -344.7 | +17.8 | 5.52 → 5.00 | worse |
| USD | without S4 | -1,038.6 | +200.7 | 5.52 → 3.46 | worse |
| USD | without H4PB | -2,508.6 | -520.7 | 5.52 → 6.65 | better |
| R | without P6 | -35.1 | -9.6 | 4.89 → 5.13 | better |
| R | without P9b | -45.7 | +1.9 | 4.89 → 4.02 | worse |
| R | without S4 | -30.2 | -7.2 | 4.89 → 4.98 | better |
| R | without H4B | -10.1 | -0.1 | 4.89 → 4.73 | worse |
| R | without H4PB | -133.1 | -31.4 | 4.89 → 5.57 | better |

- In dollars, removing H4PB improves net per fall most (5.52 → 6.65) but more than halves the net. H4PB **raises the largest fall** most.
- Diversification helps against H4PB alone (fall $843 against $929, with a larger net), and the four together score better than P6, S4 or H4PB alone in dollars, but **not** better than P9b alone (5.87) or P6+P9b+S4 (6.65).
- In R, P9b alone has the highest ratio (8.33), from an in-sample record. H4B adds little (+10R) and slightly improves the five-strategy ratio.
- All 31 R subsets are in `combinations.csv`.

## 8. Recent 30, 60 and 90 days (windows ending 28 Nov 2026)

**Coverage limit:** the historical files end between 20 and 24 Nov (P9b's last trade closed 20 Aug). Shadow and demo records only start on 23-26 Nov, so every window holds the same few days of them. The three kinds are never added together.

| Window | Since | Kind | Strategy | Trades | Wins | Net R | Net $ | Latest saved exit |
|---|---|---|---|---|---|---|---|---|
| 30 d | 2026-10-29 | historical backtest records | P6 | 4 | 1 | -1.00 | -4.81 | 2026-11-14 |
| 30 d | 2026-10-29 | historical backtest records | P9b | 0 | 0 | +0.00 | +0.00 | 2026-08-20 |
| 30 d | 2026-10-29 | historical backtest records | S4 | 2 | 1 | +1.88 | +172.43 | 2026-11-23 |
| 30 d | 2026-10-29 | historical backtest records | H4B | 4 | 2 | +3.97 | n/a | 2026-11-16 |
| 30 d | 2026-10-29 | historical backtest records | H4PB | 7 | 3 | +5.00 | +255.60 | 2026-11-18 |
| 60 d | 2026-09-29 | historical backtest records | P6 | 7 | 3 | +2.41 | +32.83 | 2026-11-14 |
| 60 d | 2026-09-29 | historical backtest records | P9b | 0 | 0 | +0.00 | +0.00 | 2026-08-20 |
| 60 d | 2026-09-29 | historical backtest records | S4 | 5 | 2 | +0.65 | +79.27 | 2026-11-23 |
| 60 d | 2026-09-29 | historical backtest records | H4B | 7 | 3 | +2.13 | n/a | 2026-11-16 |
| 60 d | 2026-09-29 | historical backtest records | H4PB | 23 | 10 | +16.14 | +575.02 | 2026-11-18 |
| 90 d | 2026-08-30 | historical backtest records | P6 | 7 | 3 | +2.41 | +32.83 | 2026-11-14 |
| 90 d | 2026-08-30 | historical backtest records | P9b | 0 | 0 | +0.00 | +0.00 | 2026-08-20 |
| 90 d | 2026-08-30 | historical backtest records | S4 | 7 | 2 | -1.21 | -107.16 | 2026-11-23 |
| 90 d | 2026-08-30 | historical backtest records | H4B | 14 | 4 | -3.51 | n/a | 2026-11-16 |
| 90 d | 2026-08-30 | historical backtest records | H4PB | 23 | 10 | +16.14 | +575.02 | 2026-11-18 |
| 30 d | 2026-10-29 | shadow (forward, no orders) | S4 | 1 | 0 | -0.72 | n/a | 2026-11-25 |
| 30 d | 2026-10-29 | shadow (forward, no orders) | S4N | 1 | 0 | -0.72 | n/a | 2026-11-25 |
| 30 d | 2026-10-29 | shadow (forward, no orders) | forward_h4pb | 3 | 2 | +4.05 | n/a | 2026-11-25 |
| 30 d | 2026-10-29 | shadow (forward, no orders) | forward_h4pb_native | 3 | 0 | -3.00 | n/a | 2026-11-27 |
| 30 d | 2026-10-29 | actual demo orders | forward_h4pb_native | 3 | 0 | -2.99 | -118.19 | 2026-11-27 |
| 60 d | 2026-09-29 | shadow (forward, no orders) | S4 | 1 | 0 | -0.72 | n/a | 2026-11-25 |
| 60 d | 2026-09-29 | shadow (forward, no orders) | S4N | 1 | 0 | -0.72 | n/a | 2026-11-25 |
| 60 d | 2026-09-29 | shadow (forward, no orders) | forward_h4pb | 3 | 2 | +4.05 | n/a | 2026-11-25 |
| 60 d | 2026-09-29 | shadow (forward, no orders) | forward_h4pb_native | 3 | 0 | -3.00 | n/a | 2026-11-27 |
| 60 d | 2026-09-29 | actual demo orders | forward_h4pb_native | 3 | 0 | -2.99 | -118.19 | 2026-11-27 |
| 90 d | 2026-08-30 | shadow (forward, no orders) | S4 | 1 | 0 | -0.72 | n/a | 2026-11-25 |
| 90 d | 2026-08-30 | shadow (forward, no orders) | S4N | 1 | 0 | -0.72 | n/a | 2026-11-25 |
| 90 d | 2026-08-30 | shadow (forward, no orders) | forward_h4pb | 3 | 2 | +4.05 | n/a | 2026-11-25 |
| 90 d | 2026-08-30 | shadow (forward, no orders) | forward_h4pb_native | 3 | 0 | -3.00 | n/a | 2026-11-27 |
| 90 d | 2026-08-30 | actual demo orders | forward_h4pb_native | 3 | 0 | -2.99 | -118.19 | 2026-11-27 |

- **Historical** rows are simulated trades, not forward performance.
- **Shadow:** no records for P6, P9b or H4B. S4 and S4N show the same single signal. Shadow dollar fields use other lot sizes and are not reported.
- **Data fault, left as recorded:** the first legacy `forward_h4pb` shadow row has an exit time (14:25) earlier than its entry time (16:00), most likely mixed time zones. Its R value cannot be independently confirmed.
- The 3 `forward_h4pb_native` shadow trades and the 3 demo trades are the **same three signals**, not six observations. Demo: commission $0, swap $0, spread at entry $0.26-0.27, entry slippage -0.13 to 0.00 price units as recorded.
- Demo decisions for other strategies in this ledger were rejections only (stale or not eligible signals).

## 9. The $10-a-day aim

| Question (common window) | $ de-duplicated | $ every order |
|---|---|---|
| Average per trading day | $2.13 | $2.28 |
| Calendar years averaging $10 | 0 of 9 | 0 of 9 |
| Months averaging $10 | 15 of 102 | 15 of 102 |
| 60-day stretches averaging $10 | 5.5% | 5.9% |
| Days at +$10 or more | 12.2% | 12.7% |
| Days with 2-5 trades | 21.0% | 24.4% |
| Days with +$10 AND 2-5 trades | 6.0% | 7.2% |

Average per day by year ($, de-duplicated): {2018: 0.28, 2019: -0.12, 2020: 0.06, 2021: -1.11, 2022: 2.71, 2023: 1.11, 2024: 3.77, 2025: 7.36, 2026: 4.51}.
**Forward and demo:** only a few days exist. Demo: no day reached +$10; one day lost $118.19 (all three closes on 27 Nov). Too little to measure any frequency.
**Answer: not supported.** Historical records average about a fifth of the aim, with 2-5 trades on about one day in five.

## 10. The -$10 daily loss limit

|  | $ de-duplicated | $ every order |
|---|---|---|
| Days with closed losses beyond -$10 | 306 (14.0%) | 344 (15.8%) |
| Worst day | -$547.95 | -$547.95 |
| Days when stops of that day's new trades already added to over $10 | 30.0% | 32.7% |
| Single trades whose planned stop is over $10 | 44.5% | 42.3% |

| Strategy | Median planned stop $ | Largest planned stop $ | Trades with stop over $10 % | Losses worse than -1R | Worst R |
|---|---|---|---|---|---|
| P6 | 6.90 | 55.12 | 19.7 | 0 | -1.000 |
| P9b | 7.74 | 55.12 | 24.9 | 0 | -1.000 |
| S4 | 25.99 | 133.63 | 98.4 | 32 | -1.026 |
| H4B | n/a | n/a | n/a | 161 | -1.033 |
| H4PB | 12.02 | 292.23 | 59.8 | 0 | -1.000 |

- **A $10 daily limit is incompatible with these strategies as recorded**, above all S4 (98% of its stops exceed $10) and H4PB (60%). Enforcing it would mean skipping or cutting trades, which changes the strategies; its effect is **unknown** without a new test, which this audit does not run.
- A planned stop is not a hard limit. S4 and H4B records contain losses slightly worse than -1R (slippage). The P6/P9b and H4PB records assume stops fill at their level, so they **cannot show gap losses**. Real gaps can be much larger.
- Only closed results exist, so floating losses within a day are unknown. The actual number of days that breached -$10 including open trades is **unavailable**.

## 11. Data quality and limits

- **Different cost models** (section 2). None includes swap; none includes commission (none is configured). The dollar sum mixes these models.
- **Records differ from the demo setup:** one-at-a-time records for P6, P9b and S4 (and the H4B engine), while the demo allows several open trades. No news block, drift check or kill switch is in the historical files (S4N's gate aside).
- **In-sample dependence:** P6 and P9b were tuned on 2018-06 to 2026-11, the very window combined here. H4PB was selected in-sample. About 100 variants were tried in the wider project.
- **Price source:** records come from XM Standard candle data; the demo trades on the Ultra Low account.
- **Documentation conflicts, left unchanged:** the registry says Tier C means no orders and that the gateway refuses non-Tier-B strategies, while the current demo settings enable demo orders as the owner's demo-only choice; registry magic numbers (261101xx) differ from the settings (271101xx). A written proposal to switch S4N off in the demo is still pending.
- **H4B bot's own saved state** (20 Nov) shows 0 trades; it adds no forward evidence.

### Metrics that could not be calculated

| Metric | Why |
|---|---|
| A verified, executable six-strategy portfolio | S4N has no trades; H4B has no dollars; cost models and position rules differ; no shared-account record exists |
| S4N: BUY/SELL, dollars, daily, monthly, yearly, overlap, correlation | only period summaries were saved |
| H4B: dollar P/L, dollar drawdown, planned stop $ | saved trades have R, not the entry and exit prices used |
| Historical gross P/L and spread / commission / slippage split | not saved per trade (S4 has the entry spread only) |
| Swap | not in any historical record |
| Combined drawdown including open trades; true intraday -$10 breaches | no mark-to-market series for the combination |
| H4PB development / validation | no such split was ever defined |
| Forward results for P6, P9b, H4B | no shadow or demo trades are recorded (this does not prove no signal occurred) |
| Shared volatility / session regimes | no common regime label in the records |
| Effect of a $10 daily limit or a shared position limit below 10 | would need a new simulation, which is not allowed here |

## 12. Evidence and recommendation

Meaning of the labels used here: **RETAIN** = has a positive result on a test period that was set aside beforehand, with costs, so it is worth continued observation (not proof, not permission to trade money). **SHADOW ONLY** = some positive evidence, too weak or in-sample for deployment. **REJECT** = the evidence on data not used to build it shows no reliable edge. **INCONCLUSIVE** = records too incomplete to judge.

| Strategy | Reliable proven edge? | Classification | Why |
|---|---|---|---|
| S4 | No | **RETAIN** (observe only) | positive single-look 2023-26 result (+0.233R, 93 trades, p about 0.10), but flat or negative 2020-22, optimistic bias noted, weak SELL side, stops far above $10 (median $26, largest $134) |
| H4PB | No | **SHADOW ONLY** | in-sample choice; 2018-22 negative; one-at-a-time and $0.55-spread ranges include zero; the registry notes no entry edge over random; largest source of drawdown; 3 demo losses |
| H4B | No | **SHADOW ONLY** | small positive on development (+0.045R, 76) and lockbox (+0.058R, 182), not distinguishable from zero; its research plan concluded no viable strategy |
| S4N | No | **INCONCLUSIVE** | no trade list; proxy news calendar covered about 2% of signals; its own verdict is inconclusive, and its summaries are not better than S4 |
| P6 | No | **REJECT** (as evidence of an edge) | untouched 2014-18 negative (-44R flat spread, -31R per-bar); positive figures are in-sample |
| P9b | No | **REJECT** (as evidence of an edge) | untouched 2014-18 about zero (+0.5R); positive figures are in-sample; mostly copies P6 |

These labels are an audit opinion. They change no registry tier or setting.

### Final recommendation

1. **No live deployment.** The records do not show a reliable edge, individually or combined.
2. **Do not use $10 a day or a -$10 daily limit as expectations** for this set at 0.01 lot; the records support neither.
3. Keep collecting **forward** results without rule changes. Judge each strategy on its own pre-written criteria (the registry asks for at least 100 closed trades, or 60 if low-frequency, and 6 months; H4PB's own plan asks for 60 trades).
4. Count P6/P9b, and S4/S4N, as one idea each when reading results or risk. They are not independent confirmations.
5. Before another combined study, save for every strategy a complete forward record in one format and one cost model: entry, exit, stop, dollars, costs, and open-trade value. The missing S4N list and H4B prices are why a six-strategy result is not possible today.

## 13. Calculation checks

| Check | Recorded | Recalculated | Match |
|---|---|---|---|
| P6 trades | 718.0 | 718.0 | yes |
| P6 total R | 81.93 | 81.93 | yes |
| P9b trades | 361.0 | 361.0 | yes |
| P9b total R | 91.09 | 91.09 | yes |
| S4 trades | 291.0 | 291.0 | yes |
| S4 total R | 38.21 | 38.2095 | yes |
| H4PB trades | 978.0 | 978.0 | yes |
| H4PB total R | 201.6 | 201.5718 | yes |
| P6 untouched 2014-18 trades | 285.0 | 285.0 | yes |
| P6 untouched 2014-18 total R | -44.39 | -44.39 | yes |
| P9b untouched 2014-18 trades | 166.0 | 166.0 | yes |
| P9b untouched 2014-18 total R | 0.53 | 0.53 | yes |
| P6 per-bar spread 2018-26 trades | 716.0 | 716.0 | yes |
| P6 per-bar spread 2018-26 total R | 107.76 | 107.76 | yes |
| P6 per-bar spread 2014-18 trades | 288.0 | 288.0 | yes |
| P6 per-bar spread 2014-18 total R | -30.95 | -30.95 | yes |
| H4B development 2014-24 trades | 76.0 | 76.0 | yes |
| H4B development 2014-24 average R | 0.045 | 0.0446 | yes |
| H4B lockbox 2025-26 trades | 182.0 | 182.0 | yes |
| H4B lockbox 2025-26 average R | 0.058 | 0.0584 | yes |
| S4 original stored file total R equals regenerated | 38.209525215595725 | 38.2095 | yes |
| USD de-duplicated (P6, P9b, S4, H4PB): daily total equals trade total | 4650.727830119995 | 4650.7278 | yes |
| USD every order (P9b copies kept): daily total equals trade total | 4975.811130119994 | 4975.8111 | yes |
| R de-duplicated (P6, P9b, S4, H4B, H4PB): daily total equals trade total | 299.56840756020495 | 299.5684 | yes |
| Demo closed trades net USD | -118.19 | -118.19 | yes |

`build_audit.py` also confirmed that no source file changed while it ran (SHA-256 before and after, `sources.csv`). The two ledgers are live files that the bots may write to; they were opened read-only.

## 14. Source files inspected

- `C:\GOLD_UNIFIED\work\repro_p6\offline_out2\trades_P6.csv`
- `C:\GOLD_UNIFIED\work\repro_p6\offline_out2\trades_P9b.csv`
- `C:\GOLD_UNIFIED\work\repro_p6\p6_2014_2018\trades_P6.csv`
- `C:\GOLD_UNIFIED\work\repro_p6\p9b_2014_2018_once\trades_P9b.csv`
- `C:\GOLD_UNIFIED\work\repro_p6_perbar\p6_tuned_perbar\trades_P6.csv`
- `C:\GOLD_UNIFIED\work\repro_p6_perbar\p6_pre2018_perbar\trades_P6.csv`
- `C:\GOLD_UNIFIED\work\repro_s4\S4_regen_trades.csv`
- `C:\Users\user\OneDrive\Desktop\fresh development\reports\strategy_reports\S4_all_trades.csv`
- `C:\Users\user\OneDrive\Desktop\fresh development\reports\experiments\runs\RUN-S4N-20261123-1948\results.json`
- `C:\GOLD_UNIFIED\tests\data\h4b_frozen_trades.csv`
- `C:\GOLD_UNIFIED\reports\h4pb_concurrency\trades.csv`
- `C:\GOLD_UNIFIED\registry\STRATEGY_REGISTRY.md`
- `C:\GOLD_UNIFIED\gold_unified\registry.py`
- `C:\GOLD_UNIFIED\config\demo_execution.toml`
- `C:\GOLD_UNIFIED\docs\PROJECT_REVIEW.md`
- `C:\GOLD_UNIFIED\docs\REPRODUCTION_REPORT.md`
- `C:\GOLD_UNIFIED\reports\h4pb_concurrency\REPORT.md`
- `C:\GOLD_UNIFIED\reports\demo\DEMO_DAILY_latest.md`
- `C:\GOLD_UNIFIED\work\repro_p6\backtest.py`
- `C:\GOLD_UNIFIED\data\gold\D1.parquet`
- `C:\Users\user\OneDrive\Desktop\scalping project\scalp_system\PHASE2_RESULTS.md`
- `C:\Users\user\OneDrive\Desktop\scalping project\scalp_system\PHASE2_PLAN.md`
- `C:\Users\user\OneDrive\Desktop\scalping project\research_v2\REPORT.md`
- `C:\Users\user\OneDrive\Desktop\scalping project\research_v2\forward\FROZEN_SPEC.md`
- `C:\Users\user\OneDrive\Desktop\scalping project\research_v2\forward\AMENDMENT_1.md`
- `C:\Users\user\OneDrive\Desktop\scalping project\research_v2\results\forward\state.json`
- `C:\Users\user\OneDrive\Desktop\scalping project\scalp_system\reports\forward_h4b\state.json`
- `C:\Users\user\OneDrive\Desktop\fresh development\STRATEGY_S4N.md`
- `C:\Users\user\OneDrive\Desktop\fresh development\RESEARCH_REPORT.md`
- `C:\GOLD_UNIFIED\data\ledger.db`
- `C:\GOLD_UNIFIED\data\demo_ledger.db`
- Also read for parameters and context: `legacy/p6/config.py`, `legacy/p6/versions.py`, `legacy/h4pb/strategies.py`, `adapters/s4_adapter.py`, `adapters/h4b_adapter.py`, `scalp_system/data/store/scalp.db` (read-only; holds no H4B trade list).
