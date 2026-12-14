# Dynamic stop / target, MA 9/21 M1, 2015-2022

Rules: research/ma_dynamic_exit/PLAN.md. '$ per trade' is the ATR result converted at today's ATR of $1.8.

## Cost: none

| version | trades | win % | avg win ATR | avg loss ATR | $ per trade | profit factor | $ per trade 2015-19 | 2020-22 | years positive |
|---|---|---|---|---|---|---|---|---|---|
| A current-like | 86781 | 52 | +2.00 | -2.18 | -0.009 | 1.00 | +0.038 | -0.088 | 4/8 |
| B lock to +$1 only | 54376 | 53 | +2.83 | -3.09 | +0.057 | 1.02 | +0.171 | -0.137 | 5/8 |
| C owner trend+volume | 60110 | 53 | +2.83 | -3.09 | +0.062 | 1.02 | +0.159 | -0.104 | 5/8 |
| D dynamic | 135278 | 34 | +3.08 | -1.64 | -0.072 | 0.96 | -0.003 | -0.185 | 3/8 |
| E dynamic + entry filter | 40798 | 34 | +3.22 | -1.76 | -0.117 | 0.94 | -0.068 | -0.199 | 0/8 |

## Cost: today

| version | trades | win % | avg win ATR | avg loss ATR | $ per trade | profit factor | $ per trade 2015-19 | 2020-22 | years positive |
|---|---|---|---|---|---|---|---|---|---|
| A current-like | 89459 | 49 | +1.99 | -2.18 | -0.273 | 0.86 | -0.224 | -0.356 | 0/8 |
| B lock to +$1 only | 55299 | 50 | +2.81 | -3.10 | -0.218 | 0.92 | -0.110 | -0.402 | 1/8 |
| C owner trend+volume | 60697 | 50 | +2.82 | -3.11 | -0.207 | 0.93 | -0.111 | -0.373 | 0/8 |
| D dynamic | 135278 | 33 | +3.08 | -1.77 | -0.341 | 0.84 | -0.271 | -0.455 | 0/8 |
| E dynamic + entry filter | 40798 | 33 | +3.22 | -1.88 | -0.387 | 0.83 | -0.337 | -0.470 | 0/8 |

## Cost: recorded

| version | trades | win % | avg win ATR | avg loss ATR | $ per trade | profit factor | $ per trade 2015-19 | 2020-22 | years positive |
|---|---|---|---|---|---|---|---|---|---|
| A current-like | 119369 | 16 | +1.82 | -3.08 | -4.120 | 0.11 | -4.970 | -2.503 | 0/8 |
| B lock to +$1 only | 82042 | 22 | +2.66 | -3.94 | -4.464 | 0.19 | -5.263 | -2.647 | 0/8 |
| C owner trend+volume | 85439 | 23 | +2.50 | -3.95 | -4.432 | 0.19 | -5.243 | -2.630 | 0/8 |
| D dynamic | 135278 | 17 | +2.85 | -3.17 | -3.826 | 0.19 | -4.727 | -2.345 | 0/8 |
| E dynamic + entry filter | 40798 | 18 | +2.95 | -3.26 | -3.871 | 0.20 | -4.776 | -2.367 | 0/8 |

## Verdict: FAIL (all five)
Without cost the results are about zero. With today-like cost every version loses in both periods. Exits do not give the 9/21 cross an edge.
The "recorded" table overstates the cost for today: in 2015-2022 the candles were small, so the spread and slippage were near one whole ATR. Read the "today" table.

# Mixes of B and C

## Trades that reached +2.8 ATR, cost: none (average $ per trade at today's ATR)

| choice | 2015-18 (learn) | 2019-22 (check) |
|---|---|---|
| always B | +5.335 | +5.108 |
| always C | +5.427 | +5.199 |
| learned pick | +5.479 | +5.197 |
| perfect hindsight (not tradable) | +7.401 | +7.019 |

## All trades, one at a time, cost: none

| version | trades | $ per trade | 2015-18 | 2019-22 | years positive |
|---|---|---|---|---|---|
| B | 54376 | +0.057 | +0.128 | -0.015 | 5/8 |
| C | 60110 | +0.062 | +0.161 | -0.038 | 5/8 |
| M1 | 57962 | +0.069 | +0.166 | -0.029 | 5/8 |
| M2 | 57398 | +0.055 | +0.139 | -0.029 | 5/8 |
| L | 57797 | +0.104 | +0.188 | +0.019 | 5/8 |

## Trades that reached +2.8 ATR, cost: today (average $ per trade at today's ATR)

| choice | 2015-18 (learn) | 2019-22 (check) |
|---|---|---|
| always B | +5.336 | +5.118 |
| always C | +5.427 | +5.203 |
| learned pick | +5.495 | +5.213 |
| perfect hindsight (not tradable) | +7.396 | +7.014 |

## All trades, one at a time, cost: today

| version | trades | $ per trade | 2015-18 | 2019-22 | years positive |
|---|---|---|---|---|---|
| B | 55299 | -0.218 | -0.154 | -0.283 | 1/8 |
| C | 60697 | -0.207 | -0.120 | -0.296 | 0/8 |
| M1 | 58765 | -0.213 | -0.125 | -0.302 | 0/8 |
| M2 | 58264 | -0.224 | -0.151 | -0.298 | 1/8 |
| L | 58426 | -0.182 | -0.100 | -0.266 | 1/8 |

## Verdict on the mixes: FAIL
No mix and no learned pick is above 0 with today-like cost. The learned pick is about equal to always C on trades that reached +2.8 ATR.

# Stop on an EMA line

| version | cost | trades | win % | $ per trade | 2015-19 | 2020-22 | years positive |
|---|---|---|---|---|---|---|---|
| owner: SELL EMA21, BUY EMA9, 60 candles | none | 58708 | 53 | +0.052 | +0.152 | -0.119 | 6/8 |
| owner: SELL EMA21, BUY EMA9, 60 candles | today | 59664 | 50 | -0.224 | -0.119 | -0.403 | 0/8 |
| owner: SELL EMA21, BUY EMA9, 480 candles | none | 52173 | 53 | -0.023 | +0.073 | -0.191 | 5/8 |
| owner: SELL EMA21, BUY EMA9, 480 candles | today | 53365 | 51 | -0.283 | -0.178 | -0.466 | 0/8 |
| both EMA21, 60 candles | none | 57712 | 53 | +0.048 | +0.147 | -0.121 | 6/8 |
| both EMA21, 60 candles | today | 58700 | 50 | -0.219 | -0.114 | -0.399 | 0/8 |
| both EMA21, 480 candles | none | 50654 | 53 | -0.029 | +0.076 | -0.211 | 5/8 |
| both EMA21, 480 candles | today | 51804 | 51 | -0.290 | -0.180 | -0.481 | 0/8 |

# Switching between trend+volume and the EMA line

| version | cost | trades | win % | $ per trade | 2015-19 | 2020-22 | years positive |
|---|---|---|---|---|---|---|---|
| TV | none | 60086 | 53 | +0.072 | +0.172 | -0.100 | 6/8 |
| LINE | none | 58706 | 53 | +0.052 | +0.152 | -0.119 | 6/8 |
| S1 | none | 60086 | 53 | +0.071 | +0.178 | -0.113 | 6/8 |
| S2 | none | 59579 | 53 | +0.052 | +0.146 | -0.109 | 6/8 |
| TV | today | 60681 | 50 | -0.196 | -0.093 | -0.372 | 0/8 |
| LINE | today | 59662 | 50 | -0.223 | -0.118 | -0.403 | 0/8 |
| S1 | today | 60681 | 50 | -0.203 | -0.094 | -0.388 | 0/8 |
| S2 | today | 60296 | 50 | -0.216 | -0.113 | -0.392 | 0/8 |
## Verdict on switching: FAIL
Neither selector beats always TV; all lose with today-like cost. Not added to the bot.

# Stop beyond recent candle lows

| version | cost | trades | win % | avg win $ | avg loss $ | $ per trade | 2015-19 | 2020-22 | years positive |
|---|---|---|---|---|---|---|---|---|---|
| S1 | none | 60086 | 53 | +5.11 | -5.57 | +0.071 | +0.178 | -0.113 | 6/8 |
| K5 | none | 60086 | 53 | +5.09 | -5.57 | +0.060 | +0.177 | -0.142 | 5/8 |
| P5 | none | 60083 | 53 | +5.11 | -5.57 | +0.069 | +0.185 | -0.128 | 5/8 |
| M5 | none | 60086 | 53 | +5.06 | -5.57 | +0.042 | +0.153 | -0.148 | 5/8 |
| S1 | today | 60681 | 50 | +5.09 | -5.59 | -0.203 | -0.094 | -0.388 | 0/8 |
| K5 | today | 60681 | 50 | +5.08 | -5.59 | -0.211 | -0.093 | -0.414 | 1/8 |
| P5 | today | 60678 | 50 | +5.09 | -5.59 | -0.202 | -0.085 | -0.401 | 1/8 |
| M5 | today | 60681 | 50 | +5.05 | -5.59 | -0.227 | -0.114 | -0.422 | 0/8 |

# Reaching a big target

| version | target $ | trades | reached % | win % | $ per trade | 2015-19 | 2020-22 | years positive |
|---|---|---|---|---|---|---|---|---|
| NONE | 12 | 30260 | 31.9 | 32 | -0.229 | -0.145 | -0.380 | 1/8 |
| NONE | 18 | 20792 | 23.6 | 24 | -0.253 | -0.125 | -0.483 | 1/8 |
| NONE | 30 | 13577 | 14.6 | 17 | -0.341 | -0.205 | -0.578 | 2/8 |
| NONE | 60 | 9573 | 6.0 | 13 | -0.084 | -0.024 | -0.190 | 4/8 |
| BE | 60 | 23116 | 3.1 | 50 | -0.276 | -0.162 | -0.473 | 1/8 |
| L1 | 60 | 54724 | 0.1 | 51 | -0.241 | -0.115 | -0.457 | 1/8 |
| L5 | 60 | 47043 | 0.6 | 50 | -0.326 | -0.212 | -0.524 | 0/8 |
| L15 | 60 | 36862 | 1.4 | 51 | -0.285 | -0.118 | -0.571 | 2/8 |

# Reaching a big target, held up to 60 candles

| version | target $ | trades | reached % | win % | $ per trade | 2015-19 | 2020-22 | years positive |
|---|---|---|---|---|---|---|---|---|
| NONE | 12 | 49793 | 19.0 | 39 | -0.238 | -0.150 | -0.387 | 0/8 |
| NONE | 18 | 47872 | 8.8 | 37 | -0.220 | -0.097 | -0.429 | 2/8 |
| NONE | 30 | 47095 | 2.3 | 37 | -0.214 | -0.075 | -0.450 | 2/8 |
| NONE | 60 | 46961 | 0.2 | 36 | -0.207 | -0.065 | -0.445 | 3/8 |
| BE | 60 | 55325 | 0.2 | 50 | -0.225 | -0.117 | -0.408 | 1/8 |
| L1 | 60 | 60680 | 0.1 | 50 | -0.209 | -0.095 | -0.406 | 1/8 |
| L5 | 60 | 56471 | 0.2 | 50 | -0.242 | -0.131 | -0.432 | 0/8 |
| L15 | 60 | 55326 | 0.2 | 50 | -0.225 | -0.117 | -0.408 | 1/8 |

# Moving target

| first target $ | trades | win % | ended at target % | avg win $ | avg loss $ | $ per trade | 2015-19 | 2020-22 | years positive |
|---|---|---|---|---|---|---|---|---|---|
| none | 60681 | 50 | 0.0 | +5.09 | -5.59 | -0.203 | -0.094 | -0.388 | 0/8 |
| 7 | 60786 | 51 | 16.6 | +4.94 | -5.60 | -0.272 | -0.192 | -0.410 | 0/8 |
| 9 | 60740 | 50 | 11.0 | +4.97 | -5.59 | -0.260 | -0.178 | -0.399 | 0/8 |
| 12 | 60710 | 50 | 6.5 | +4.98 | -5.59 | -0.254 | -0.167 | -0.401 | 0/8 |

# How far trades go with the current exit

60681 trades.

| level $ | reached it (count) | % | closed with at least this (count) | % |
|---|---|---|---|---|
| 5 | 28803 | 47.47 | 10303 | 16.98 |
| 10 | 8580 | 14.14 | 3190 | 5.26 |
| 15 | 3396 | 5.60 | 1335 | 2.20 |
| 20 | 1679 | 2.77 | 699 | 1.15 |
| 25 | 923 | 1.52 | 390 | 0.64 |
| 30 | 546 | 0.90 | 234 | 0.39 |
| 35 | 354 | 0.58 | 150 | 0.25 |
| 40 | 244 | 0.40 | 104 | 0.17 |
| 50 | 127 | 0.21 | 60 | 0.10 |

# Closing early when the trade goes the wrong way

| rule | trades | win % | avg win $ | avg loss $ | $ per trade | total $ | 2015-19 | 2020-22 | years positive |
|---|---|---|---|---|---|---|---|---|---|
| NONE | 60681 | 50 | +5.09 | -5.59 | -0.203 | -12291 | -0.094 | -0.388 | 0/8 |
| LOSS2 | 110837 | 31 | +5.29 | -2.88 | -0.330 | -36576 | -0.255 | -0.456 | 0/8 |
| LOSS3 | 88931 | 39 | +5.20 | -3.87 | -0.340 | -30237 | -0.253 | -0.486 | 0/8 |
| LOSS4 | 72936 | 45 | +5.16 | -4.76 | -0.299 | -21803 | -0.201 | -0.465 | 0/8 |
| T3 | 91034 | 29 | +5.20 | -2.53 | -0.267 | -24308 | -0.203 | -0.376 | 0/8 |
| T5 | 87216 | 32 | +5.21 | -2.88 | -0.275 | -23997 | -0.218 | -0.372 | 0/8 |
| T10 | 80250 | 37 | +5.21 | -3.52 | -0.255 | -20449 | -0.175 | -0.391 | 0/8 |
| EMA21 | 135258 | 28 | +4.59 | -2.26 | -0.346 | -46743 | -0.290 | -0.437 | 0/8 |
| CROSS | 135249 | 34 | +5.15 | -3.18 | -0.317 | -42831 | -0.245 | -0.435 | 0/8 |
