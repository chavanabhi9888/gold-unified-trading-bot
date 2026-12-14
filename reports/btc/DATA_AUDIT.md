# BTCUSD data audit (read-only)

Source `data/btc/BTCUSD_*.parquet`, window from 2017-04-01. Server time (UTC+2 / UTC+3).

## H1 by year

|   time |   h1_bars | first   | last   |   low |   high |   median_spread_usd |   p95_spread_usd |   zero_spread_pct |   weekend_bars |
|-------:|----------:|:--------|:-------|------:|-------:|--------------------:|-----------------:|------------------:|---------------:|
|   2017 |      4319 | 04-18   | 12-29  |  1184 |  19384 |                14   |             61.1 |              35.3 |              1 |
|   2018 |      6094 | 01-02   | 12-31  |  3111 |  16852 |                60.1 |             75   |               0.7 |              1 |
|   2019 |      6185 | 01-02   | 12-31  |  3305 |  13810 |               126   |            126   |               0   |              1 |
|   2020 |      6217 | 01-02   | 12-31  |  3787 |  29249 |               126   |            126.6 |               0   |              0 |
|   2021 |      6227 | 01-04   | 12-31  | 27596 |  68978 |               128.2 |            131   |               0   |              0 |
|   2022 |      8472 | 01-03   | 12-31  | 15441 |  48206 |                32   |            127.5 |               0   |           2232 |
|   2023 |      8760 | 01-01   | 12-31  | 16448 |  44727 |                30.5 |             45.9 |               0   |           2520 |
|   2024 |      8784 | 01-01   | 12-31  | 38479 | 108312 |                92.8 |             95.1 |               0   |           2496 |
|   2025 |      8760 | 01-01   | 12-31  | 74470 | 126163 |                60   |             82   |               0   |           2496 |
|   2026 |      7893 | 01-01   | 11-25  | 55162 |  97925 |                50   |             50   |               0   |           2256 |

Hours present vs hours in the calendar span (24/7 would be ~100%): 2017: 70%, 2018: 70%, 2019: 71%, 2020: 71%, 2021: 72%, 2022: 97%, 2023: 100%, 2024: 100%, 2025: 100%, 2026: 100%

## Gaps

- M5: 1581 gaps longer than 3 bars; longest 4870 min at 2017-12-26 09:05:00; duplicates removed on load.
- H1: 259 gaps longer than 3 bars; longest 4920 min at 2017-12-26 09:00:00; duplicates removed on load.
- H4: 256 gaps longer than 3 bars; longest 5040 min at 2017-12-26 08:00:00; duplicates removed on load.

## Quality

- M5: largest bar-to-bar move 17.2% at 2021-01-04 00:05:00; bars with inconsistent OHLC: 0; zero tick volume: 21
- H1: largest bar-to-bar move 21.3% at 2020-03-13 04:00:00; bars with inconsistent OHLC: 0; zero tick volume: 1
- H4: largest bar-to-bar move 28.1% at 2020-03-13 00:00:00; bars with inconsistent OHLC: 0; zero tick volume: 0
- D1: largest bar-to-bar move 26.1% at 2020-03-12 00:00:00; bars with inconsistent OHLC: 0; zero tick volume: 0

## Benchmark (buy and hold, D1 closes)

Close 1,196 (2017-04-18) -> 59,874 (2026-11-24): x50.0.

- dev 2018-2022: +12%
- val 2023-2024: +466%
- test 2025-2026: -37%

## M15 ATR(14) in USD by year (median)

2017: 22.3, 2018: 32.8, 2019: 28.3, 2020: 39.2, 2021: 289.4, 2022: 109.7, 2023: 71.7, 2024: 215.0, 2025: 268.6, 2026: 197.2

For comparison the frozen P6 rules need 1.5 x ATR(14) <= MAX_SL = $15, i.e. ATR(14) <= $10 on M15.