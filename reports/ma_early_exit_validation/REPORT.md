# MA 1m early loss exit: historical validation on real MT5 ticks (read-only)

Method and the verdict rule were written before the run: `methodology.md` (same folder). Code: `research/ma_early_exit_validation/study.py`. **Nothing in the bot, configuration, strategy parameters, approval files, live folder or any order was modified, placed or generated, and nothing was committed.**

Datasets: **REAL** = the 72 real ledger trades (30 Nov - 7 Dec). **DEV** = replay 26 Aug - 10 Oct 2026. **OOS** = replay 11 Oct - 29 Nov 2026, untouched until this run. Replays: every EMA 9/21 cross judged alone, baseline from the candle simulator of the bot rules, early rule decided on real ticks.

Trades per dataset: REAL 72, DEV 1951, OOS 2195.

## 1. Verdict per rule (primary reading: armed stop at the exit level)

| rule | wait | not moved more than | exit | REAL week gain | DEV gain | OOS gain | OOS gain per trade (95% range) | verdict |
|---|---|---|---|---|---|---|---|---|
| A | 3 min | +$1 | -$2 | +15.0 | +42.7 | +271.7 | +0.124 (-0.041 .. +0.268) | **INCONCLUSIVE** |
| B | 3 min | +$2 | -$2 | -1.8 | +152.5 | +219.4 | +0.100 (-0.090 .. +0.280) | **INCONCLUSIVE** |
| C | 3 min | +$1 | -$1.5 | +19.6 | +58.0 | +196.3 | +0.089 (-0.060 .. +0.223) | **INCONCLUSIVE** |
| D | 3 min | +$2 | -$1.5 | +3.2 | +190.3 | +130.4 | +0.059 (-0.134 .. +0.241) | **INCONCLUSIVE** |
| E | 4 min | +$1 | -$2 | +11.2 | +89.6 | +220.6 | +0.100 (-0.042 .. +0.233) | **INCONCLUSIVE** |
| F | 4 min | +$2 | -$2 | -10.2 | +161.8 | +98.0 | +0.045 (-0.142 .. +0.222) | **INCONCLUSIVE** |
| G | 5 min | +$1 | -$2 | +8.8 | +104.1 | +284.5 | +0.130 (-0.004 .. +0.248) | **INCONCLUSIVE** |
| H | 5 min | +$2 | -$2 | -13.2 | +178.7 | +257.5 | +0.117 (-0.047 .. +0.267) | **INCONCLUSIVE** |

Gain = result with the rule minus the baseline result, summed over the trades of the dataset, $ at 0.01 lot.

Checks behind each verdict (yes/NO):

| rule | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A | yes | yes | yes | NO | yes | yes | yes | yes | yes | yes | yes |
| B | NO | yes | yes | NO | yes | yes | yes | yes | yes | NO | NO |
| C | yes | yes | yes | NO | yes | yes | yes | yes | yes | yes | NO |
| D | yes | yes | yes | NO | NO | yes | yes | NO | yes | yes | NO |
| E | yes | yes | yes | NO | yes | yes | yes | yes | yes | yes | NO |
| F | NO | yes | yes | NO | NO | yes | yes | NO | yes | NO | NO |
| G | yes | yes | yes | NO | yes | yes | yes | yes | yes | yes | yes |
| H | NO | yes | yes | NO | yes | yes | yes | yes | yes | NO | NO |

Key: 1 real week gain > 0; 2 DEV gain > 0; 3 OOS gain > 0; 4 OOS 95% range above 0; 5 OOS profit factor above baseline; 6 OOS max drawdown not worse; 7 OOS large losses not higher; 8 OOS gain > 0 with slippage 0.30; 9 OOS gain > 0 with bot 40 s late; 10 real week gain > 0 without its largest winner; 11 OOS BUY and SELL both > 0

## 2. Metrics per rule and dataset (primary reading, base costs)

### REAL (72 trades)

| rule | early exits | stop-losses avoided | $ avoided | winners wrongly exited | their actual -> hypothetical $ | largest winner missed | baseline net | net with rule | per trade (base -> rule) | win % | avg winner | avg loser (base -> rule) | PF (base -> rule) | max DD (base -> rule) | losses <= -5 (base -> rule) | slippage $ | spread paid at exits $ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A | 15 | 12 | +30.5 | 3 | +8.8 -> -6.7 | 6.18 | -4.6 | +10.3 | -0.065 -> +0.143 | 40.3 -> 36.1 | 6.14 | -4.02 -> -3.25 | 0.97 -> 1.07 | 39 -> 38 | 16 -> 11 | 1.8 | 3.9 |
| B | 22 | 17 | +49.4 | 5 | +39.8 -> -11.4 | 24.37 | -4.6 | -6.4 | -0.065 -> -0.089 | 40.3 -> 33.3 | 5.36 | -4.02 -> -2.81 | 0.97 -> 0.95 | 39 -> 35 | 16 -> 6 | 2.6 | 6.4 |
| C | 15 | 12 | +33.7 | 3 | +8.8 -> -5.3 | 6.18 | -4.6 | +15.0 | -0.065 -> +0.208 | 40.3 -> 36.1 | 6.14 | -4.02 -> -3.14 | 0.97 -> 1.10 | 39 -> 36 | 16 -> 11 | 1.8 | 4.0 |
| D | 23 | 17 | +54.8 | 6 | +41.5 -> -10.2 | 24.37 | -4.6 | -1.5 | -0.065 -> -0.021 | 40.3 -> 31.9 | 5.52 | -4.02 -> -2.62 | 0.97 -> 0.99 | 39 -> 35 | 16 -> 6 | 2.8 | 6.9 |
| E | 13 | 10 | +27.0 | 3 | +8.8 -> -7.0 | 6.18 | -4.6 | +6.6 | -0.065 -> +0.091 | 40.3 -> 36.1 | 6.14 | -4.02 -> -3.33 | 0.97 -> 1.04 | 39 -> 40 | 16 -> 11 | 1.6 | 3.4 |
| F | 19 | 14 | +41.2 | 5 | +39.8 -> -11.6 | 24.37 | -4.6 | -14.9 | -0.065 -> -0.207 | 40.3 -> 33.3 | 5.36 | -4.02 -> -2.99 | 0.97 -> 0.90 | 39 -> 37 | 16 -> 7 | 2.3 | 5.2 |
| G | 12 | 9 | +25.5 | 3 | +8.8 -> -7.9 | 6.18 | -4.6 | +4.2 | -0.065 -> +0.058 | 40.3 -> 36.1 | 6.14 | -4.02 -> -3.38 | 0.97 -> 1.03 | 39 -> 40 | 16 -> 11 | 1.4 | 3.1 |
| H | 18 | 13 | +38.9 | 5 | +39.8 -> -12.3 | 24.37 | -4.6 | -17.9 | -0.065 -> -0.248 | 40.3 -> 33.3 | 5.36 | -4.02 -> -3.05 | 0.97 -> 0.88 | 39 -> 37 | 16 -> 8 | 2.2 | 4.8 |

### DEV (1951 trades)

| rule | early exits | stop-losses avoided | $ avoided | winners wrongly exited | their actual -> hypothetical $ | largest winner missed | baseline net | net with rule | per trade (base -> rule) | win % | avg winner | avg loser (base -> rule) | PF (base -> rule) | max DD (base -> rule) | losses <= -5 (base -> rule) | slippage $ | spread paid at exits $ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A | 724 | 475 | +1616.9 | 221 | +994.8 -> -551.7 | 27.26 | -861.1 | -818.4 | -0.441 -> -0.419 | 51.1 -> 39.8 | 4.84 | -5.88 -> -3.89 | 0.85 -> 0.82 | 949 -> 932 | 873 -> 443 | 86.9 | 187.1 |
| B | 1049 | 685 | +2410.6 | 325 | +1426.3 -> -795.0 | 27.26 | -861.1 | -708.6 | -0.441 -> -0.363 | 51.1 -> 34.4 | 4.94 | -5.88 -> -3.15 | 0.85 -> 0.82 | 949 -> 809 | 873 -> 245 | 125.9 | 268.9 |
| C | 762 | 483 | +1756.2 | 258 | +1130.2 -> -549.6 | 27.26 | -861.1 | -803.1 | -0.441 -> -0.412 | 51.1 -> 37.9 | 4.90 | -5.88 -> -3.65 | 0.85 -> 0.82 | 949 -> 936 | 873 -> 443 | 91.4 | 196.9 |
| D | 1106 | 695 | +2641.3 | 381 | +1649.3 -> -779.3 | 27.26 | -861.1 | -670.8 | -0.441 -> -0.344 | 51.1 -> 31.6 | 5.03 | -5.88 -> -2.82 | 0.85 -> 0.82 | 949 -> 799 | 873 -> 245 | 132.7 | 283.4 |
| E | 629 | 424 | +1380.0 | 179 | +799.4 -> -460.6 | 27.26 | -861.1 | -771.5 | -0.441 -> -0.395 | 51.1 -> 41.9 | 4.83 | -5.88 -> -4.17 | 0.85 -> 0.84 | 949 -> 876 | 873 -> 492 | 75.5 | 160.9 |
| F | 942 | 628 | +2132.6 | 278 | +1241.3 -> -688.8 | 27.26 | -861.1 | -699.3 | -0.441 -> -0.358 | 51.1 -> 36.9 | 4.88 | -5.88 -> -3.41 | 0.85 -> 0.83 | 949 -> 811 | 873 -> 299 | 113.0 | 241.6 |
| G | 558 | 382 | +1209.8 | 152 | +681.6 -> -392.2 | 27.26 | -861.1 | -757.0 | -0.441 -> -0.388 | 51.1 -> 43.3 | 4.81 | -5.88 -> -4.36 | 0.85 -> 0.84 | 949 -> 858 | 873 -> 529 | 67.0 | 142.6 |
| H | 865 | 579 | +1942.7 | 250 | +1096.5 -> -625.2 | 27.26 | -861.1 | -682.4 | -0.441 -> -0.350 | 51.1 -> 38.3 | 4.89 | -5.88 -> -3.60 | 0.85 -> 0.84 | 949 -> 785 | 873 -> 341 | 103.8 | 221.7 |

### OOS (2195 trades)

| rule | early exits | stop-losses avoided | $ avoided | winners wrongly exited | their actual -> hypothetical $ | largest winner missed | baseline net | net with rule | per trade (base -> rule) | win % | avg winner | avg loser (base -> rule) | PF (base -> rule) | max DD (base -> rule) | losses <= -5 (base -> rule) | slippage $ | spread paid at exits $ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A | 835 | 558 | +1919.9 | 232 | +1036.8 -> -555.1 | 34.15 | -699.2 | -427.5 | -0.319 -> -0.195 | 51.1 -> 40.5 | 4.91 | -5.68 -> -3.67 | 0.89 -> 0.91 | 903 -> 614 | 953 -> 441 | 100.2 | 219.6 |
| B | 1175 | 765 | +2657.6 | 351 | +1539.5 -> -826.7 | 38.64 | -699.2 | -479.7 | -0.319 -> -0.219 | 51.1 -> 35.1 | 5.02 | -5.68 -> -3.05 | 0.89 -> 0.89 | 903 -> 621 | 953 -> 247 | 141.0 | 309.3 |
| C | 892 | 564 | +2088.1 | 289 | +1278.3 -> -572.5 | 34.15 | -699.2 | -502.9 | -0.319 -> -0.229 | 51.1 -> 37.9 | 4.96 | -5.68 -> -3.40 | 0.89 -> 0.89 | 903 -> 678 | 953 -> 441 | 107.0 | 234.7 |
| D | 1252 | 773 | +2913.3 | 427 | +1903.9 -> -826.6 | 38.64 | -699.2 | -568.7 | -0.319 -> -0.259 | 51.1 -> 31.6 | 5.04 | -5.68 -> -2.71 | 0.89 -> 0.86 | 903 -> 699 | 953 -> 247 | 150.2 | 329.6 |
| E | 762 | 516 | +1707.0 | 207 | +924.8 -> -514.0 | 31.54 | -699.2 | -478.6 | -0.319 -> -0.218 | 51.1 -> 41.6 | 4.90 | -5.68 -> -3.87 | 0.89 -> 0.90 | 903 -> 705 | 953 -> 486 | 91.4 | 199.9 |
| F | 1084 | 703 | +2364.5 | 322 | +1419.1 -> -777.5 | 38.64 | -699.2 | -601.1 | -0.319 -> -0.274 | 51.1 -> 36.4 | 4.99 | -5.68 -> -3.28 | 0.89 -> 0.87 | 903 -> 717 | 953 -> 311 | 130.1 | 284.6 |
| G | 678 | 464 | +1502.5 | 177 | +734.0 -> -431.6 | 29.19 | -699.2 | -414.6 | -0.319 -> -0.189 | 51.1 -> 43.0 | 4.95 | -5.68 -> -4.06 | 0.89 -> 0.92 | 903 -> 680 | 953 -> 533 | 81.4 | 177.7 |
| H | 988 | 651 | +2154.7 | 281 | +1155.7 -> -666.3 | 38.64 | -699.2 | -441.7 | -0.319 -> -0.201 | 51.1 -> 38.3 | 5.06 | -5.68 -> -3.46 | 0.89 -> 0.91 | 903 -> 661 | 953 -> 358 | 118.6 | 259.2 |

## 3. Does one trade dominate? (REAL week, gain with and without its largest winner)

| rule | gain | gain without the largest baseline winner |
|---|---|---|
| A | +15.0 | +15.0 |
| B | -1.8 | -1.8 |
| C | +19.6 | +19.6 |
| D | +3.2 | +3.2 |
| E | +11.2 | +11.2 |
| F | -10.2 | -10.2 |
| G | +8.8 | +8.8 |
| H | -13.2 | -13.2 |

## 4. Small-profit objective: consistency, direction, session, month (OOS, primary reading)

| rule | BUY gain (n) | SELL gain (n) | Asia gain | London gain | New York gain |
|---|---|---|---|---|---|
| A | +231.7 (1098) | +40.0 (1097) | +32.4 (784) | +114.1 (685) | +125.2 (726) |
| B | +307.2 (1098) | -87.8 (1097) | +59.4 (784) | +98.0 (685) | +62.1 (726) |
| C | +253.1 (1098) | -56.9 (1097) | -4.3 (784) | +104.7 (685) | +95.9 (726) |
| D | +298.9 (1098) | -168.5 (1097) | +20.6 (784) | +72.9 (685) | +36.9 (726) |
| E | +226.7 (1098) | -6.1 (1097) | +39.7 (784) | +93.4 (685) | +87.5 (726) |
| F | +252.0 (1098) | -153.9 (1097) | +14.3 (784) | +60.9 (685) | +22.8 (726) |
| G | +221.9 (1098) | +62.7 (1097) | +113.1 (784) | +80.2 (685) | +91.3 (726) |
| H | +299.8 (1098) | -42.3 (1097) | +119.9 (784) | +44.5 (685) | +93.0 (726) |

Same for DEV:

| rule | BUY gain | SELL gain | Asia | London | New York |
|---|---|---|---|---|---|
| A | +94.6 | -51.9 | -37.0 | +59.7 | +19.9 |
| B | +65.5 | +87.0 | -10.5 | +98.3 | +64.7 |
| C | +125.5 | -67.5 | -17.6 | +61.7 | +14.0 |
| D | +86.3 | +104.0 | +26.2 | +68.8 | +95.3 |
| E | +77.8 | +11.8 | -39.9 | +88.1 | +41.4 |
| F | +76.9 | +85.0 | -30.5 | +104.5 | +87.8 |
| G | +106.8 | -2.7 | +5.4 | +67.4 | +31.3 |
| H | +98.2 | +80.5 | -19.6 | +103.6 | +94.6 |

Gain by month (replays), rule A / C / E / G (the +$1 rules):

| dataset | month | trades | baseline net | gain A | gain C | gain E | gain G |
|---|---|---|---|---|---|---|---|
| DEV | 2026-08 | 120 | -59 | +46.3 | +44.8 | +50.9 | +42.7 |
| DEV | 2026-09 | 1403 | -722 | -90.6 | -95.2 | -39.7 | +7.7 |
| DEV | 2026-10 | 428 | -80 | +87.0 | +108.4 | +78.5 | +53.7 |
| OOS | 2026-10 | 922 | -611 | +268.2 | +188.6 | +213.1 | +239.0 |
| OOS | 2026-11 | 1273 | -88 | +3.5 | +7.7 | +7.5 | +45.5 |

## 5. Secondary reading: close at market at the decision time if the movement was not reached (exit level ignored)

| wait / movement | REAL gain | DEV gain | OOS gain | OOS early exits | OOS winners wrongly exited |
|---|---|---|---|---|---|
| T3/+1 | +24.2 | +15.8 | +55.0 | 1016 | 407 |
| T3/+2 | +14.8 | +115.1 | -85.9 | 1513 | 671 |
| T4/+1 | +16.3 | -12.3 | +190.7 | 887 | 328 |
| T4/+2 | +0.9 | +70.7 | -61.3 | 1370 | 586 |
| T5/+1 | +18.3 | +6.0 | +245.6 | 783 | 279 |
| T5/+2 | +2.1 | +54.5 | +13.8 | 1239 | 516 |

## 6. Final decision

Rule verdicts: A=INCONCLUSIVE, B=INCONCLUSIVE, C=INCONCLUSIVE, D=INCONCLUSIVE, E=INCONCLUSIVE, F=INCONCLUSIVE, G=INCONCLUSIVE, H=INCONCLUSIVE.  **Overall: INCONCLUSIVE.**

- PASS would only mean 'suitable for further shadow testing'. No live deployment is recommended from this study.
- Read the checks table: a rule that gains in the real week but not in the untouched OOS replay is INCONCLUSIVE/FAIL, whatever its total.

## 7. Files

`summary.csv` (every metric, every dataset, rule and cost setting), `comparison.csv` (trade-by-trade, real week, every rule), `missed_winners.csv`, `saved_losses.csv` (all datasets), `by_month.csv`, `methodology.md`.

## 8. Limits (details in methodology.md)

- The REAL week is exact (real fills and ticks) but only 72 trades and the rules were seen on it before. DEV/OOS use a candle-simulated baseline; only the early-exit decision uses real ticks, so baseline and rule share one entry price model, not the broker's actual fills.
- Every cross is judged alone. The live bot takes fewer trades and an earlier exit would also free it to take later entries; that is not simulated.
- Slippage 0.12 (0.30 / bot 40 s late shown) and zero commission are assumptions; the broker's real stop fills in fast ticks may differ.
- Tick data covers 2026 only (2015-2022 has no ticks), so there is no multi-year test.
- Per-month results show whether the effect is stable; a handful of volatile days can still dominate.
