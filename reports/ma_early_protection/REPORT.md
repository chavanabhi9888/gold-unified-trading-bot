# Early profit protection for MA 1m and MA 5m: historical study (read-only)

Run: 06 Dec 2026. Plan written before any result: `research/ma_early_protection/PLAN.md`. Code: `core.py`, `verify.py`, `run.py` (same folder). Nothing was changed in the bot, the configuration, the approval file or the live folder. No approval code was made.

## 1. Answer in short

| strategy | family | model chosen in 2015-19 | gain per trade 2015-19 | gain per trade 2020-22 (99% range) | verdict |
|---|---|---|---|---|---|
| MA 1m | staged | staged +4.5 -> +0.5 | -0.01 | -0.00 (-0.02 .. +0.01) | **FAIL** |
| MA 1m | break-even | break-even +4 -> +0.15 | -0.01 | +0.00 (-0.02 .. +0.02) | **INCONCLUSIVE** |
| MA 1m | ATR | ATR +3, 3 x ATR | +0.01 | +0.02 (-0.01 .. +0.05) | **INCONCLUSIVE** |
| MA 5m | staged | staged +2 -> +1 | +0.01 | +0.07 (-0.07 .. +0.21) | **INCONCLUSIVE** |
| MA 5m | break-even | break-even +2 -> +0.5 | +0.00 | +0.04 (-0.08 .. +0.17) | **INCONCLUSIVE** |
| MA 5m | ATR | ATR +3.5, 1.5 x ATR | +0.01 | -0.01 (-0.05 .. +0.04) | **FAIL** |

Gain per trade = (model - baseline) on the **same trades**, in today's dollars at 0.01 lot after spread, slippage, commission. Every cross is judged alone, so a model cannot win by taking fewer trades.

Count: {'INCONCLUSIVE': 4, 'FAIL': 2}.

## 2. Baseline (the bot today), same trades, base costs

| strategy | period | trades | net $ | $ per trade | PF | win % | avg win | avg loss | max DD $ | max loss streak |
|---|---|---|---|---|---|---|---|---|---|---|
| MA 1m | 2015-19 | 84068 | -21,598 | -0.257 | 0.91 | 50.6 | 5.16 | -5.80 | 21,960 | 17 |
| MA 1m | 2020-22 | 51210 | -27,096 | -0.529 | 0.82 | 49.9 | 4.70 | -5.74 | 27,402 | 14 |
| MA 5m | 2015-19 | 6540 | -1,945 | -0.297 | 0.88 | 53.6 | 4.19 | -5.49 | 2,032 | 10 |
| MA 5m | 2020-22 | 4126 | -1,947 | -0.472 | 0.82 | 52.3 | 4.02 | -5.40 | 2,170 | 10 |

The baseline loses on these crosses in both strategies; the comparison below is about doing **less badly or better than the baseline**, not about profit. (The live bots trade the same crosses, so the same applies to them.)

## 3. The chosen model of each family, out-of-sample 2020-2022 (and in-sample 2015-2019)

### MA 1m - staged: staged +4.5 -> +0.5 -> **FAIL**

| measure | baseline 2020-22 | model 2020-22 | baseline 2015-19 | model 2015-19 |
|---|---|---|---|---|
| trades | 51210 | 51210 | 84068 | 84068 |
| net $ after costs | -27,096 | -27,322 | -21,598 | -22,190 |
| $ per trade | -0.529 | -0.534 | -0.257 | -0.264 |
| profit factor | 0.82 | 0.81 | 0.91 | 0.90 |
| win rate % | 49.9 | 52.0 | 50.6 | 52.6 |
| average win $ | 4.70 | 4.29 | 5.16 | 4.73 |
| average loss $ | -5.74 | -5.76 | -5.80 | -5.81 |
| max drawdown $ | 27,402 | 27,545 | 21,960 | 22,572 |
| max consecutive losses | 14 | 14 | 17 | 14 |
| average give-back $ (trades that reached +2) | 5.51 | 5.35 | 5.78 | 5.61 |
| profit captured % of best (reached +2) | 26.0 | 26.5 | 28.4 | 29.0 |
| winners closed too early (count) | 0 | 1528 | 0 | 2323 |

- Winner give-back reduction (2020-22): +0.16 $ per trade that reached +2 (positive = less given back). Cost of the winners closed too early: +6,466 $ in total (2020-22).
- Gain per trade by year 2020 / 2021 / 2022: -0.013 / +0.001 / -0.001. 99% range 2020-22: -0.021 .. +0.013.
- Gain per trade under other assumptions (2015-19 / 2020-22): instant stops -0.005 / -0.002; HIGH costs -0.010 / -0.003; LOW costs -0.007 / -0.002.
- Rule checks: OOS gain > 0: NO; CI above 0: NO; IS gain > 0: NO; instant OOS > 0: NO; HIGH-cost OOS > 0: NO; OOS max DD not worse: NO; >=2 of 3 years positive: NO

- With the bot's own sequencing (2020-22): baseline 30747 trades, net -15,679 $, max DD 15,864; model 30800 trades, net -15,431 $, max DD 15,616. (Sequencing changes which trades are taken, so trade counts differ a little between baseline and model.)

### MA 1m - break-even: break-even +4 -> +0.15 -> **INCONCLUSIVE**

| measure | baseline 2020-22 | model 2020-22 | baseline 2015-19 | model 2015-19 |
|---|---|---|---|---|
| trades | 51210 | 51210 | 84068 | 84068 |
| net $ after costs | -27,096 | -27,045 | -21,598 | -22,253 |
| $ per trade | -0.529 | -0.528 | -0.257 | -0.265 |
| profit factor | 0.82 | 0.80 | 0.91 | 0.90 |
| win rate % | 49.9 | 54.3 | 50.6 | 54.8 |
| average win $ | 4.70 | 3.88 | 5.16 | 4.30 |
| average loss $ | -5.74 | -5.77 | -5.80 | -5.80 |
| max drawdown $ | 27,402 | 27,262 | 21,960 | 22,563 |
| max consecutive losses | 14 | 14 | 17 | 14 |
| average give-back $ (trades that reached +2) | 5.51 | 5.20 | 5.78 | 5.44 |
| profit captured % of best (reached +2) | 26.0 | 27.2 | 28.4 | 29.6 |
| winners closed too early (count) | 0 | 2850 | 0 | 4412 |

- Winner give-back reduction (2020-22): +0.32 $ per trade that reached +2 (positive = less given back). Cost of the winners closed too early: +12,435 $ in total (2020-22).
- Gain per trade by year 2020 / 2021 / 2022: +0.007 / +0.007 / -0.011. 99% range 2020-22: -0.023 .. +0.025.
- Gain per trade under other assumptions (2015-19 / 2020-22): instant stops -0.004 / +0.004; HIGH costs -0.019 / +0.002; LOW costs -0.009 / +0.004.
- Rule checks: OOS gain > 0: yes; CI above 0: NO; IS gain > 0: NO; instant OOS > 0: yes; HIGH-cost OOS > 0: yes; OOS max DD not worse: yes; >=2 of 3 years positive: yes

- With the bot's own sequencing (2020-22): baseline 30747 trades, net -15,679 $, max DD 15,864; model 30853 trades, net -15,626 $, max DD 15,824. (Sequencing changes which trades are taken, so trade counts differ a little between baseline and model.)

### MA 1m - ATR: ATR +3, 3 x ATR -> **INCONCLUSIVE**

| measure | baseline 2020-22 | model 2020-22 | baseline 2015-19 | model 2015-19 |
|---|---|---|---|---|
| trades | 51210 | 51210 | 84068 | 84068 |
| net $ after costs | -27,096 | -26,052 | -21,598 | -20,783 |
| $ per trade | -0.529 | -0.509 | -0.257 | -0.247 |
| profit factor | 0.82 | 0.80 | 0.91 | 0.90 |
| win rate % | 49.9 | 44.3 | 50.6 | 45.4 |
| average win $ | 4.70 | 4.57 | 5.16 | 4.96 |
| average loss $ | -5.74 | -4.54 | -5.80 | -4.59 |
| max drawdown $ | 27,402 | 26,207 | 21,960 | 21,078 |
| max consecutive losses | 14 | 25 | 17 | 22 |
| average give-back $ (trades that reached +2) | 5.51 | 4.92 | 5.78 | 5.06 |
| profit captured % of best (reached +2) | 26.0 | 28.6 | 28.4 | 31.4 |
| winners closed too early (count) | 0 | 5330 | 0 | 9154 |

- Winner give-back reduction (2020-22): +0.59 $ per trade that reached +2 (positive = less given back). Cost of the winners closed too early: +26,653 $ in total (2020-22).
- Gain per trade by year 2020 / 2021 / 2022: +0.031 / +0.048 / -0.018. 99% range 2020-22: -0.012 .. +0.054.
- Gain per trade under other assumptions (2015-19 / 2020-22): instant stops +0.019 / +0.024; HIGH costs +0.004 / +0.023; LOW costs +0.007 / +0.024.
- Rule checks: OOS gain > 0: yes; CI above 0: NO; IS gain > 0: yes; instant OOS > 0: yes; HIGH-cost OOS > 0: yes; OOS max DD not worse: yes; >=2 of 3 years positive: yes

- With the bot's own sequencing (2020-22): baseline 30747 trades, net -15,679 $, max DD 15,864; model 30914 trades, net -15,189 $, max DD 15,313. (Sequencing changes which trades are taken, so trade counts differ a little between baseline and model.)

### MA 5m - staged: staged +2 -> +1 -> **INCONCLUSIVE**

| measure | baseline 2020-22 | model 2020-22 | baseline 2015-19 | model 2015-19 |
|---|---|---|---|---|
| trades | 4126 | 4126 | 6540 | 6540 |
| net $ after costs | -1,947 | -1,651 | -1,945 | -1,866 |
| $ per trade | -0.472 | -0.400 | -0.297 | -0.285 |
| profit factor | 0.82 | 0.78 | 0.88 | 0.84 |
| win rate % | 52.3 | 63.9 | 53.6 | 64.4 |
| average win $ | 4.02 | 2.21 | 4.19 | 2.39 |
| average loss $ | -5.40 | -5.02 | -5.49 | -5.13 |
| max drawdown $ | 2,170 | 1,767 | 2,032 | 1,888 |
| max consecutive losses | 10 | 9 | 10 | 9 |
| average give-back $ (trades that reached +2) | 4.32 | 2.43 | 4.13 | 2.44 |
| profit captured % of best (reached +2) | 31.2 | 45.9 | 35.2 | 48.1 |
| winners closed too early (count) | 0 | 860 | 0 | 1311 |

- Winner give-back reduction (2020-22): +1.88 $ per trade that reached +2 (positive = less given back). Cost of the winners closed too early: +3,351 $ in total (2020-22).
- Gain per trade by year 2020 / 2021 / 2022: +0.117 / +0.094 / -0.002. 99% range 2020-22: -0.069 .. +0.206.
- Gain per trade under other assumptions (2015-19 / 2020-22): instant stops +0.061 / +0.138; HIGH costs +0.041 / +0.062; LOW costs -0.012 / +0.097.
- Rule checks: OOS gain > 0: yes; CI above 0: NO; IS gain > 0: yes; instant OOS > 0: yes; HIGH-cost OOS > 0: yes; OOS max DD not worse: yes; >=2 of 3 years positive: yes

- With the bot's own sequencing (2020-22): baseline 4029 trades, net -1,857 $, max DD 2,090; model 4040 trades, net -1,591 $, max DD 1,712. (Sequencing changes which trades are taken, so trade counts differ a little between baseline and model.)

### MA 5m - break-even: break-even +2 -> +0.5 -> **INCONCLUSIVE**

| measure | baseline 2020-22 | model 2020-22 | baseline 2015-19 | model 2015-19 |
|---|---|---|---|---|
| trades | 4126 | 4126 | 6540 | 6540 |
| net $ after costs | -1,947 | -1,767 | -1,945 | -1,922 |
| $ per trade | -0.472 | -0.428 | -0.297 | -0.294 |
| profit factor | 0.82 | 0.76 | 0.88 | 0.84 |
| win rate % | 52.3 | 63.8 | 53.6 | 64.2 |
| average win $ | 4.02 | 2.17 | 4.19 | 2.39 |
| average loss $ | -5.40 | -5.01 | -5.49 | -5.10 |
| max drawdown $ | 2,170 | 1,875 | 2,032 | 1,945 |
| max consecutive losses | 10 | 9 | 10 | 9 |
| average give-back $ (trades that reached +2) | 4.32 | 2.77 | 4.13 | 2.75 |
| profit captured % of best (reached +2) | 31.2 | 42.2 | 35.2 | 45.0 |
| winners closed too early (count) | 0 | 887 | 0 | 1292 |

- Winner give-back reduction (2020-22): +1.54 $ per trade that reached +2 (positive = less given back). Cost of the winners closed too early: +3,212 $ in total (2020-22).
- Gain per trade by year 2020 / 2021 / 2022: +0.129 / +0.006 / -0.012. 99% range 2020-22: -0.080 .. +0.167.
- Gain per trade under other assumptions (2015-19 / 2020-22): instant stops +0.025 / +0.077; HIGH costs +0.026 / +0.047; LOW costs -0.023 / +0.078.
- Rule checks: OOS gain > 0: yes; CI above 0: NO; IS gain > 0: yes; instant OOS > 0: yes; HIGH-cost OOS > 0: yes; OOS max DD not worse: yes; >=2 of 3 years positive: yes

- With the bot's own sequencing (2020-22): baseline 4029 trades, net -1,857 $, max DD 2,090; model 4040 trades, net -1,699 $, max DD 1,813. (Sequencing changes which trades are taken, so trade counts differ a little between baseline and model.)

### MA 5m - ATR: ATR +3.5, 1.5 x ATR -> **FAIL**

| measure | baseline 2020-22 | model 2020-22 | baseline 2015-19 | model 2015-19 |
|---|---|---|---|---|
| trades | 4126 | 4126 | 6540 | 6540 |
| net $ after costs | -1,947 | -1,980 | -1,945 | -1,872 |
| $ per trade | -0.472 | -0.480 | -0.297 | -0.286 |
| profit factor | 0.82 | 0.81 | 0.88 | 0.88 |
| win rate % | 52.3 | 50.6 | 53.6 | 52.4 |
| average win $ | 4.02 | 4.02 | 4.19 | 4.19 |
| average loss $ | -5.40 | -5.09 | -5.49 | -5.21 |
| max drawdown $ | 2,170 | 2,179 | 2,032 | 1,979 |
| max consecutive losses | 10 | 11 | 10 | 10 |
| average give-back $ (trades that reached +2) | 4.32 | 4.23 | 4.13 | 4.03 |
| profit captured % of best (reached +2) | 31.2 | 31.5 | 35.2 | 35.9 |
| winners closed too early (count) | 0 | 79 | 0 | 98 |

- Winner give-back reduction (2020-22): +0.09 $ per trade that reached +2 (positive = less given back). Cost of the winners closed too early: +451 $ in total (2020-22).
- Gain per trade by year 2020 / 2021 / 2022: +0.037 / -0.040 / -0.025. 99% range 2020-22: -0.054 .. +0.035.
- Gain per trade under other assumptions (2015-19 / 2020-22): instant stops +0.010 / -0.009; HIGH costs +0.002 / -0.010; LOW costs +0.010 / -0.006.
- Rule checks: OOS gain > 0: NO; CI above 0: NO; IS gain > 0: yes; instant OOS > 0: NO; HIGH-cost OOS > 0: NO; OOS max DD not worse: NO; >=2 of 3 years positive: NO

- With the bot's own sequencing (2020-22): baseline 4029 trades, net -1,857 $, max DD 2,090; model 4031 trades, net -1,900 $, max DD 2,109. (Sequencing changes which trades are taken, so trade counts differ a little between baseline and model.)

## 4. Nearby thresholds (all tested cells; only the chosen cell per family counts for the verdict)

Gain per trade over the baseline, today's $, delayed execution, base costs.

| strategy | model | 2015-19 | 2020-22 | stops moved early |
|---|---|---|---|---|
| MA 1m | staged +2 -> +0.5 | -0.033 | +0.039 | 56987 |
| MA 1m | staged +2 -> +1 | -0.037 | +0.052 | 66582 |
| MA 1m | staged +2.5 -> +0.5 | -0.030 | +0.019 | 44826 |
| MA 1m | staged +2.5 -> +1 | -0.032 | +0.027 | 53821 |
| MA 1m | staged +3 -> +0.5 | -0.020 | +0.022 | 33727 |
| MA 1m | staged +3 -> +1 | -0.021 | +0.023 | 41702 |
| MA 1m | staged +3.5 -> +0.5 | -0.012 | +0.012 | 23829 |
| MA 1m | staged +3.5 -> +1 | -0.014 | +0.013 | 30302 |
| MA 1m | staged +4 -> +0.5 | -0.011 | +0.004 | 14987 |
| MA 1m | staged +4 -> +1 | -0.012 | +0.006 | 19575 |
| MA 1m | staged +4.5 -> +0.5 | -0.007 | -0.004 | 7051 |
| MA 1m | staged +4.5 -> +1 | -0.009 | -0.004 | 9448 |
| MA 1m | break-even +2 -> +0.15 | -0.032 | +0.031 | 53360 |
| MA 1m | break-even +2 -> +0.3 | -0.030 | +0.033 | 54856 |
| MA 1m | break-even +2 -> +0.5 | -0.033 | +0.039 | 56987 |
| MA 1m | break-even +3 -> +0.15 | -0.018 | +0.020 | 31406 |
| MA 1m | break-even +3 -> +0.3 | -0.018 | +0.022 | 32354 |
| MA 1m | break-even +3 -> +0.5 | -0.020 | +0.022 | 33727 |
| MA 1m | break-even +4 -> +0.15 | -0.008 | +0.001 | 13917 |
| MA 1m | break-even +4 -> +0.3 | -0.009 | +0.003 | 14351 |
| MA 1m | break-even +4 -> +0.5 | -0.011 | +0.004 | 14987 |
| MA 1m | ATR +2, 1 x ATR | -0.025 | +0.102 | 93253 |
| MA 1m | ATR +2, 1.5 x ATR | -0.033 | +0.080 | 92020 |
| MA 1m | ATR +2, 2 x ATR | -0.030 | +0.052 | 80745 |
| MA 1m | ATR +2, 3 x ATR | +0.004 | +0.022 | 55463 |
| MA 1m | ATR +3, 1 x ATR | -0.016 | +0.098 | 82164 |
| MA 1m | ATR +3, 1.5 x ATR | -0.019 | +0.080 | 80577 |
| MA 1m | ATR +3, 2 x ATR | -0.020 | +0.054 | 67659 |
| MA 1m | ATR +3, 3 x ATR | +0.010 | +0.020 | 41806 |
| MA 1m | ATR +4, 1 x ATR | -0.003 | +0.089 | 72455 |
| MA 1m | ATR +4, 1.5 x ATR | -0.006 | +0.065 | 70359 |
| MA 1m | ATR +4, 2 x ATR | -0.019 | +0.040 | 55564 |
| MA 1m | ATR +4, 3 x ATR | +0.008 | +0.010 | 29296 |
| MA 5m | staged +2 -> +0.5 | +0.004 | +0.044 | 3661 |
| MA 5m | staged +2 -> +1 | +0.012 | +0.072 | 4546 |
| MA 5m | staged +2.5 -> +0.5 | -0.001 | +0.008 | 2648 |
| MA 5m | staged +2.5 -> +1 | +0.001 | +0.019 | 3471 |
| MA 5m | staged +3 -> +0.5 | -0.016 | +0.000 | 1678 |
| MA 5m | staged +3 -> +1 | -0.017 | +0.012 | 2338 |
| MA 5m | staged +3.5 -> +0.5 | -0.000 | +0.013 | 788 |
| MA 5m | staged +3.5 -> +1 | +0.000 | +0.003 | 1199 |
| MA 5m | break-even +2 -> +0.15 | -0.025 | +0.055 | 3406 |
| MA 5m | break-even +2 -> +0.3 | -0.013 | +0.054 | 3510 |
| MA 5m | break-even +2 -> +0.5 | +0.004 | +0.044 | 3661 |
| MA 5m | break-even +3 -> +0.15 | -0.023 | +0.008 | 1545 |
| MA 5m | break-even +3 -> +0.3 | -0.019 | +0.007 | 1596 |
| MA 5m | break-even +3 -> +0.5 | -0.016 | +0.000 | 1678 |
| MA 5m | break-even +3.5 -> +0.15 | -0.002 | +0.007 | 734 |
| MA 5m | break-even +3.5 -> +0.3 | -0.006 | +0.008 | 762 |
| MA 5m | break-even +3.5 -> +0.5 | -0.000 | +0.013 | 788 |
| MA 5m | ATR +2, 1 x ATR | -0.005 | -0.006 | 3857 |
| MA 5m | ATR +2, 1.5 x ATR | -0.027 | -0.043 | 1961 |
| MA 5m | ATR +2, 2 x ATR | -0.005 | -0.039 | 1067 |
| MA 5m | ATR +2, 3 x ATR | -0.014 | -0.006 | 199 |
| MA 5m | ATR +3, 1 x ATR | -0.012 | +0.008 | 2786 |
| MA 5m | ATR +3, 1.5 x ATR | -0.008 | -0.008 | 1051 |
| MA 5m | ATR +3, 2 x ATR | +0.002 | -0.017 | 620 |
| MA 5m | ATR +3, 3 x ATR | -0.006 | +0.001 | 128 |
| MA 5m | ATR +3.5, 1 x ATR | +0.008 | +0.013 | 2264 |
| MA 5m | ATR +3.5, 1.5 x ATR | +0.011 | -0.008 | 597 |
| MA 5m | ATR +3.5, 2 x ATR | +0.002 | -0.007 | 332 |
| MA 5m | ATR +3.5, 3 x ATR | -0.001 | +0.003 | 64 |

Cells above the baseline in both periods: 9 of 62.

## 5. Method (reproducible)

- Run `python research/ma_early_protection/verify.py` then `python research/ma_early_protection/run.py` from the project folder (about 10 minutes, low priority).
- Data: GOLD M1 candles 2014-06 to 2022-12 (`research/ma_learn_m1`), server time. 2023-2026 not used. Trades 2015-2022: in-sample 2015-19 (choose), out-of-sample 2020-22 (one look at the chosen cell).
- MA 1m: every EMA 9/21 cross, entry at the next open, stop 6 from the fill, safety target 60, 60-candle limit, +5 -> stop +1, then the LINE / TREND stop and exit of `ma_demo/sr.py`.
- MA 5m: every EMA 20/50 cross of a closed M5 candle before 23:12 server time; stop and target from the bot's support/resistance plan rebuilt from M5 + M15 swing points; +4 -> +1 then 4 behind the best; target +1R when entering the last 0.25R; exit at the first opposite cross of a closed M5 candle (cap 4000 M1 candles).
- Early-protection models only **add** a stop; entries, target, crossover exit and time exit are the bot's. A stop never moves back.
- Prices scaled to today's volatility (unit = M1 ATR(14) at the signal / 1.8). Costs in today's dollars: spread 0.27, entry slip 0.03, stop/market slip 0.12, commission 0. LOW: 0.20 / 0.02 / 0.05. HIGH: 0.40 / 0.08 / 0.30 and 0.20 commission.
- Execution: stop fills at the worse of stop and candle open (gap) minus slippage; market exits at the next open minus slippage; adverse extreme first inside a candle; BUY exits on the Bid, SELL on the Ask. *Delayed* (main): a new stop works from the next candle, and if the candle already closed through it the trade is closed at market. *Instant* (optimistic bound): the stop works at once and is filled at its level minus slippage.
- Checks (`verify.py`): exit rule equals the bot's `sr.m1_exit_step` on 600/600 random decisions; rebuilt support/resistance equals `sr.levels` on 150/150 signals and the plan equals `sr.plan` on 150/150; the fast simulation equals a separate trade-by-trade reference on 200/200 trades for each of 16 combinations (strategy x model type x mode).
- Verdict rules (fixed before the run): PASS needs out-of-sample gain > 0 with the 99% day-block bootstrap range above 0 (delayed, base costs) AND in-sample gain > 0 AND gain > 0 with instant stops AND gain > 0 with HIGH costs AND out-of-sample max drawdown not worse AND positive in at least 2 of 3 years. FAIL = out-of-sample gain <= 0 or range entirely below 0. Otherwise INCONCLUSIVE.
- Definitions: *winner closed too early* = baseline trade ended with a profit, the model ended it with an early/ATR stop and a lower result. *Give-back* = best profit reached minus final result, over trades that reached +2. *Profit captured* = sum of results / sum of best profit over the same trades.

## 6. Limitations

- **No tick data exists for 2015-2022.** Stops are tested on candles. Where a candle touches both the stop and a favourable price, the stop is assumed first (pessimistic for every model, also the baseline). Real fills inside a candle, quote spikes and the bot's 3-second checking are not modelled; Delayed and Instant bracket the truth.
- The out-of-sample years 2020-22 are not untouched: earlier studies of the baseline bot looked at them. The model choice itself used only 2015-19.
- Prices are scaled to today's volatility; spread, slippage and commission are assumed, not measured per year. The demo ledger shows commission 0 and spread about 0.26. Swap/overnight cost is ignored (MA 5m can hold for hours; the cap is 4000 M1 candles, rare).
- 2023-2026 was not used, by the standing owner rule. Conclusions say nothing about the last three years.
- Every cross is judged alone for the main comparison; the second view applies the bot's sequencing but the bot's real order/skip decisions (spread gate, news pause, time windows other than 23:12, session limits) are not all modelled.
- Many cells were tested (the grid is shown in section 4); only the cell chosen in-sample per family counts, and the interval is 99% for the 8 looks, but a small positive gain can still be luck.
- A PASS would mean better than the baseline, not profitable.
