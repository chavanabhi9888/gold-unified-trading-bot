# Yesterday high/low break filter: independent validation

READ-ONLY. Method and verdict rules: methodology.md (written before the run). No MT5 connection, no bot / config / approval change.

## Q1. Continuation after a confirmed break

Continuation = within 60 min of the confirming 5m close, price goes 0.25 x daily ATR further in the break direction (from that close) before going 0.25 x daily ATR against it. A random walk gives ~50%.

| Period | Events | Up | Down | Continuation, all (95% CI) | Up | Down | No resolution in 60 min | Closed back inside within 60 min | Mean move after 60 min (daily ATR) |
|---|---|---|---|---|---|---|---|---|---|
| DEV 2015-19 | 1070 | 542 | 528 | 61.1% (55.3-66.5) | 63.2% (54.5-71.1) | 59.4% (51.6-66.7) | 785 (73%) | 63% | +0.003 |
| OOS 2020-22 | 677 | 362 | 315 | 51.1% (43.9-58.3) | 57.0% (46.0-67.3) | 46.6% (37.3-56.2) | 495 (73%) | 68% | -0.006 |
| Recent XM Sep-Dec 2026 | 52 | 19 | 33 | 60.0% (31.3-83.2) | 80.0% (37.6-96.4) | 40.0% (11.8-76.9) | 42 (81%) | 71% | +0.003 |
| Recent Standard Jul-Dec 2026 (M5 resolution) | 88 | 39 | 49 | 45.5% (26.9-65.3) | 54.5% (28.0-78.7) | 36.4% (15.2-64.6) | 66 (75%) | 75% | -0.014 |

Sensitivity (2015-22, continuation rate):

| Barrier k | 30 min | 60 min | 120 min |
|---|---|---|---|
| 0.1 x daily ATR | 53.1% (50.1-56.0) | 51.3% (48.7-53.9) | 50.5% (48.1-52.9) |
| 0.25 x daily ATR | 64.3% (58.5-69.8) | 57.2% (52.6-61.6) | 53.1% (49.5-56.6) |
| 0.5 x daily ATR | 60.0% (47.4-71.4) | 61.3% (52.0-69.8) | 57.3% (50.3-64.0) |

Earlier study's definition (barriers from the LEVEL, not from the close): 76.5% (72.8-79.9) over all 2015-22 events. This reproduces the earlier '76%' (that study also measured from the level, for breaks whose 5m candle closed beyond it). Measured from the level, part of the move is already done at the close, so it overstates what is still available after confirmation.
Gap-open days (day opened outside yesterday's whole range): 7 of 1747 events. Days with both an up and a down event: 318 events.

## Q3. Breakout strength (close beyond the level / 5m ATR; bins = DEV terciles)

Bins: small < 0.35, moderate 0.35-0.95, strong > 0.95 x 5m ATR.

| strength_bin | DEV 2015-19 | OOS 2020-22 | Recent XM Sep-Dec 2026 |
|---|---|---|---|
| small | 58.9% (48.6-68.5), n=90 | 49.1% (36.4-61.9), n=55 | 66.7% (20.8-93.9), n=3 |
| moderate | 59.3% (48.4-69.3), n=81 | 50.0% (37.3-62.7), n=56 | 75.0% (30.1-95.4), n=4 |
| strong | 64.0% (54.9-72.3), n=114 | 53.5% (42.0-64.6), n=71 | 33.3% (6.1-79.2), n=3 |

## Q4. Market conditions

Volatility = yesterday's daily ATR / its 100-day median; DEV terciles 0.92 / 1.02. Trend = yesterday's daily ADX(14).

| vol_bin | DEV 2015-19 | OOS 2020-22 | Recent XM Sep-Dec 2026 |
|---|---|---|---|
| low vol | 59.6% (49.7-68.7), n=99 | 51.2% (40.5-61.9), n=80 | -, n=0 |
| mid vol | 61.3% (51.1-70.6), n=93 | 43.2% (29.7-57.8), n=44 | -, n=0 |
| high vol | 62.4% (52.2-71.5), n=93 | 56.9% (44.1-68.8), n=58 | -, n=0 |

| trend_bin | DEV 2015-19 | OOS 2020-22 | Recent XM Sep-Dec 2026 |
|---|---|---|---|
| sideways ADX<20 | 63.2% (53.1-72.2), n=95 | 40.0% (29.0-52.1), n=65 | -, n=0 |
| mixed 20-25 | 57.4% (44.9-69.0), n=61 | 66.7% (48.8-80.8), n=30 | -, n=0 |
| trending ADX>=25 | 61.2% (52.6-69.2), n=129 | 54.0% (43.6-64.1), n=87 | 62.5% (30.6-86.3), n=8 |

| session | DEV 2015-19 | OOS 2020-22 | Recent XM Sep-Dec 2026 |
|---|---|---|---|
| Asia | 66.7% (53.7-77.5), n=57 | 62.2% (46.1-75.9), n=37 | 57.1% (25.0-84.2), n=7 |
| London | 63.0% (49.6-74.6), n=54 | 44.7% (30.1-60.3), n=38 | -, n=0 |
| New York | 58.6% (51.2-65.7), n=174 | 49.5% (40.2-58.9), n=107 | 66.7% (20.8-93.9), n=3 |

## Q2 / Q5. Level bounce replay by block duration

Live bounce.py rules, pivot levels (no owner-level history before 8 Dec 2026). 2015-22 prices x 2.752 so the fixed-dollar rules meet today's swing sizes; costs = spread 0.26 + stop slippage. Change = filtered net - unfiltered net (full replay: a blocked signal frees the bot for later signals). CI = day bootstrap 95%.

### Slippage 0.12

| Period | Block min | Trades (base -> filter) | Removed: losers / $ avoided | Removed: winners / $ missed | Added later (net $) | Net base | Net filter | Change (95% CI) | Max DD base -> filter |
|---|---|---|---|---|---|---|---|---|---|
| DEV 2015-19 | 15 | 3366 -> 3357 | 22 / 184.6 | 11 / 115.7 | 24 (-22.1) | -2248.9 | -2202.2 | +46.8 (-45.6 to +143.5) | 2372.1 -> 2318.0 |
| DEV 2015-19 | 30 | 3366 -> 3349 | 48 / 408.0 | 36 / 390.4 | 67 (+57.1) | -2248.9 | -2174.3 | +74.6 (-115.8 to +246.7) | 2372.1 -> 2305.6 |
| DEV 2015-19 | 45 | 3366 -> 3339 | 73 / 597.9 | 61 / 550.4 | 107 (-27.6) | -2248.9 | -2229.0 | +19.9 (-214.1 to +234.6) | 2372.1 -> 2349.0 |
| DEV 2015-19 | 60 | 3366 -> 3332 | 95 / 786.2 | 78 / 656.5 | 139 (+11.5) | -2248.9 | -2107.8 | +141.2 (-136.9 to +422.0) | 2372.1 -> 2229.9 |
| DEV 2015-19 | 90 | 3366 -> 3312 | 123 / 996.7 | 103 / 899.0 | 172 (-65.3) | -2248.9 | -2216.5 | +32.4 (-310.5 to +391.2) | 2372.1 -> 2325.0 |
| DEV 2015-19 | 120 | 3366 -> 3295 | 152 / 1251.1 | 129 / 1110.6 | 210 (-239.6) | -2248.9 | -2348.1 | -99.1 (-502.1 to +314.7) | 2372.1 -> 2456.5 |
| OOS 2020-22 | 15 | 2424 -> 2423 | 8 / 77.4 | 6 / 102.4 | 13 (-84.1) | -2092.4 | -2201.6 | -109.2 (-297.2 to +27.6) | 2393.3 -> 2502.4 |
| OOS 2020-22 | 30 | 2424 -> 2407 | 35 / 328.0 | 26 / 320.0 | 44 (-5.4) | -2092.4 | -2089.8 | +2.6 (-298.1 to +325.0) | 2393.3 -> 2375.5 |
| OOS 2020-22 | 45 | 2424 -> 2399 | 55 / 517.7 | 42 / 434.8 | 72 (-51.9) | -2092.4 | -2061.4 | +31.0 (-283.1 to +339.6) | 2393.3 -> 2347.1 |
| OOS 2020-22 | 60 | 2424 -> 2390 | 70 / 629.2 | 58 / 589.9 | 94 (-60.6) | -2092.4 | -2113.7 | -21.3 (-369.9 to +324.3) | 2393.3 -> 2404.0 |
| OOS 2020-22 | 90 | 2424 -> 2373 | 88 / 796.0 | 73 / 705.2 | 110 (-72.3) | -2092.4 | -2073.9 | +18.5 (-341.0 to +402.2) | 2393.3 -> 2357.2 |
| OOS 2020-22 | 120 | 2424 -> 2363 | 102 / 921.2 | 87 / 825.1 | 128 (-120.2) | -2092.4 | -2116.4 | -24.0 (-415.4 to +364.5) | 2393.3 -> 2392.2 |
| 2015-22 all | 15 | 5790 -> 5780 | 30 / 262.0 | 17 / 218.1 | 37 (-106.2) | -4341.4 | -4403.7 | -62.4 (-285.9 to +110.2) | 4694.1 -> 4749.1 |
| 2015-22 all | 30 | 5790 -> 5756 | 83 / 736.0 | 62 / 710.4 | 111 (+51.6) | -4341.4 | -4264.1 | +77.2 (-276.4 to +416.2) | 4694.1 -> 4594.3 |
| 2015-22 all | 45 | 5790 -> 5738 | 128 / 1115.6 | 103 / 985.2 | 179 (-79.5) | -4341.4 | -4290.4 | +51.0 (-349.6 to +444.0) | 4694.1 -> 4624.8 |
| 2015-22 all | 60 | 5790 -> 5722 | 165 / 1415.4 | 136 / 1246.4 | 233 (-49.1) | -4341.4 | -4221.5 | +119.9 (-325.8 to +585.4) | 4694.1 -> 4560.3 |
| 2015-22 all | 90 | 5790 -> 5685 | 211 / 1792.7 | 176 / 1604.1 | 282 (-137.6) | -4341.4 | -4290.4 | +51.0 (-452.9 to +575.2) | 4694.1 -> 4618.2 |
| 2015-22 all | 120 | 5790 -> 5658 | 254 / 2172.3 | 216 / 1935.7 | 338 (-359.8) | -4341.4 | -4464.5 | -123.2 (-704.3 to +440.3) | 4694.1 -> 4784.7 |
| Recent pivots Sep-Dec 2026 (discovery) | 15 | 232 -> 232 | 0 / 0.0 | 0 / 0.0 | 0 (+0.0) | -42.5 | -42.5 | +0.0 (+0.0 to +0.0) | 310.6 -> 310.6 |
| Recent pivots Sep-Dec 2026 (discovery) | 30 | 232 -> 231 | 3 / 30.4 | 2 / 16.6 | 4 (-40.5) | -42.5 | -69.2 | -26.7 (-74.4 to +20.2) | 310.6 -> 326.5 |
| Recent pivots Sep-Dec 2026 (discovery) | 45 | 232 -> 230 | 4 / 40.5 | 2 / 16.6 | 4 (-40.5) | -42.5 | -59.1 | -16.6 (-74.4 to +30.4) | 310.6 -> 326.5 |
| Recent pivots Sep-Dec 2026 (discovery) | 60 | 232 -> 228 | 7 / 70.4 | 3 / 21.6 | 6 (-13.2) | -42.5 | -6.8 | +35.6 (-42.6 to +129.3) | 310.6 -> 295.1 |
| Recent pivots Sep-Dec 2026 (discovery) | 90 | 232 -> 226 | 10 / 100.3 | 5 / 54.8 | 9 (-43.0) | -42.5 | -40.0 | +2.5 (-114.6 to +115.2) | 310.6 -> 285.0 |
| Recent pivots Sep-Dec 2026 (discovery) | 120 | 232 -> 224 | 12 / 119.7 | 7 / 75.2 | 11 (-2.8) | -42.5 | -0.8 | +41.7 (-94.3 to +175.1) | 310.6 -> 274.9 |
| Owner levels 8-11 Dec 2026 | 15 | 9 -> 9 | 0 / 0.0 | 0 / 0.0 | 0 (+0.0) | -0.9 | -0.9 | +0.0 (+0.0 to +0.0) | 40.5 -> 40.5 |
| Owner levels 8-11 Dec 2026 | 30 | 9 -> 9 | 0 / -0.0 | 1 / 8.5 | 1 (+7.6) | -0.9 | -1.8 | -0.9 (-2.8 to +0.0) | 40.5 -> 40.5 |
| Owner levels 8-11 Dec 2026 | 45 | 9 -> 9 | 0 / -0.0 | 1 / 8.5 | 1 (+5.8) | -0.9 | -3.6 | -2.8 (-8.3 to +0.0) | 40.5 -> 34.7 |
| Owner levels 8-11 Dec 2026 | 60 | 9 -> 9 | 0 / -0.0 | 1 / 8.5 | 1 (+5.8) | -0.9 | -3.6 | -2.8 (-8.3 to +0.0) | 40.5 -> 34.7 |
| Owner levels 8-11 Dec 2026 | 90 | 9 -> 9 | 0 / -0.0 | 1 / 8.5 | 1 (+5.8) | -0.9 | -3.6 | -2.8 (-8.3 to +0.0) | 40.5 -> 34.7 |
| Owner levels 8-11 Dec 2026 | 120 | 9 -> 9 | 0 / -0.0 | 1 / 8.5 | 1 (+5.8) | -0.9 | -3.6 | -2.8 (-8.3 to +0.0) | 40.5 -> 34.7 |

### Slippage 0.3

| Period | Block min | Trades (base -> filter) | Removed: losers / $ avoided | Removed: winners / $ missed | Added later (net $) | Net base | Net filter | Change (95% CI) | Max DD base -> filter |
|---|---|---|---|---|---|---|---|---|---|
| DEV 2015-19 | 15 | 3366 -> 3357 | 22 / 188.5 | 11 / 114.2 | 24 (-25.7) | -2810.7 | -2762.1 | +48.6 (-47.7 to +148.9) | 2919.0 -> 2870.4 |
| DEV 2015-19 | 30 | 3366 -> 3349 | 48 / 416.6 | 36 / 385.4 | 67 (+47.0) | -2810.7 | -2732.5 | +78.2 (-107.0 to +255.4) | 2919.0 -> 2840.7 |
| DEV 2015-19 | 45 | 3366 -> 3339 | 73 / 611.0 | 61 / 541.7 | 107 (-45.4) | -2810.7 | -2786.8 | +23.9 (-193.2 to +254.4) | 2919.0 -> 2895.1 |
| DEV 2015-19 | 60 | 3366 -> 3332 | 95 / 803.3 | 78 / 645.2 | 139 (-11.5) | -2810.7 | -2664.2 | +146.6 (-144.0 to +432.2) | 2919.0 -> 2772.4 |
| DEV 2015-19 | 90 | 3366 -> 3312 | 123 / 1018.8 | 103 / 883.9 | 172 (-94.1) | -2810.7 | -2769.8 | +40.9 (-301.5 to +366.4) | 2919.0 -> 2872.1 |
| DEV 2015-19 | 120 | 3366 -> 3295 | 152 / 1278.5 | 129 / 1091.9 | 210 (-274.4) | -2810.7 | -2898.5 | -87.8 (-524.0 to +327.6) | 2919.0 -> 3000.8 |
| OOS 2020-22 | 15 | 2424 -> 2423 | 8 / 78.8 | 6 / 101.5 | 13 (-86.5) | -2511.5 | -2620.6 | -109.2 (-315.6 to +24.0) | 2784.6 -> 2893.7 |
| OOS 2020-22 | 30 | 2424 -> 2407 | 35 / 334.2 | 26 / 316.2 | 44 (-13.0) | -2511.5 | -2506.5 | +5.0 (-284.1 to +325.5) | 2784.6 -> 2765.0 |
| OOS 2020-22 | 45 | 2424 -> 2399 | 55 / 527.4 | 42 / 428.5 | 72 (-64.3) | -2511.5 | -2476.8 | +34.6 (-303.4 to +377.3) | 2784.6 -> 2735.3 |
| OOS 2020-22 | 60 | 2424 -> 2390 | 70 / 641.4 | 58 / 581.3 | 94 (-76.4) | -2511.5 | -2527.7 | -16.3 (-390.8 to +336.1) | 2784.6 -> 2791.1 |
| OOS 2020-22 | 90 | 2424 -> 2373 | 88 / 811.3 | 73 / 694.0 | 110 (-90.7) | -2511.5 | -2484.8 | +26.6 (-342.7 to +399.2) | 2784.6 -> 2741.5 |
| OOS 2020-22 | 120 | 2424 -> 2363 | 102 / 939.0 | 87 / 811.7 | 128 (-141.6) | -2511.5 | -2525.8 | -14.3 (-398.8 to +365.8) | 2784.6 -> 2775.0 |
| 2015-22 all | 15 | 5790 -> 5780 | 30 / 267.4 | 17 / 215.8 | 37 (-112.2) | -5322.2 | -5382.8 | -60.6 (-284.2 to +114.6) | 5639.8 -> 5700.3 |
| 2015-22 all | 30 | 5790 -> 5756 | 83 / 750.8 | 62 / 701.6 | 111 (+34.0) | -5322.2 | -5239.0 | +83.2 (-269.8 to +428.8) | 5639.8 -> 5542.0 |
| 2015-22 all | 45 | 5790 -> 5738 | 128 / 1138.4 | 103 / 970.2 | 179 (-109.7) | -5322.2 | -5263.7 | +58.5 (-343.3 to +434.9) | 5639.8 -> 5566.6 |
| 2015-22 all | 60 | 5790 -> 5722 | 165 / 1444.7 | 136 / 1226.4 | 233 (-88.0) | -5322.2 | -5191.9 | +130.3 (-318.8 to +588.3) | 5639.8 -> 5499.8 |
| 2015-22 all | 90 | 5790 -> 5685 | 211 / 1830.1 | 176 / 1577.9 | 282 (-184.7) | -5322.2 | -5254.7 | +67.5 (-439.4 to +581.3) | 5639.8 -> 5555.8 |
| 2015-22 all | 120 | 5790 -> 5658 | 254 / 2217.5 | 216 / 1903.6 | 338 (-415.9) | -5322.2 | -5424.3 | -102.1 (-649.5 to +455.0) | 5639.8 -> 5718.0 |
| Recent pivots Sep-Dec 2026 (discovery) | 15 | 232 -> 232 | 0 / 0.0 | 0 / 0.0 | 0 (+0.0) | -82.1 | -82.1 | +0.0 (+0.0 to +0.0) | 324.4 -> 324.4 |
| Recent pivots Sep-Dec 2026 (discovery) | 30 | 232 -> 231 | 3 / 30.9 | 2 / 16.2 | 4 (-41.2) | -82.1 | -108.6 | -26.5 (-74.2 to +20.2) | 324.4 -> 340.3 |
| Recent pivots Sep-Dec 2026 (discovery) | 45 | 232 -> 230 | 4 / 41.2 | 2 / 16.2 | 4 (-41.2) | -82.1 | -98.3 | -16.2 (-69.0 to +30.9) | 324.4 -> 340.3 |
| Recent pivots Sep-Dec 2026 (discovery) | 60 | 232 -> 228 | 7 / 71.7 | 3 / 21.0 | 6 (-14.1) | -82.1 | -45.5 | +36.5 (-39.3 to +128.3) | 324.4 -> 308.8 |
| Recent pivots Sep-Dec 2026 (discovery) | 90 | 232 -> 226 | 10 / 102.1 | 5 / 53.9 | 9 (-44.4) | -82.1 | -78.3 | +3.7 (-108.1 to +108.9) | 324.4 -> 298.5 |
| Recent pivots Sep-Dec 2026 (discovery) | 120 | 232 -> 224 | 12 / 121.9 | 7 / 74.0 | 11 (-4.6) | -82.1 | -38.8 | +43.3 (-91.8 to +175.4) | 324.4 -> 288.2 |
| Owner levels 8-11 Dec 2026 | 15 | 9 -> 9 | 0 / 0.0 | 0 / 0.0 | 0 (+0.0) | -2.3 | -2.3 | +0.0 (+0.0 to +0.0) | 41.2 -> 41.2 |
| Owner levels 8-11 Dec 2026 | 30 | 9 -> 9 | 0 / -0.0 | 1 / 8.4 | 1 (+7.4) | -2.3 | -3.3 | -0.9 (-2.8 to +0.0) | 41.2 -> 41.2 |
| Owner levels 8-11 Dec 2026 | 45 | 9 -> 9 | 0 / -0.0 | 1 / 8.4 | 1 (+5.6) | -2.3 | -5.1 | -2.8 (-8.3 to +0.0) | 41.2 -> 35.9 |
| Owner levels 8-11 Dec 2026 | 60 | 9 -> 9 | 0 / -0.0 | 1 / 8.4 | 1 (+5.6) | -2.3 | -5.1 | -2.8 (-8.3 to +0.0) | 41.2 -> 35.9 |
| Owner levels 8-11 Dec 2026 | 90 | 9 -> 9 | 0 / -0.0 | 1 / 8.4 | 1 (+5.6) | -2.3 | -5.1 | -2.8 (-8.3 to +0.0) | 41.2 -> 35.9 |
| Owner levels 8-11 Dec 2026 | 120 | 9 -> 9 | 0 / -0.0 | 1 / 8.4 | 1 (+5.6) | -2.3 | -5.1 | -2.8 (-8.3 to +0.0) | 41.2 -> 35.9 |

### BUY vs SELL (signals removed by the filter, slippage 0.12)

| Period | Block min | Removed BUY (net $) | Removed SELL (net $) | BUY net base -> filter | SELL net base -> filter |
|---|---|---|---|---|---|
| DEV 2015-19 | 15 | 17 (-13.5) | 16 (-55.4) | -849.9 -> -839.8 | -1399.0 -> -1362.4 |
| DEV 2015-19 | 30 | 42 (+39.3) | 42 (-56.9) | -849.9 -> -840.0 | -1399.0 -> -1334.3 |
| DEV 2015-19 | 45 | 66 (+41.4) | 68 (-88.9) | -849.9 -> -852.8 | -1399.0 -> -1376.2 |
| DEV 2015-19 | 60 | 85 (+34.8) | 88 (-164.5) | -849.9 -> -783.7 | -1399.0 -> -1324.1 |
| DEV 2015-19 | 90 | 117 (+44.1) | 109 (-141.8) | -849.9 -> -795.1 | -1399.0 -> -1421.4 |
| DEV 2015-19 | 120 | 144 (+62.7) | 137 (-203.2) | -849.9 -> -867.7 | -1399.0 -> -1480.4 |
| OOS 2020-22 | 15 | 7 (+58.2) | 7 (-33.2) | -942.7 -> -1023.7 | -1149.7 -> -1177.9 |
| OOS 2020-22 | 30 | 31 (+50.5) | 30 (-58.5) | -942.7 -> -943.4 | -1149.7 -> -1146.4 |
| OOS 2020-22 | 45 | 44 (+9.8) | 53 (-92.7) | -942.7 -> -955.5 | -1149.7 -> -1105.9 |
| OOS 2020-22 | 60 | 59 (-12.1) | 69 (-27.2) | -942.7 -> -882.0 | -1149.7 -> -1231.7 |
| OOS 2020-22 | 90 | 76 (-41.0) | 85 (-49.9) | -942.7 -> -821.9 | -1149.7 -> -1252.0 |
| OOS 2020-22 | 120 | 91 (-57.0) | 98 (-39.1) | -942.7 -> -873.4 | -1149.7 -> -1243.0 |
| 2015-22 all | 15 | 24 (+44.7) | 23 (-88.6) | -1792.6 -> -1863.5 | -2548.8 -> -2540.3 |
| 2015-22 all | 30 | 73 (+89.8) | 72 (-115.4) | -1792.6 -> -1783.4 | -2548.8 -> -2480.8 |
| 2015-22 all | 45 | 110 (+51.2) | 121 (-181.6) | -1792.6 -> -1808.3 | -2548.8 -> -2482.1 |
| 2015-22 all | 60 | 144 (+22.7) | 157 (-191.7) | -1792.6 -> -1665.7 | -2548.8 -> -2555.8 |
| 2015-22 all | 90 | 193 (+3.1) | 194 (-191.6) | -1792.6 -> -1617.0 | -2548.8 -> -2673.4 |
| 2015-22 all | 120 | 235 (+5.7) | 235 (-242.3) | -1792.6 -> -1741.1 | -2548.8 -> -2723.4 |
| Recent pivots Sep-Dec 2026 (discovery) | 15 | 0 (+0.0) | 0 (+0.0) | -15.3 -> -15.3 | -27.2 -> -27.2 |
| Recent pivots Sep-Dec 2026 (discovery) | 30 | 2 (+16.6) | 3 (-30.4) | -15.3 -> -42.0 | -27.2 -> -27.2 |
| Recent pivots Sep-Dec 2026 (discovery) | 45 | 2 (+16.6) | 4 (-40.5) | -15.3 -> -42.0 | -27.2 -> -17.1 |
| Recent pivots Sep-Dec 2026 (discovery) | 60 | 6 (-8.4) | 4 (-40.5) | -15.3 -> -11.0 | -27.2 -> +4.2 |
| Recent pivots Sep-Dec 2026 (discovery) | 90 | 7 (-18.0) | 8 (-27.5) | -15.3 -> -21.0 | -27.2 -> -18.9 |
| Recent pivots Sep-Dec 2026 (discovery) | 120 | 11 (-17.0) | 8 (-27.5) | -15.3 -> -1.2 | -27.2 -> +0.4 |

Note: a removed BUY is a BUY blocked by a fresh DOWN break; a removed SELL is a SELL blocked by a fresh UP break.

## Verdict (rules in methodology.md section 6)

- Event part E (CI lower bound > 50% for up and down, DEV and OOS): does NOT hold.
- 60-min filter change > 0 in DEV and OOS at both slippages: no (DEV +141.2 / +146.6, OOS -21.3 / -16.3).
- 2015-22 change CI above 0 at both slippages: no (0.12: -325.8 to +585.4; 0.30: -318.8 to +588.3).
- Removed BUY and removed SELL both net losers over 2015-22: no (BUY +22.7, SELL -191.7).

**VERDICT: INCONCLUSIVE**

## Limitations

- No real liquidity data: MT5 gold CFD has no order book and only tick volume. "Stops beyond yesterday's high/low" is the hypothesis, never observed.
- Level bounce trades the owner's typed levels, which exist only from 8 Dec 2026 (9 trades). All long tests use daily pivots as stand-in levels, so they test the filter's mechanics, not the owner's levels.
- 2015-22 prices were scaled x 2.752 to meet the bot's fixed-dollar rules; real 2015-22 spreads and today's volatility are not the same.
- M1 candles, not ticks: when stop and target fall in the same minute the worse case is assumed. The 25% drift check, Friday close and real fills are not simulated. The temporary trailing freeze is not applied.
- The recent Sep-Dec 2026 period is where the filter was first found (discovery), so it is not independent evidence. Recent XM data is too short for the volatility / ADX bins (n=0 or tiny).
- Events are one up and one down per day at most; 318 events share a day with an event in the other direction. Confidence intervals for $ changes resample whole days.
- "Closed back inside within 60 minutes" is high (63-75%) because any later 5m close at or inside the level counts, even after a continuation.
