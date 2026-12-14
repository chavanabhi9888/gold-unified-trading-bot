# Chosen rules per timeframe: reel strategy (2015-2022 only)

Method fixed first: `research/ema_pivot_reel/PLAN_filters.md`. Choose on 2015-2019, check once on 2020-2022. No 2023-2026 data was loaded.

## M1: NO USABLE RULE (best found, not for trading)

- Pivots: daily. Stop: crossover level. Target: first pivot level.
- Added conditions: none qualified
- Combinations tried: 19.

| | 2015-2019 plain | 2015-2019 chosen | 2020-2022 plain | **2020-2022 chosen** |
|---|---|---|---|---|
| trades | 12,495 | 12,495 | 7,769 | 7,769 |
| trades per week | 47.9 | 47.9 | 49.6 | 49.6 |
| win % | 18.2 | 18.2 | 21.5 | 21.5 |
| before costs $ | -136 | -136 | -444 | -444 |
| net $ | -7046 | -7046 | -4491 | -4491 |
| average $ | -0.564 | -0.564 | -0.578 | -0.578 |
| profit factor | 0.35 | 0.35 | 0.52 | 0.52 |
| largest fall $ | 7047 | 7047 | 4495 | 4495 |
| losses in a row | 43 | 43 | 34 | 34 |
| net without 10 best $ | -7163 | -7163 | -4738 | -4738 |
| BUY net $ | -3321 | -3321 | -2179 | -2179 |
| SELL net $ | -3725 | -3725 | -2312 | -2312 |
| middle planned risk $ | 1.03 | 1.03 | 1.46 | 1.46 |
| middle planned reward $ | 3.07 | 3.07 | 5.67 | 5.67 |
| target reached % | 12.6 | 12.6 | 14.5 | 14.5 |
| yearly net $ | {2015: -1382, 2016: -1545, 2017: -1693, 2018: -1255, 2019: -1171} | {2015: -1382, 2016: -1545, 2017: -1693, 2018: -1255, 2019: -1171} | {2020: -1978, 2021: -1454, 2022: -1060} | {2020: -1978, 2021: -1454, 2022: -1060} |

## M5: NO USABLE RULE (best found, not for trading)

- Pivots: daily. Stop: crossover level. Target: first pivot level.
- Added conditions: Signal candle volume above its 20-candle average
- Combinations tried: 33.

| | 2015-2019 plain | 2015-2019 chosen | 2020-2022 plain | **2020-2022 chosen** |
|---|---|---|---|---|
| trades | 2,485 | 1,584 | 1,639 | 1,120 |
| trades per week | 9.5 | 6.1 | 10.5 | 7.2 |
| win % | 29.5 | 33.2 | 31.2 | 33.1 |
| before costs $ | +31 | +117 | -64 | -123 |
| net $ | -1303 | -725 | -903 | -696 |
| average $ | -0.524 | -0.458 | -0.551 | -0.621 |
| profit factor | 0.56 | 0.64 | 0.70 | 0.68 |
| largest fall $ | 1304 | 730 | 906 | 696 |
| losses in a row | 19 | 21 | 14 | 15 |
| net without 10 best $ | -1427 | -842 | -1125 | -894 |
| BUY net $ | -712 | -389 | -528 | -386 |
| SELL net $ | -591 | -336 | -374 | -310 |
| middle planned risk $ | 1.72 | 1.92 | 2.60 | 2.92 |
| middle planned reward $ | 3.27 | 3.31 | 5.70 | 5.69 |
| target reached % | 24.3 | 27.1 | 26.5 | 29.0 |
| yearly net $ | {2015: -285, 2016: -351, 2017: -271, 2018: -184, 2019: -213} | {2015: -143, 2016: -213, 2017: -144, 2018: -124, 2019: -100} | {2020: -469, 2021: -315, 2022: -119} | {2020: -392, 2021: -198, 2022: -107} |

## M15: NO USABLE RULE (best found, not for trading)

- Pivots: daily. Stop: 10-candle high/low. Target: first pivot level.
- Added conditions: Higher chart agrees (close on the trade's side of its EMA55), No entries 13:00-16:00 UTC
- Combinations tried: 46.

| | 2015-2019 plain | 2015-2019 chosen | 2020-2022 plain | **2020-2022 chosen** |
|---|---|---|---|---|
| trades | 925 | 269 | 595 | 167 |
| trades per week | 3.5 | 1.0 | 3.8 | 1.1 |
| win % | 47.0 | 49.1 | 51.6 | 47.3 |
| before costs $ | -102 | +21 | -7 | -149 |
| net $ | -582 | -119 | -307 | -234 |
| average $ | -0.629 | -0.443 | -0.517 | -1.402 |
| profit factor | 0.61 | 0.74 | 0.80 | 0.58 |
| largest fall $ | 582 | 142 | 388 | 266 |
| losses in a row | 8 | 11 | 6 | 8 |
| net without 10 best $ | -673 | -195 | -506 | -343 |
| BUY net $ | -272 | -56 | -122 | -125 |
| SELL net $ | -310 | -63 | -186 | -109 |
| middle planned risk $ | 4.69 | 3.98 | 8.03 | 6.53 |
| middle planned reward $ | 3.15 | 3.36 | 5.62 | 6.51 |
| target reached % | 36.1 | 39.4 | 42.7 | 43.1 |
| yearly net $ | {2015: -135, 2016: -152, 2017: -119, 2018: -45, 2019: -131} | {2015: -18, 2016: -43, 2017: -31, 2018: -7, 2019: -20} | {2020: -114, 2021: -142, 2022: -52} | {2020: -130, 2021: -64, 2022: -40} |

## H1: NO USABLE RULE (best found, not for trading)

- Pivots: weekly. Stop: crossover level. Target: first pivot level.
- Added conditions: none qualified
- Combinations tried: 19.

| | 2015-2019 plain | 2015-2019 chosen | 2020-2022 plain | **2020-2022 chosen** |
|---|---|---|---|---|
| trades | 212 | 212 | 135 | 135 |
| trades per week | 0.8 | 0.8 | 0.9 | 0.9 |
| win % | 41.5 | 41.5 | 48.1 | 48.1 |
| before costs $ | +66 | +66 | +341 | +341 |
| net $ | -41 | -41 | +279 | +279 |
| average $ | -0.192 | -0.192 | +2.065 | +2.065 |
| profit factor | 0.93 | 0.93 | 1.52 | 1.52 |
| largest fall $ | 168 | 168 | 78 | 78 |
| losses in a row | 12 | 12 | 8 | 8 |
| net without 10 best $ | -194 | -194 | -14 | -14 |
| BUY net $ | +3 | +3 | +200 | +200 |
| SELL net $ | -43 | -43 | +79 | +79 |
| middle planned risk $ | 4.78 | 4.78 | 6.99 | 6.99 |
| middle planned reward $ | 8.00 | 8.00 | 13.95 | 13.95 |
| target reached % | 41.5 | 41.5 | 47.4 | 47.4 |
| yearly net $ | {2015: 26, 2016: -33, 2017: -25, 2018: -21, 2019: 12} | {2015: 26, 2016: -33, 2017: -25, 2018: -21, 2019: 12} | {2020: 138, 2021: -44, 2022: 185} | {2020: 138, 2021: -44, 2022: 185} |
## Checks (added after the run)
- Cutting the data at two points left earlier signals and all condition flags unchanged on M1, M5, M15 and H1; weekly pivots were also unchanged. No look-ahead found in these.
- The plain M5 starting point adds up to -$2,206 for 2015-2022, the same as the main version in `REPORT.md`.
- The filtered versions were not rebuilt by separate code.
