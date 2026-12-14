# Pattern learning on M1 EMA 9/21 crosses (2015-2022)

Method fixed first: `research/ma_learn_m1/PLAN.md`. No 2023-2026 data was loaded. Dollars at 0.01 lot.

67 facts per cross. Crosses: learn (2015-2018) 67,475, choose (2019) 16,593, check (2020-2022) 51,210.

## How far price moved within 60 candles of a cross (learn years, in ATR)

| | 25% of crosses | middle | 75% |
|---|---|---|---|
| best move in the cross direction | 1.63 | 3.67 | 6.93 |
| worst move against | 1.74 | 3.68 | 6.87 |

Of the 47,250 crosses that moved 2 ATR the right way, before getting there they went against by: middle 1.07 ATR, 75% within 2.31, 90% within 4.00.
Crosses that reached 2 ATR at all: 70.0%.

## Every stop / target pair on ALL crosses, no spread (each cross on its own)

| stop x ATR | target x ATR | learn win % | learn avg $ | check win % | check avg $ |
|---|---|---|---|---|---|
| 1 | 1 | 48.4 | -0.010 | 47.7 | -0.030 |
| 1 | 1.5 | 39.7 | -0.004 | 38.6 | -0.028 |
| 1 | 2 | 33.6 | -0.000 | 32.4 | -0.026 |
| 1 | 3 | 25.7 | +0.003 | 24.8 | -0.022 |
| 1 | 4 | 21.3 | +0.005 | 20.2 | -0.027 |
| 1.5 | 1 | 58.1 | -0.014 | 57.8 | -0.033 |
| 1.5 | 1.5 | 49.2 | -0.008 | 48.4 | -0.033 |
| 1.5 | 2 | 42.8 | -0.003 | 41.7 | -0.030 |
| 1.5 | 3 | 33.9 | +0.000 | 33.0 | -0.027 |
| 1.5 | 4 | 28.8 | +0.003 | 27.6 | -0.036 |
| 2 | 1 | 64.7 | -0.015 | 64.4 | -0.039 |
| 2 | 1.5 | 56.1 | -0.009 | 55.3 | -0.039 |
| 2 | 2 | 49.6 | -0.005 | 48.7 | -0.036 |
| 2 | 3 | 40.4 | -0.000 | 39.7 | -0.032 |
| 2 | 4 | 35.0 | +0.004 | 34.0 | -0.043 |
| 3 | 1 | 73.1 | -0.017 | 72.8 | -0.045 |
| 3 | 1.5 | 65.3 | -0.011 | 64.7 | -0.043 |
| 3 | 2 | 59.1 | -0.006 | 58.4 | -0.037 |
| 3 | 3 | 49.8 | -0.001 | 49.2 | -0.032 |
| 3 | 4 | 44.2 | +0.003 | 43.5 | -0.039 |

## Choice made on 2019 (no spread)

- Chosen: stop **3 x ATR**, target **3 x ATR**, top **2%** of predictions (cut-off 0.2476), time limit 60 candles.
- Learn years: 1,270 trades, average $+0.330. 2019: 313 trades, average $+0.185, win 58.8%.
- Candidates with a positive 2019 average: 55 of 79 eligible.

Ten best on 2019:

|   sl |   tp |   frac |   trades_learn |   avg_learn |   trades_2019 |   avg_2019 |   win_2019 |
|-----:|-----:|-------:|---------------:|------------:|--------------:|-----------:|-----------:|
|  3   |    3 |   0.02 |           1270 |       0.33  |           313 |      0.185 |     58.786 |
|  3   |    3 |   0.05 |           3056 |       0.272 |           772 |      0.115 |     54.663 |
|  1.5 |    3 |   0.02 |           1309 |       0.213 |           413 |      0.103 |     41.646 |
|  2   |    3 |   0.02 |           1279 |       0.278 |           443 |      0.102 |     46.501 |
|  3   |    2 |   0.05 |           3161 |       0.195 |           739 |      0.091 |     62.246 |
|  3   |    3 |   0.1  |           5819 |       0.239 |          1480 |      0.082 |     53.919 |
|  1.5 |    2 |   0.02 |           1317 |       0.156 |           398 |      0.071 |     47.739 |
|  3   |    4 |   0.1  |           5498 |       0.248 |          1378 |      0.07  |     47.823 |
|  1.5 |    3 |   0.05 |           3224 |       0.188 |          1061 |      0.07  |     39.491 |
|  2   |    3 |   0.05 |           3093 |       0.253 |          1047 |      0.067 |     43.266 |

## FINAL CHECK 2020-2022 (run once)

### Pattern exists without spread: **NOT SHOWN**. Tradeable with real costs: **NO**.

| | chosen patterns, NO spread | chosen patterns, REAL costs | all crosses, no spread | all crosses, real costs |
|---|---|---|---|---|
| trades | 1701 | 1745 | 22966 | 28818 |
| win % | 49.5 | 36.2 | 49.0 | 30.2 |
| average per trade $ | -0.035 | -0.588 | -0.046 | -0.58 |
| 95% low | -0.13 | -0.755 | -0.082 | -0.669 |
| 95% high | 0.057 | -0.43 | -0.01 | -0.508 |
| total $ | -59 | -1026 | -1050 | -16719 |
| profit factor | 0.97 | 0.58 | 0.95 | 0.48 |
| largest fall $ | 125 | 1033 | 1159 | 16722 |
| by year $ | {2020: 32, 2021: -5, 2022: -86} | {2020: -497, 2021: -228, 2022: -301} | {2020: -497, 2021: -343, 2022: -210} | {2020: -6838, 2021: -5363, 2022: -4518} |

Random picks of the same number of check crosses (no spread, each on its own, 5,000 draws): middle $-0.032, 95th percentile $+0.043; the chosen patterns average $-0.035.
Average cost per chosen trade: about $0.553.

## What the chosen model used most

| fact | share of its splitting | middle value: taken | middle value: all |
|---|---|---|---|
| server hour | 6.6% | +13.43 | +12.28 |
| EMA50 slope over 30 | 4.3% | -1.37 | -0.61 |
| ATR dollars | 4.3% | +0.64 | +0.48 |
| H1 EMA21 slope | 3.5% | -0.31 | -0.01 |
| 5-candle volume against 60 | 3.5% | +1.07 | +0.95 |
| volume against 20 average | 3.3% | +1.02 | +1.00 |
| M15 last candle direction | 2.9% | -0.10 | -0.11 |
| room to the 240-candle extreme ahead | 2.8% | +9.36 | +7.31 |
| move over 20 in trade direction | 2.2% | +0.78 | +0.76 |
| gap between 9 and 21 | 2.1% | +0.05 | +0.05 |
| cross candle: wick against the trade | 2.1% | +0.28 | +0.15 |
| 1 before: body in trade direction | 2.0% | +0.38 | +0.36 |

## One readable 3-level tree (same stop and target; learned on 2015-2018; values in ATR units, no spread)

| pattern | learn crosses | learn avg ATR | check crosses | check avg ATR | check avg $ |
|---|---|---|---|---|---|
| server hour <= 23.20 AND EMA50 slope over 30 <= 1.04 AND 5-candle volume against 60 <= 0.86 | 21,821 | -0.041 | 12,683 | +0.009 | +0.000 |
| server hour <= 23.20 AND EMA50 slope over 30 <= 1.04 AND 5-candle volume against 60 > 0.86 | 31,355 | +0.067 | 28,041 | -0.072 | -0.046 |
| server hour <= 23.20 AND EMA50 slope over 30 > 1.04 AND EMA200 slope over 30 <= 0.54 | 3,005 | -0.273 | 2,140 | -0.192 | -0.098 |
| server hour <= 23.20 AND EMA50 slope over 30 > 1.04 AND EMA200 slope over 30 > 0.54 | 9,189 | -0.078 | 6,810 | +0.003 | -0.013 |
| server hour > 23.20 | 2,105 | -0.387 | 1,536 | -0.296 | -0.051 |

## Limits

- 'No spread' results cannot be earned: every real trade pays spread and usually slippage.
- 2015-2022 was used by earlier studies. 80 candidates were compared on 2019. M1 candles hide the order of prices inside a minute (stop first).
- The model is many small trees; it cannot be written as a few chart rules. The 3-level tree is only a readable summary and is not the chosen model.
## Checks (added after the run)
- All 1,701 no-spread trades of the final check rebuilt with a separate candle-by-candle loop (cross, entry, stop, target, 60-candle limit): 0 mismatches. The real-cost trades and the model training were not rebuilt separately.
- Facts computed on only the first half of the data were identical to those from all data: no look-ahead found in them.
- The divide-by-zero warnings during the run came from the one readable tree (no smoothing term) on empty bins; those splits are excluded by the minimum-leaf rule.
